"""Run: python server.py [--port 8765] [--host 0.0.0.0] [--data-dir ...]."""
from __future__ import annotations

import argparse
import ipaddress
import json
import mimetypes
import os
import socket
import threading
import time
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote

from app.auth import Accounts
from app.ai import AI
from app.core import Store, Problem, text, rule_analysis, read_html, calendar, now
from app.demo import seed
from app import network

ROOT = Path(__file__).resolve().parent


class CampusServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, directory, ai=None, database_url=None, database_namespace="campus"):
        self.data_directory = Path(directory)
        self.data_directory.mkdir(parents=True, exist_ok=True)
        if database_url is None:
            from app.postgres import load_database_url
            database_url = load_database_url(self.data_directory)
        self.database = None
        if database_url:
            from app.postgres import PostgresDatabase
            self.database = PostgresDatabase(database_url, namespace=database_namespace)
        self.accounts = self.database.accounts if self.database else Accounts(self.data_directory)
        self.stores = {}
        self.stores_lock = threading.Lock()
        self.ai = ai or AI(self.data_directory)
        self.public_origin = os.environ.get("APP_ORIGIN", "").rstrip("/")
        self.ai_daily_limit = int(os.environ.get("AI_DAILY_LIMIT", "30"))
        if not 1 <= self.ai_daily_limit <= 10000:
            raise ValueError("AI_DAILY_LIMIT must be between 1 and 10000")
        self.allowed_hosts = {"localhost", "127.0.0.1", "::1"}
        if self.public_origin:
            parsed = urlsplit(self.public_origin)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.path:
                raise ValueError("APP_ORIGIN must be an http/https origin")
            self.allowed_hosts.add(parsed.hostname)
        self.allowed_hosts.update(row[4][0] for row in socket.getaddrinfo(socket.gethostname(), None))
        if address[0] not in ("0.0.0.0", "::"):
            self.allowed_hosts.add(address[0])
        self.login_attempts = {}
        self.login_lock = threading.Lock()
        super().__init__(address, Handler)

    def user_store(self, user_id):
        with self.stores_lock:
            if user_id not in self.stores:
                self.stores[user_id] = (self.database.user_store(user_id) if self.database else
                                       Store(self.data_directory / "users" / user_id / "campus.sqlite3"))
            return self.stores[user_id]


