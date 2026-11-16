"""Optional PostgreSQL storage. The local SQLite runtime needs no extra packages.

Each workspace has its own schema, selected only from an authenticated user ID.
Business validation, task updates and backup handling are shared with Store.
"""
from contextlib import contextmanager
import hashlib
import os
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .auth import Accounts
from .core import Problem, Store


def load_database_url(directory):
    if "DATABASE_URL" in os.environ:
        value = os.environ["DATABASE_URL"]
        if not value.strip():
            raise Problem("DATABASE_URL 已设置但为空，请填写连接地址或移除该环境变量")
        return value
    path = Path(directory) / "database.env"
    if not path.exists():
        return ""
    values = []
    for line in path.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or key.strip() != "DATABASE_URL":
            raise Problem("database.env 只接受 DATABASE_URL 配置")
        values.append(value.strip())
    if len(values) != 1 or not values[0]:
        raise Problem("database.env 应包含一条有效的 DATABASE_URL 配置")
    return values[0]


def normalize_database_url(url):
    try:
        if not isinstance(url, str) or any(c.isspace() for c in url):
            raise ValueError()
        parsed = urlsplit(url)
        parsed.port
        if parsed.scheme not in ("postgres", "postgresql") or not parsed.hostname or not parsed.path.strip("/"):
            raise ValueError()
        options = dict(parse_qsl(parsed.query))
        if parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
            if options.get("sslmode", "require") not in ("require", "verify-ca", "verify-full"):
                raise ValueError()
            options.setdefault("sslmode", "require")
        return urlunsplit(parsed._replace(query=urlencode(options)))
    except (ValueError, TypeError, AttributeError):
        raise Problem("DATABASE_URL 应为有效的 PostgreSQL 连接地址；远程连接需要 SSL") from None


class Connection:
    """Bind the shared business SQL's qmark parameters through Psycopg.

Only internal statements use this interface; user values remain parameters.
Schema DDL and PostgreSQL-only statements use the native connection directly.
"""
    def __init__(self, connection):
        self.native = connection

    def execute(self, query, parameters=None):
        return self.native.execute(query.replace("?", "%s"), parameters)

    def executemany(self, query, parameters):
        cursor = self.native.cursor()
        cursor.executemany(query.replace("?", "%s"), parameters)
        return cursor


class PostgresDatabase:
    def __init__(self, url, namespace="campus"):
        self.url = normalize_database_url(url)
        try:
            import psycopg
            from psycopg import sql
            from psycopg.rows import dict_row
        except ImportError:
            raise Problem("云数据库模式需要安装驱动：python -m pip install -r requirements-cloud.txt", 503) from None
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,19}", namespace):
            raise Problem("数据库命名空间格式不正确")
        self.driver, self.sql, self.row_factory = psycopg, sql, dict_row
        self.namespace = namespace
        self.accounts_schema = namespace + "_accounts"
        # Extension installation is serialized across app workers in this database.
        with self.raw_connection() as db:
            db.execute("SELECT pg_advisory_xact_lock(%s)", (self.lock_key("campus_schema_setup"),))
            db.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
            self.extension_schema = db.execute("""SELECT n.nspname FROM pg_extension e
                JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='pg_trgm'""").fetchone()["nspname"]
        self.accounts = PostgresAccounts(self)

    @staticmethod
    def lock_key(schema):
        return int.from_bytes(hashlib.sha256(schema.encode()).digest()[:8], "big", signed=True)

    @contextmanager
    def raw_connection(self):
        try:
            with self.driver.connect(self.url, row_factory=self.row_factory,
                                     connect_timeout=15, prepare_threshold=None) as db:
                db.execute("SET LOCAL statement_timeout = '15s'")
                db.execute("SET LOCAL lock_timeout = '15s'")
                yield db
        except (self.driver.OperationalError, self.driver.InterfaceError):
            # Do not log a connection string or switch to an ephemeral local DB.
            raise Problem("云数据库暂时不可用，请检查后端连接配置或稍后重试", 503) from None

    @contextmanager
    def connect(self, schema):
        with self.raw_connection() as db:
            # Transaction-local settings work with Neon's transaction pooler too.
            db.execute(self.sql.SQL("SET LOCAL search_path TO {}, pg_catalog, {}").format(
                self.sql.Identifier(schema), self.sql.Identifier(self.extension_schema)))
            # All transactions in this workspace use the same lock, preserving
            # SQLite's write serialization for source/task version checks.
            db.execute("SELECT pg_advisory_xact_lock(%s)", (self.lock_key(schema),))
            yield Connection(db)

    def initialize(self, schema, statements):
        with self.connect(schema) as db:
            db.native.execute(self.sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(self.sql.Identifier(schema)))
            for statement in statements:
                db.native.execute(statement)

    def user_store(self, user_id):
        if not isinstance(user_id, str) or not re.fullmatch(r"[a-f0-9]{32}", user_id):
            raise Problem("用户空间标识无效", 403)
        return PostgresStore(self, self.namespace + "_u_" + user_id)


class PostgresAccounts(Accounts):
    def __init__(self, database):
        self.database = database
        self.schema = database.accounts_schema
        self.duplicate_account_errors = (database.driver.errors.UniqueViolation,)
        database.initialize(self.schema, [
            """CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY, account TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
                salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at BIGINT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires_at BIGINT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS ai_usage (
                user_id TEXT NOT NULL REFERENCES users(id), day TEXT NOT NULL, calls INTEGER NOT NULL,
                PRIMARY KEY(user_id,day))""",
        ])

    def connect(self):
        return self.database.connect(self.schema)


class PostgresStore(Store):
    same_due = "due_at IS NOT DISTINCT FROM ?"

    def __init__(self, database, schema):
        self.database, self.schema = database, schema
        operator_class = database.sql.Identifier(database.extension_schema, "gin_trgm_ops").as_string()
        database.initialize(schema, [
            """CREATE TABLE IF NOT EXISTS items (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
                source TEXT NOT NULL, url TEXT NOT NULL, category TEXT NOT NULL,
                tags TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                starred INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '',
                analysis TEXT, demo INTEGER NOT NULL DEFAULT 0, deleted INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
                rowid BIGINT GENERATED ALWAYS AS IDENTITY,
                search_body TEXT GENERATED ALWAYS AS
                (lower(title||' '||content||' '||tags||' '||notes||' '||coalesce(analysis,''))) STORED)""",
            """CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items(id),
                title TEXT NOT NULL, due_at TEXT, remind_minutes INTEGER NOT NULL DEFAULT 1440,
                done INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '', deleted INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1)""",
            "CREATE INDEX IF NOT EXISTS task_item ON tasks(item_id)",
            "CREATE INDEX IF NOT EXISTS item_search ON items USING gin(search_body " + operator_class + ")",
        ])

    def connect(self):
        return self.database.connect(self.schema)

    def begin_write(self, db):
        # The connect context already holds this workspace's transaction lock.
        pass

    @staticmethod
    def unpack(row):
        values = dict(row)
        values.pop("rowid", None)
        values.pop("search_body", None)
        return Store.unpack(values)

    def items(self, q="", deleted=False):
        query, parameters = "SELECT * FROM items WHERE deleted=?", [int(deleted)]
        for token in q.strip().split()[:12]:
            # Literal substring semantics, including %, _ and backslashes.
            pattern = token.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query += " AND search_body LIKE ?"
            parameters.append("%" + pattern + "%")
        with self.connect() as db:
            return [self.unpack(row) for row in db.execute(query + " ORDER BY created_at DESC,rowid DESC", parameters)]
