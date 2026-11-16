"""User accounts and revocable sessions for independently owned workspaces."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .core import Problem, text


class Accounts:
    duplicate_account_errors = (sqlite3.IntegrityError,)

    def __init__(self, directory):
        self.path = Path(directory) / "accounts.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, account TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
                    salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ai_usage (
                    user_id TEXT NOT NULL REFERENCES users(id), day TEXT NOT NULL, calls INTEGER NOT NULL,
                    PRIMARY KEY(user_id,day)
                );
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def password_hash(password, salt):
        return hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32).hex()

    def register(self, data):
        account = text(data.get("account", ""), 32).lower()
        name = text(data.get("name", ""), 40) or account
        password = data.get("password")
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", account):
            raise Problem("账号使用 3–32 位英文字母、数字、点、下划线或短横线")
        if not isinstance(password, str) or not 10 <= len(password) <= 128:
            raise Problem("密码长度应为 10–128 个字符")
        salt = secrets.token_hex(16)
        hashed = self.password_hash(password, salt)
        user = {"id": uuid.uuid4().hex, "account": account, "name": name}
        try:
            with self.connect() as db:
                db.execute("INSERT INTO users VALUES(?,?,?,?,?,?)", (user["id"], account, name, salt, hashed, int(time.time())))
        except self.duplicate_account_errors:
            raise Problem("此账号已被使用，请换一个账号", 409)
        return user

    def login(self, data):
        account = text(data.get("account", ""), 32).lower()
        password = data.get("password")
        if not isinstance(password, str) or len(password) > 128:
            raise Problem("账号或密码不正确", 401)
        with self.connect() as db:
            row = db.execute("SELECT * FROM users WHERE account=?", (account,)).fetchone()
        hashed = self.password_hash(password, row["salt"] if row else "00" * 16)
        if row is None or not hmac.compare_digest(hashed, row["password_hash"]):
            raise Problem("账号或密码不正确", 401)
        return {"id": row["id"], "account": row["account"], "name": row["name"]}

    def new_session(self, user):
        token = secrets.token_urlsafe(32)
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE expires_at<?", (int(time.time()),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), user["id"], int(time.time()) + 7 * 86400))
        return token

    def identify(self, token):
        if not token:
            return None
        with self.connect() as db:
            row = db.execute("""SELECT u.id,u.account,u.name FROM users u JOIN sessions s ON s.user_id=u.id
                WHERE s.token_hash=? AND s.expires_at>?""", (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone()
        return dict(row) if row else None

    def logout(self, token):
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))

    def quota(self, user_id, day, limit, reserve=False):
        with self.connect() as db:
            if reserve:
                db.execute("INSERT INTO ai_usage VALUES(?,?,0) ON CONFLICT(user_id,day) DO NOTHING", (user_id, day))
                changed = db.execute("UPDATE ai_usage SET calls=calls+1 WHERE user_id=? AND day=? AND calls<?", (user_id, day, limit))
                if changed.rowcount != 1:
                    raise Problem("今天的 AI 使用次数已用完，明天再来；资料管理仍可正常使用", 429)
            row = db.execute("SELECT calls FROM ai_usage WHERE user_id=? AND day=?", (user_id, day)).fetchone()
        return {"used": row["calls"] if row else 0, "limit": limit}
