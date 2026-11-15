"""Run: python server.py [--port 8765] [--host 0.0.0.0] [--data-dir ...]."""
from __future__ import annotations

import argparse
import hmac
import ipaddress
import json
import mimetypes
import secrets
import socket
import threading
import time
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote

from app.ai import AI
from app.core import Store, Problem, text, rule_analysis, read_html, calendar
from app.demo import seed
from app import network

ROOT = Path(__file__).resolve().parent


class CampusServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, directory, ai=None):
        self.data_directory = Path(directory)
        self.data_directory.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.data_directory / "campus.sqlite3")
        self.ai = ai or AI(self.data_directory)
        token_path = self.data_directory / "access-token"
        if not token_path.exists():
            token_path.write_text(secrets.token_urlsafe(32), "utf-8")
        self.token = token_path.read_text("utf-8").strip()
        self.allowed_hosts = {"localhost", "127.0.0.1", "::1"}
        self.allowed_hosts.update(row[4][0] for row in socket.getaddrinfo(socket.gethostname(), None))
        if address[0] not in ("0.0.0.0", "::"):
            self.allowed_hosts.add(address[0])
        self.login_attempts = {}
        self.login_lock = threading.Lock()
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "CampusInbox/1.0"

    @property
    def local(self):
        return ipaddress.ip_address(self.client_address[0]).is_loopback

    def log_message(self, *_):
        pass  # URLs and headers can contain private campus information; no request logging.

    def headers_common(self, mime, cookie=False):
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; worker-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'")
        if cookie:
            self.send_header("Set-Cookie", f"campus_session={self.server.token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000")

    def send(self, data, status=200, mime="application/json; charset=utf-8", cookie=False, filename=None):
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
        if origin and origin != "http://" + self.headers.get("Host"):
            raise Problem("不允许跨站请求", 403)
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            # Top-level navigation may open captured fragments; it cannot mutate state.
            if self.command != "GET" or urlsplit(self.path).path.startswith("/api/"):
                raise Problem("不允许跨站请求", 403)

    def authenticated(self):
        header = self.headers.get("Authorization", "")
        token = header[7:] if header.startswith("Bearer ") else ""
        if not token:
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                token = cookie["campus_session"].value if "campus_session" in cookie else ""
            except Exception:
                token = ""
        return bool(token) and hmac.compare_digest(token, self.server.token)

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
                self.send(target.read_bytes(), mime=mime + ("; charset=utf-8" if mime.startswith("text/") else ""),
                          cookie=self.local and path in ("/", "/index.html"))
                return
            if path == "/api/health" and not mutation:
                self.send({"ok": True, "version": "1.0.0", "authenticated": self.authenticated()})
                return
            if path == "/api/login" and mutation:
                data = self.json_body()
                with self.server.login_lock:
                    attempts = self.server.login_attempts.get(self.client_address[0], [])
                    attempts = [t for t in attempts if time.monotonic() - t < 60]
                    if len(attempts) >= 5:
                        raise Problem("尝试次数过多，请一分钟后重试", 429)
                    valid = isinstance(data.get("token"), str) and hmac.compare_digest(data["token"], self.server.token)
                    if not valid:
                        self.server.login_attempts[self.client_address[0]] = attempts + [time.monotonic()]
                        raise Problem("连接口令不正确", 401)
                self.send({"ok": True}, cookie=True)
                return
            if not self.authenticated():
                raise Problem("请先输入电脑端提供的连接口令", 401)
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
        store = self.server.store
        params = parse_qs(urlsplit(self.path).query)
        if path == "/api/items":
            self.send({"items": store.items(params.get("q", [""])[0], params.get("deleted", ["0"])[0] == "1")})
        elif path == "/api/tasks":
            self.send({"tasks": store.tasks()})
        elif path == "/api/settings":
            self.send(self.server.ai.status())
        elif path == "/api/pairing":
            if not self.local:
                raise Problem("请在电脑本机查看连接口令", 403)
            addresses = sorted(h for h in self.server.allowed_hosts if h not in ("localhost", "127.0.0.1", "::1") and ":" not in h)
            self.send({"token": self.server.token, "addresses": [f"http://{h}:{self.server.server_port}" for h in addresses],
                       "lan_enabled": self.server.server_address[0] == "0.0.0.0"})
        elif path == "/api/export":
            self.send(store.export(), filename="campus-inbox-backup.json")
        elif path == "/api/calendar":
            self.send(calendar(store.tasks()), mime="text/calendar; charset=utf-8", filename="campus-deadlines.ics")
        else:
            raise Problem("接口不存在", 404)

    def post(self, path, data):
        store, ai = self.server.store, self.server.ai
        parts = path.strip("/").split("/")
        if path == "/api/items":
            duplicates = store.duplicates(text(data.get("content", "")), data.get("url", ""))
            if duplicates and not data.get("allow_duplicate"):
                self.send({"error": "发现相同或相似资料，请先核对", "duplicates": duplicates}, 409)
                return
            self.send(store.create(data), 201)
        elif len(parts) == 3 and parts[:2] == ["api", "items"]:
            self.send(store.update(parts[2], data))
        elif len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] == "tasks":
            self.send(store.create_task(parts[2], data), 201)
        elif len(parts) == 3 and parts[:2] == ["api", "tasks"]:
            self.send(store.update_task(parts[2], data))
        elif path == "/api/duplicates":
            self.send({"duplicates": store.duplicates(text(data.get("content", "")), data.get("url", ""), data.get("exclude", ""))})
        elif path == "/api/rules":
            self.send({"analysis": rule_analysis(text(data.get("content", "")), text(data.get("title", ""), 240))})
        elif path == "/api/analyze":
            self.send(ai.analyze(text(data.get("content", "")), text(data.get("title", ""), 240), data.get("image")))
        elif path == "/api/ask":
            self.send(ai.ask(data.get("question", ""), store.items()))
        elif path == "/api/capture":
            self.send(network.capture(data.get("url", "")))
        elif path == "/api/feed":
            self.send({"items": network.feed(data.get("url", ""))})
        elif path == "/api/html":
            self.send(read_html(text(data.get("html", ""), 3 * 1024 * 1024)))
        elif path == "/api/settings":
            if not self.local:
                raise Problem("请在电脑本机配置 API", 403)
            self.send(ai.configure(data))
        elif path == "/api/ai-test":
            result, model = ai.complete("返回 JSON 对象 {\"ok\":true}，不要输出其他字段。", "测试连接")
            self.send({"ok": result.get("ok") is True, "model": model})
        elif path == "/api/import":
            self.send(store.restore(data))
        elif path == "/api/demo":
            self.send(seed(store))
        else:
            raise Problem("接口不存在", 404)


def main():
    parser = argparse.ArgumentParser(description="拾页 Campus · 校园信息收件箱")
    parser.add_argument("--host", default="127.0.0.1", choices=("127.0.0.1", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    server = CampusServer((args.host, args.port), args.data_dir)
    print(f"Campus Inbox running: http://127.0.0.1:{server.server_port}", flush=True)
    print("Data: " + str(args.data_dir.resolve()), flush=True)
    if args.host == "0.0.0.0":
        print("LAN mode enabled. View pairing information in Settings on this computer. Use trusted networks only.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
