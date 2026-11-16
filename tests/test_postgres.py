"""Real optional PostgreSQL checks; never use the application's DATABASE_URL.

Set CAMPUS_TEST_DATABASE_URL to an explicitly chosen disposable test database.
Only freshly generated citest_* schemas are created and removed by this suite.
"""
import concurrent.futures
import json
import os
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from app.core import Problem, Store, now
from app.postgres import PostgresDatabase, load_database_url, normalize_database_url
from server import CampusServer
import test_app as shared

TEST_URL = os.environ.get("CAMPUS_TEST_DATABASE_URL", "")


class PostgresCase:
    def setUp(self):
        if not TEST_URL:
            self.skipTest("Set CAMPUS_TEST_DATABASE_URL for real PostgreSQL verification")
        self.namespace = "citest_" + uuid.uuid4().hex[:12]
        self.database = PostgresDatabase(TEST_URL, namespace=self.namespace)
        self.addCleanup(self.drop_test_schemas)
        super().setUp()

    def drop_test_schemas(self):
        with self.database.raw_connection() as db:
            names = db.execute("SELECT nspname FROM pg_namespace WHERE nspname LIKE %s",
                               (self.namespace + "_%",)).fetchall()
            for row in names:
                name = row["nspname"]
                if name == self.namespace + "_accounts" or name.startswith(self.namespace + "_u_"):
                    db.execute(self.database.sql.SQL("DROP SCHEMA {} CASCADE").format(self.database.sql.Identifier(name)))

    def make_store(self, path):
        owner = uuid.uuid5(uuid.NAMESPACE_URL, str(path)).hex
        return self.database.user_store(owner)

    def make_server(self, address, directory):
        return CampusServer(address, directory, database_url=TEST_URL, database_namespace=self.namespace)


class PostgresPersistenceTests(PostgresCase, shared.PersistenceTests):
    @unittest.skip("SQLite legacy-file migration is covered by the SQLite suite")
    def test_legacy_task_schema_migration_preserves_rows(self):
        pass

    def test_literal_search_patterns_and_private_index_columns(self):
        item = self.item(content="校园材料100%完成_test\\backup，特殊引号'保持原样")
        self.item(title="另一资料", content="普通活动文字")
        for query in ("100%", "_test", "\\backup", "特殊引号'"):
            self.assertEqual([r["id"] for r in self.store.items(query)], [item["id"]])
        self.assertEqual(self.store.items("' OR 1=1 --"), [])
        self.assertNotIn("search_body", item)
        self.assertNotIn("rowid", item)

    def test_backup_moves_between_sqlite_and_postgres(self):
        local = Store(self.path / "source.sqlite3")
        item = local.create({"title": "迁移验收", "content": shared.NOTICE})
        local.update(item["id"], {"revision": 1, "notes": "跨存储保留笔记", "starred": True})
        task = local.create_task(item["id"], {"title": "报名", "due_at": "2026-12-05T17:00:00+08:00"})
        local.update_task(task["id"], {"revision": 1, "done": True})
        self.store.restore(local.export())
        returned = Store(self.path / "returned.sqlite3")
        returned.restore(self.store.export())
        self.assertEqual(returned.items()[0]["notes"], "跨存储保留笔记")
        self.assertTrue(returned.items()[0]["starred"])
        self.assertEqual(returned.tasks()[0]["done"], 1)
        self.assertEqual(returned.tasks()[0]["due_at"], task["due_at"])

    def test_concurrent_duplicate_without_date_only_creates_once(self):
        item = self.item()
        def add(_):
            try:
                self.store.create_task(item["id"], {"title": "无日期报名"})
                return 201
            except Problem as error:
                return error.status
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            statuses = list(pool.map(add, range(4)))
        self.assertEqual(statuses.count(201), 1)
        self.assertEqual(statuses.count(409), 3)
        self.assertEqual(len(self.store.tasks()), 1)


class PostgresDeadlineTests(PostgresCase, shared.DeadlineProposalTests):
    pass