class Handler(BaseHTTPRequestHandler):
    server_version = "CampusInbox/1.3.0"

    @property
    def local(self):
        return ipaddress.ip_address(self.client_address[0]).is_loopback

    def log_message(self, *_):
        pass  # URLs and headers can contain private campus information; no request logging.

    def headers_common(self, mime, cookie=None):
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; worker-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'")
        if cookie is not None:
            secure = "; Secure" if self.server.public_origin.startswith("https://") else ""
            self.send_header("Set-Cookie", f"campus_session={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={604800 if cookie else 0}{secure}")

    def send(self, data, status=200, mime="application/json; charset=utf-8", cookie=None, filename=None):
        if mime.startswith("application/json"):
            payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        else:
            payload = data.encode("utf-8") if isinstance(data, str) else data
        self.send_response(status)
        self.headers_common(mime, cookie)
        self.send_header("Content-Length", str(len(payload)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # A closed browser tab is an ordinary transport disconnect.

    def guard(self):
        try:
            host = urlsplit("http://" + self.headers.get("Host", "")).hostname
        except ValueError:
            raise Problem("Host 无效", 400)
        if host not in self.server.allowed_hosts:
            raise Problem("不允许此主机名访问，请使用本机地址", 403)
        origin = self.headers.get("Origin")
        expected_origin = self.server.public_origin or "http://" + self.headers.get("Host", "")
        if origin and origin != expected_origin:
            raise Problem("不允许跨站请求", 403)
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            # Top-level navigation may open captured fragments; it cannot mutate state.
            if self.command != "GET" or urlsplit(self.path).path.startswith("/api/"):
                raise Problem("不允许跨站请求", 403)

    def session_token(self):
        header = self.headers.get("Authorization", "")
        if header.startswith("Bearer "):
            return header[7:]
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            return cookie["campus_session"].value if "campus_session" in cookie else ""
        except Exception:
            return ""

    def authenticated(self):
        self.user = self.server.accounts.identify(self.session_token())
        return self.user is not None

    @property
    def store(self):
        return self.server.user_store(self.user["id"])

    def json_body(self):
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            raise Problem("请求应使用 application/json", 415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise Problem("请求长度无效")
        if not 0 < length <= 12 * 1024 * 1024:
            raise Problem("请求过大或为空", 413)
        self.connection.settimeout(20)
        try:
            value = json.loads(self.rfile.read(length))
        except (ValueError, OSError):
            raise Problem("JSON 请求无效")
        if not isinstance(value, dict):
            raise Problem("请求必须是 JSON 对象")
        return value

    def do_GET(self):
        self.handle_request(False)

    def do_POST(self):
        self.handle_request(True)

    def handle_request(self, mutation):
        try:
            self.guard()
            path = urlsplit(self.path).path
            if not path.startswith("/api/"):
                if mutation:
                    raise Problem("接口不存在", 404)
                target = (ROOT / "web" / (unquote(path).lstrip("/") or "index.html")).resolve()
                if not target.is_relative_to(ROOT / "web") or not target.is_file():
                    raise Problem("文件不存在", 404)
                mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                if target.suffix == ".js":
                    mime = "application/javascript"
                self.send(target.read_bytes(), mime=mime + ("; charset=utf-8" if mime.startswith("text/") else ""))
                return
            if path == "/api/health" and not mutation:
                self.send({"ok": True, "version": "1.3.0", "authenticated": self.authenticated()})
                return
            if path in ("/api/auth/login", "/api/auth/register") and mutation:
                data = self.json_body()
                with self.server.login_lock:
                    key = (self.client_address[0], path)
                    attempts = [t for t in self.server.login_attempts.get(key, []) if time.monotonic() - t < 60]
                    if len(attempts) >= (6 if path.endswith("register") else 20):
                        raise Problem("尝试次数过多，请一分钟后重试", 429)
                    self.server.login_attempts[key] = attempts + [time.monotonic()]
                user = self.server.accounts.register(data) if path.endswith("register") else self.server.accounts.login(data)
                self.send({"user": user}, 201 if path.endswith("register") else 200, cookie=self.server.accounts.new_session(user))
                return
            if not self.authenticated():
                raise Problem("请先登录你的拾页账号", 401)
            if mutation:
                self.post(path, self.json_body())
            else:
                self.get(path)
        except Problem as error:
            self.send({"error": error.message}, error.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self.send({"error": "服务器内部错误，请查看本机终端记录"}, 500)

    def get(self, path):
        store = self.store
        params = parse_qs(urlsplit(self.path).query)
        if path == "/api/items":
            self.send({"items": store.items(params.get("q", [""])[0], params.get("deleted", ["0"])[0] == "1")})
        elif path == "/api/tasks":
            self.send({"tasks": store.tasks()})
        elif path == "/api/me":
            self.send({"user": self.user})
        elif path == "/api/ai-status":
            quota = self.server.accounts.quota(self.user["id"], now()[:10], self.server.ai_daily_limit)
            self.send({"configured": bool(self.server.ai.key), "quota": quota})
        elif path == "/api/export":
            self.send(store.export(), filename="campus-inbox-backup.json")
        elif path == "/api/calendar":
            self.send(calendar(store.tasks()), mime="text/calendar; charset=utf-8", filename="campus-deadlines.ics")
        else:
            raise Problem("接口不存在", 404)

    def post(self, path, data):
        store, ai = self.store, self.server.ai
        parts = path.strip("/").split("/")
        if path == "/api/items":
            duplicates = store.duplicates(text(data.get("content", "")), data.get("url", ""))
            only_similar = bool(duplicates) and all(row["reason"] == "正文相似" for row in duplicates)
            allow_similar = data.get("allow_similar") is True and only_similar
            if duplicates and not data.get("allow_duplicate") and not allow_similar:
                self.send({"error": "发现相同或相似资料，请先核对", "duplicates": duplicates}, 409)
                return
            self.send(store.create(data), 201)
        elif len(parts) == 3 and parts[:2] == ["api", "items"]:
            self.send(store.update(parts[2], data))
        elif len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] == "tasks":
            self.send(store.create_task(parts[2], data), 201)
        elif len(parts) == 3 and parts[:2] == ["api", "tasks"]:
            self.send(store.update_task(parts[2], data))
        elif len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "apply-deadline":
            self.send(store.apply_task_deadline(parts[2], data))
        elif path == "/api/duplicates":
            self.send({"duplicates": store.duplicates(text(data.get("content", "")), data.get("url", ""), data.get("exclude", ""))})
        elif path == "/api/rules":
            self.send({"analysis": rule_analysis(text(data.get("content", "")), text(data.get("title", ""), 240))})
        elif path == "/api/analyze":
            self.reserve_ai()
            self.send(ai.analyze(text(data.get("content", "")), text(data.get("title", ""), 240), data.get("image")))
        elif path == "/api/ask":
            self.reserve_ai()
            self.send(ai.ask(data.get("question", ""), store.items()))
        elif path == "/api/capture":
            self.send(network.capture(data.get("url", "")))
        elif path == "/api/feed":
            self.send({"items": network.feed(data.get("url", ""))})
        elif path == "/api/html":
            self.send(read_html(text(data.get("html", ""), 3 * 1024 * 1024)))
        elif path == "/api/auth/logout":
            self.server.accounts.logout(self.session_token())
            self.send({"ok": True}, cookie="")
        elif path == "/api/import":
            self.send(store.restore(data))
        elif path == "/api/demo":
            self.send(seed(store))
        else:
            raise Problem("接口不存在", 404)

    def reserve_ai(self):
        if not self.server.ai.key:
            raise Problem("AI 服务尚未开通，请联系项目维护者", 503)
        self.server.accounts.quota(self.user["id"], now()[:10], self.server.ai_daily_limit, reserve=True)


def main():
    parser = argparse.ArgumentParser(description="拾页 Campus · 校园信息收件箱")
    parser.add_argument("--host", default="127.0.0.1", choices=("127.0.0.1", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    try:
        server = CampusServer((args.host, args.port), args.data_dir)
    except Problem as error:
        parser.exit(1, error.message + "\n")
    print(f"Campus Inbox running: http://127.0.0.1:{server.server_port}", flush=True)
    print("Storage: PostgreSQL (remote database)" if server.database else
          "Data: " + str(args.data_dir.resolve()), flush=True)
    if args.host == "0.0.0.0":
        print("LAN mode enabled. Users must register and log in to their own workspace. Use trusted networks only.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