class PostgresHTTPTests(PostgresCase, shared.HTTPTests):
    def test_restart_with_empty_local_directory_keeps_accounts_and_data(self):
        item = json.loads(self.request("/api/items", {"title": "云端持久化", "content": shared.NOTICE})[1])
        self.request("/api/items/" + item["id"], {"revision": 1, "notes": "重启后仍在", "starred": True})
        self.request("/api/items/" + item["id"] + "/tasks", {"title": "云端报名", "due_at": "2026-12-05T17:00:00+08:00"})
        self.server.accounts.quota(self.owner["id"], now()[:10], 30, reserve=True)
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.server = self.make_server(("127.0.0.1", 0), self.path / "new-empty-render-filesystem")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.assertEqual(self.request("/api/me")[0], 200)
        self.assertEqual(self.request("/api/auth/login", {"account": "test-owner", "password": "fixture-password-123"}, auth=False)[0], 200)
        items = json.loads(self.request("/api/items")[1])["items"]
        self.assertEqual(items[0]["id"], item["id"])
        self.assertEqual(items[0]["notes"], "重启后仍在")
        self.assertTrue(items[0]["starred"])
        self.assertEqual(len(json.loads(self.request("/api/tasks")[1])["tasks"]), 1)
        self.assertEqual(json.loads(self.request("/api/ai-status")[1])["quota"]["used"], 1)
        self.assertEqual(list(self.path.rglob("*.sqlite3")), [])

    def test_concurrent_quota_and_duplicate_account(self):
        def reserve(_):
            try:
                self.server.accounts.quota(self.owner["id"], now()[:10], 3, reserve=True)
                return 200
            except Problem as error:
                return error.status
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            statuses = list(pool.map(reserve, range(10)))
        self.assertEqual(statuses.count(200), 3)
        self.assertEqual(statuses.count(429), 7)
        self.assertEqual(self.server.accounts.quota(self.owner["id"], now()[:10], 3)["used"], 3)
        self.assertEqual(self.request("/api/auth/register", {"account": "test-owner", "password": "another-password-123"}, auth=False)[0], 409)


class PostgresConfigurationTests(unittest.TestCase):
    def test_invalid_or_insecure_remote_url_has_no_secret_in_error(self):
        for url in ("https://user:private-fixture@example.com/db", "postgresql://user:private-fixture@example.com/db?sslmode=disable"):
            with self.assertRaises(Problem) as raised:
                normalize_database_url(url)
            self.assertNotIn("private-fixture", raised.exception.message)

    def test_private_file_and_environment_precedence_fail_closed(self):
        with tempfile.TemporaryDirectory(dir=shared.TEMP) as directory, patch.dict(os.environ, {}, clear=True):
            self.assertEqual(load_database_url(directory), "")
            target = Path(directory) / "database.env"
            target.write_text("DATABASE_URL=postgresql://owner:file-fixture@example.com/db\n", "utf-8")
            self.assertIn("file-fixture", load_database_url(directory))
            with patch.dict(os.environ, {"DATABASE_URL": "postgresql://owner:env-fixture@example.com/db"}):
                self.assertIn("env-fixture", load_database_url(directory))
            with patch.dict(os.environ, {"DATABASE_URL": ""}), self.assertRaises(Problem):
                load_database_url(directory)
            target.write_text("DATABASE_URL=\n", "utf-8")
            with self.assertRaises(Problem):
                load_database_url(directory)

    def test_remote_ssl_default_and_literal_password_preserved(self):
        url = normalize_database_url("postgresql://owner:encoded%23fixture@example.com/db?channel_binding=require")
        self.assertIn("sslmode=require", url)
        self.assertIn("channel_binding=require", url)
        self.assertIn("encoded%23fixture", url)

    def test_unavailable_database_never_creates_local_account_store(self):
        if not TEST_URL:
            self.skipTest("Requires the explicit PostgreSQL test environment")
        with tempfile.TemporaryDirectory(dir=shared.TEMP) as path:
            with self.assertRaises(Problem) as raised:
                CampusServer(("127.0.0.1", 0), path, database_url="postgresql://fixture:private-fixture@127.0.0.1:1/missing")
            self.assertEqual(raised.exception.status, 503)
            self.assertNotIn("private-fixture", raised.exception.message)
            self.assertEqual(list(Path(path).rglob("*.sqlite3")), [])
