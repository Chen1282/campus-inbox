"""Meaningful offline regression checks. No real OpenAI calls or user data."""
import concurrent.futures
import base64
import copy
import http.client
import json
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core import Store, Problem, rule_analysis, validate_analysis, read_html, calendar, date_value, canonical_url
from app.ai import AI
from app.demo import seed
from app.network import resolve_public, feed, decode_body
from server import CampusServer

ROOT = Path(__file__).resolve().parents[1]
TEMP = ROOT / "artifacts" / "test-temp"
TEMP.mkdir(parents=True, exist_ok=True)
NOTICE = "校园编程比赛\n报名截止：2026年12月05日 17:00\n活动时间：2026年12月06日 14:00\n地点：图书馆\n需要代码仓库、开发文档和演示视频。"


def response(value):
    return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value, ensure_ascii=False)}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 30}}


def analysis():
    return {"title": "校园编程比赛", "summary": "准备材料并报名。", "category": "比赛", "tags": ["编程"],
            "entities": [{"name": "地点", "value": "图书馆", "evidence": "地点：图书馆"}],
            "tasks": [{"title": "完成报名", "due_at": "2026-12-05T17:00:00+08:00", "evidence": "报名截止：2026年12月05日 17:00"}], "warnings": []}


class Base(unittest.TestCase):
    def make_store(self, path):
        return Store(path)

    def make_server(self, address, directory):
        return CampusServer(address, directory, database_url="")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEMP)
        self.path = Path(self.temp.name)
        self.store = self.make_store(self.path / "test.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def item(self, **extra):
        return self.store.create({"title": "校园编程比赛", "content": NOTICE, "category": "比赛", **extra})


class PersistenceTests(Base):
    def test_real_persistence_and_full_lifecycle(self):
        item = self.item(tags=["编程"])
        item = self.store.update(item["id"], {"revision": 1, "notes": "准备演示", "starred": True, "status": "processed"})
        reopened = self.make_store(self.path / "test.sqlite3")
        self.assertEqual(reopened.get(item["id"])["notes"], "准备演示")
        self.assertTrue(reopened.get(item["id"])["starred"])
        reopened.update(item["id"], {"revision": item["revision"], "status": "archived"})
        self.assertEqual(reopened.get(item["id"])["status"], "archived")

    def test_chinese_short_and_trigram_search(self):
        item = self.item()
        for query in ("校", "报名", "代码仓库", "代码仓库 演示视频", '"'):
            results = self.store.items(query)
            self.assertEqual(len(results), 0 if query == '"' else 1)
        self.store.update(item["id"], {"revision": 1, "notes": "特别备注ABC"})
        self.assertEqual(len(self.store.items("备注abc")), 1)
        self.assertEqual(self.store.items("报名 不存在"), [])

    def test_search_updated_content_and_analysis(self):
        item = self.item(analysis=analysis())
        self.assertEqual(len(self.store.items("准备材料")), 1)
        self.store.update(item["id"], {"revision": 1, "content": "完全不同的内容", "analysis": None})
        self.assertEqual(self.store.items("代码仓库"), [])
        self.assertEqual(self.store.items("准备材料"), [])

    def test_server_invalidates_analysis_when_only_original_is_edited(self):
        item = self.item(analysis=analysis())
        updated = self.store.update(item["id"], {"revision": 1, "content": "最新通知：时间已取消"})
        self.assertIsNone(updated["analysis"])
        self.assertEqual(self.store.items("准备材料"), [])

    def test_duplicate_url_and_exact_body(self):
        item = self.item(url="https://example.com/event?utm_source=x&id=1#top")
        self.assertEqual(canonical_url(item["url"]), "https://example.com/event?id=1")
        self.assertEqual(self.store.duplicates(NOTICE)[0]["reason"], "相同正文")
        self.assertEqual(self.store.duplicates("不同内容", "https://example.com/event?id=1&utm_medium=y")[0]["reason"], "相同链接")
        self.assertFalse(self.store.duplicates(NOTICE, exclude=item["id"]))
        self.assertFalse(self.store.duplicates("报名"))

    def test_optimistic_concurrent_writes(self):
        item = self.item()
        def write(label):
            try:
                self.store.update(item["id"], {"revision": 1, "notes": label})
                return 200
            except Problem as e:
                return e.status
        # Simultaneous writers must not both claim success at the same revision.
        with concurrent.futures.ThreadPoolExecutor(2) as executor:
            results = list(executor.map(write, ["one", "two"]))
        self.assertEqual(sorted(results), [200, 409])

    def test_trash_preserves_tasks_and_restore(self):
        item = self.item()
        task = self.store.create_task(item["id"], {"title": "报名", "due_at": "2026-12-05T17:00:00+08:00"})
        item = self.store.update(item["id"], {"revision": 1, "deleted": True})
        self.assertFalse(self.store.items())
        self.assertFalse(self.store.tasks())
        self.assertEqual(len(self.store.export()["tasks"]), 1)
        self.store.update(item["id"], {"revision": item["revision"], "deleted": False})
        self.assertEqual(self.store.tasks()[0]["id"], task["id"])

    def test_atomic_append_restore_and_no_secret(self):
        item = self.item(notes="")
        self.store.create_task(item["id"], {"title": "报名"})
        backup = self.store.export()
        restored = self.make_store(self.path / "restored.sqlite3")
        restored.restore(backup)
        self.assertNotEqual(restored.items()[0]["id"], item["id"])
        self.assertEqual(len(restored.tasks()), 1)
        restored.restore(backup)
        self.assertEqual(len(restored.items()), 2)
        broken = copy.deepcopy(backup)
        broken["tasks"][0]["item_id"] = "not-found"
        with self.assertRaises(Problem):
            restored.restore(broken)
        self.assertEqual(len(restored.items()), 2)
        self.assertNotIn("key", backup)

    def test_delete_one_task_and_undo_preserves_other_data(self):
        item = self.item()
        item = self.store.update(item["id"], {"revision": item["revision"], "notes": "笔记保留", "starred": True})
        tasks = [self.store.create_task(item["id"], {"title": "报名" + str(day), "due_at": f"2026-12-{day:02d}T17:00:00+08:00", "remind_minutes": 60}) for day in (7, 8, 10)]
        removed = tasks[0]
        result = self.store.update_task(removed["id"], {"revision": removed["revision"], "deleted": True})
        self.assertEqual({t["id"] for t in self.store.tasks()}, {t["id"] for t in tasks[1:]})
        self.assertNotIn(removed["id"], calendar(self.store.tasks()))
        self.assertEqual(len(self.store.export()["tasks"]), 2)
        with self.assertRaises(Problem):
            self.store.update_task(removed["id"], {"revision": result["revision"], "done": True})
        # Restoring the parent notice must not resurrect an individually removed task.
        item = self.store.update(item["id"], {"revision": item["revision"], "deleted": True})
        item = self.store.update(item["id"], {"revision": item["revision"], "deleted": False})
        reopened = self.make_store(self.path / "test.sqlite3")
        self.assertEqual(len(reopened.tasks()), 2)
        reopened.update_task(removed["id"], {"revision": result["revision"], "deleted": False})
        restored = next(t for t in reopened.tasks() if t["id"] == removed["id"])
        self.assertEqual(len(reopened.tasks()), 3)
        for key in ("title", "due_at", "done", "remind_minutes", "created_at", "evidence"):
            self.assertEqual(restored[key], removed[key])
        self.assertEqual(reopened.get(item["id"])["notes"], "笔记保留")
        self.assertTrue(reopened.get(item["id"])["starred"])

    def test_deleted_task_can_be_added_again_but_undo_cannot_duplicate(self):
        item = self.item()
        payload = {"title": "报名", "due_at": "2026-12-07T17:00:00+08:00"}
        task = self.store.create_task(item["id"], payload)
        result = self.store.update_task(task["id"], {"revision": task["revision"], "deleted": True})
        replacement = self.store.create_task(item["id"], payload)
        with self.assertRaises(Problem) as error:
            self.store.update_task(task["id"], {"revision": result["revision"], "deleted": False})
        self.assertEqual(error.exception.status, 409)
        self.assertEqual([t["id"] for t in self.store.tasks()], [replacement["id"]])
        with self.assertRaises(Problem):
            self.store.update_task(replacement["id"], {"revision": replacement["revision"], "deleted": "true"})

    def test_legacy_task_schema_migration_preserves_rows(self):
        item = self.item()
        task = self.store.create_task(item["id"], {"title": "旧版保留事项", "remind_minutes": 30})
        with self.store.connect() as db:
            db.executescript('''
                ALTER TABLE tasks RENAME TO legacy_tasks;
                CREATE TABLE tasks (
                    id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items(id),
                    title TEXT NOT NULL, due_at TEXT, remind_minutes INTEGER NOT NULL DEFAULT 1440,
                    done INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
                );
                INSERT INTO tasks SELECT id,item_id,title,due_at,remind_minutes,done,evidence,created_at,revision FROM legacy_tasks;
                DROP TABLE legacy_tasks;
            ''')
        reopened = self.make_store(self.path / "test.sqlite3")
        self.assertEqual(reopened.tasks()[0]["id"], task["id"])
        self.assertEqual(reopened.tasks()[0]["remind_minutes"], 30)
        self.assertEqual(reopened.tasks()[0]["deleted"], 0)
        reopened.update_task(task["id"], {"revision": task["revision"], "deleted": True})
        self.assertEqual(reopened.tasks(), [])

    def test_task_revision_date_and_status_validation(self):
        item = self.item()
        for invalid in ("2026-12-05T12:00", "2026-02-30T00:00:00+08:00", "tomorrow"):
            with self.assertRaises(Problem):
                self.store.create_task(item["id"], {"title": "报名", "due_at": invalid})
        task = self.store.create_task(item["id"], {"title": "报名"})
        self.store.update_task(task["id"], {"revision": 1, "done": True})
        with self.assertRaises(Problem):
            self.store.update_task(task["id"], {"revision": 1, "done": False})
        with self.assertRaises(Problem):
            self.store.update(item["id"], {"revision": 1, "status": "unknown"})

    def test_identical_task_not_added_twice(self):
        item = self.item()
        task = {"title": "确认后报名", "due_at": "2026-12-05T17:00:00+08:00"}
        self.store.create_task(item["id"], task)
        with self.assertRaises(Problem) as context:
            self.store.create_task(item["id"], task)
        self.assertEqual(context.exception.status, 409)
        self.assertEqual(len(self.store.tasks()), 1)

    def test_calendar_utc_escaping_and_utf8_folding(self):
        item = self.item()
        self.store.create_task(item["id"], {"title": "很长的中文日历事项" * 12 + ";,\\\n", "due_at": "2026-12-05T17:00:00+08:00"})
        self.store.create_task(item["id"], {"title": "无时间，不应导出"})
        ics = calendar(self.store.tasks())
        self.assertIn("DTSTART:20261205T090000Z", ics)
        self.assertIn("TRIGGER:-PT1440M", ics)
        self.assertNotIn("无时间", ics)
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in ics.split("\r\n")))
        self.assertEqual(ics.count("BEGIN:VEVENT"), 1)

    def test_demo_due_times_match_original_and_idempotent(self):
        self.assertEqual(seed(self.store)["added"], 8)
        self.assertEqual(seed(self.store)["added"], 0)
        self.assertTrue(all(item["demo"] for item in self.store.items()))
        for task in self.store.tasks():
            item = self.store.get(task["item_id"])
            self.assertEqual(task["due_at"], date_value(item["analysis"]["tasks"][0]["due_at"]))
            self.assertIn(task["evidence"], item["content"])


class ExtractionTests(unittest.TestCase):
    def test_entity_value_must_match_its_evidence(self):
        data = analysis()
        data["entities"][0]["value"] = "体育馆"
        result = validate_analysis(data, NOTICE, "test")
        self.assertFalse(result["entities"][0]["verified"])
        self.assertTrue(result["warnings"])

    def test_iso_entity_date_can_match_chinese_original(self):
        data = analysis()
        data["entities"] = [{"name":"报名截止", "value":"2026-12-05T17:00:00+08:00", "evidence":"报名截止：2026年12月05日 17:00"}]
        self.assertTrue(validate_analysis(data, NOTICE, "test")["entities"][0]["verified"])
    def test_reader_removes_executable_markup(self):
        result = read_html('<title>校园通知</title><script>alert(1)</script><nav>菜单</nav><article><h1>通知</h1><p>报名材料 &amp; 时间</p><iframe>隐藏</iframe></article>')
        self.assertEqual(result["title"], "校园通知")
        self.assertIn("报名材料 & 时间", result["content"])
        self.assertNotIn("alert", result["content"])
        self.assertNotIn("菜单", result["content"])
        self.assertNotIn("隐藏", result["content"])

    def test_rule_distinguishes_event_and_deadline(self):
        result = rule_analysis(NOTICE)
        self.assertEqual(result["category"], "比赛")
        self.assertEqual(len(result["tasks"]), 1)
        self.assertEqual(result["tasks"][0]["due_at"], "2026-12-05T17:00:00+08:00")

    def test_missing_year_relative_and_missing_time(self):
        for content in ("报名截止：12月5日，下周提交", "报名截止：明天", "报名截止：2026年12月5日"):
            result = rule_analysis(content)
            self.assertTrue(result["warnings"])
            self.assertTrue(all(not t["due_at"] for t in result["tasks"]))

    def test_invalid_calendar_date_not_accepted(self):
        result = rule_analysis("报名截止：2026年2月30日 12:00")
        self.assertIsNone(result["tasks"][0]["due_at"])
        self.assertTrue(result["warnings"])

    def test_ai_evidence_and_guessed_date_rejected(self):
        data = analysis()
        valid = validate_analysis(data, NOTICE, "test-model")
        self.assertTrue(valid["entities"][0]["verified"])
        self.assertEqual(valid["tasks"][0]["due_at"], "2026-12-05T17:00:00+08:00")
        data["tasks"][0]["due_at"] = "2026-12-06T17:00:00+08:00"
        self.assertIsNone(validate_analysis(data, NOTICE, "test")["tasks"][0]["due_at"])
        data["tasks"][0]["evidence"] = "报名截止：12月05日 17:00"
        self.assertIsNone(validate_analysis(data, "报名截止：12月05日 17:00", "test")["tasks"][0]["due_at"])
        data["entities"][0]["evidence"] = "原文不存在的地点"
        self.assertFalse(validate_analysis(data, NOTICE, "test")["entities"][0]["verified"])

    def test_event_not_misused_as_registration_deadline(self):
        data = analysis()
        data["tasks"][0] = {"title": "完成报名", "due_at": "2026-12-06T14:00:00+08:00", "evidence": "活动时间：2026年12月06日 14:00"}
        self.assertIsNone(validate_analysis(data, NOTICE, "test")["tasks"][0]["due_at"])


class AITests(Base):
    def client(self, transport):
        client = AI(self.path / "ai", transport=transport)
        client.key = "sk-fixture-not-a-real-key"
        return client

    def test_contract_and_usage_without_network(self):
        captured = []
        def fake(payload, key):
            captured.append(payload)
            return response(analysis())
        client = self.client(fake)
        result = client.analyze(NOTICE)
        self.assertEqual(result["analysis"]["provider"], "openai")
        self.assertEqual(captured[0]["response_format"], {"type": "json_object"})
        self.assertFalse(captured[0]["store"])
        self.assertEqual(client.status()["usage"]["calls"], 1)
        self.assertNotIn(client.key, json.dumps(client.status()))

    def test_unconfigured_is_explicit_not_fake_success(self):
        client = self.client(lambda *_: self.fail("should not call transport"))
        client.key = ""
        with self.assertRaises(Problem) as context:
            client.analyze(NOTICE)
        self.assertEqual(context.exception.status, 422)

    def test_bad_json_truncation_and_refusal(self):
        for reply in ({"choices": []}, {"choices": [{"message": {"content": "not JSON"}}]},
                      {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]},
                      {"choices": [{"message": {"refusal": "no"}}]}):
            client = self.client(lambda *_: reply)
            with self.assertRaises(Problem):
                client.analyze(NOTICE)
            self.assertFalse(client.lock.locked())

    def test_concurrent_ai_is_bounded(self):
        client = self.client(lambda *_: response(analysis()))
        client.lock.acquire()
        with self.assertRaises(Problem) as context:
            client.analyze(NOTICE)
        self.assertEqual(context.exception.status, 429)
        client.lock.release()

    def test_ask_citations_verified_and_notes_excluded(self):
        item = self.item()
        self.store.update(item["id"], {"revision": 1, "notes": "PRIVATE-NOTE"})
        def fake(payload, key):
            self.assertNotIn("PRIVATE-NOTE", json.dumps(payload))
            return response({"answer": "需要代码仓库、开发文档和演示视频。[1]", "citations": [item["id"]]})
        result = self.client(fake).ask("编程比赛提交什么材料", self.store.items())
        self.assertEqual(result["citations"][0]["id"], item["id"])
        forged = self.client(lambda *_: response({"answer": "伪造来源[1]", "citations": ["unknown-id"]}))
        with self.assertRaises(Problem):
            forged.ask("编程比赛", self.store.items())

    def test_no_retrieval_no_model_call(self):
        client = self.client(lambda *_: self.fail("irrelevant retrieval must not send content"))
        result = client.ask("量子计算论文", [])
        self.assertEqual(result["scope"], 0)
        self.assertEqual(result["citations"], [])

    def test_qa_source_list_without_inline_citation_is_rejected(self):
        item = self.item()
        client = self.client(lambda *_: response({"answer":"需要代码仓库。", "citations":[item["id"]]}))
        with self.assertRaises(Problem) as context:
            client.ask("编程比赛材料", self.store.items())
        self.assertEqual(context.exception.status, 502)

    def test_poster_size_and_type_guard(self):
        client = self.client(lambda *_: self.fail("invalid image must not be sent"))
        for data in ("data:text/html;base64,aA==", "data:image/png;base64,aA==", "https://example.com/a.png"):
            with self.assertRaises(Problem):
                client.analyze("", image=data)

    def test_poster_transcription_and_multimodal_contract(self):
        def fake(payload, key):
            user = payload["messages"][1]["content"]
            self.assertIsInstance(user, list)
            self.assertEqual(user[1]["type"], "image_url")
            self.assertTrue(user[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
            return response({**analysis(), "transcription": NOTICE})
        image = "data:image/jpeg;base64," + base64.b64encode((ROOT / "web" / "sample-poster.jpg").read_bytes()).decode()
        result = self.client(fake).analyze("", image=image)
        self.assertEqual(result["content"], NOTICE)
        self.assertTrue(result["analysis"]["tasks"][0]["verified"])

    def test_backend_config_and_environment_override(self):
        directory = self.path / "backend"
        directory.mkdir()
        (directory / "server.env").write_text('OPENAI_API_KEY=sk-fixture-server\nOPENAI_MODEL=gpt-4.1-mini\n', 'utf-8')
        with patch.dict("os.environ", {}, clear=True):
            client = AI(directory)
            self.assertEqual(client.key, "sk-fixture-server")
            self.assertNotIn(client.key, json.dumps(client.status()))
        with patch.dict("os.environ", {"OPENAI_API_KEY":"sk-fixture-env", "OPENAI_MODEL":"gpt-test"}, clear=True):
            client = AI(directory)
            self.assertEqual(client.key, "sk-fixture-env")
            self.assertEqual(client.model, "gpt-test")



class NetworkTests(unittest.TestCase):
    def test_chinese_html_declared_encoding_and_header_priority(self):
        payload = '<meta charset="gb2312"><p>校园报名通知</p>'.encode("gb2312")
        self.assertIn("校园报名通知", decode_body(payload))
        payload = '<meta charset="gb2312"><p>校园报名通知</p>'.encode("utf-8")
        self.assertIn("校园报名通知", decode_body(payload, "utf-8"))

    def test_atom_xhtml_body_is_preserved(self):
        atom = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>校园讲座</title><content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml"><p>报名截止：2026年12月5日</p><p>地点：图书馆</p></div></content></entry></feed>'
        with patch("app.network.download", return_value=(atom, "application/xml", "https://example.com/feed")):
            result = feed("https://example.com/feed")[0]
        self.assertIn("图书馆", result["content"])
        self.assertIn("报名截止", result["content"])
    def test_ssrf_rejects_private_mixed_and_metadata(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "192.168.1.1"):
            with patch("app.network.socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 80))]):
                with self.assertRaises(Problem):
                    resolve_public("http://example.com")
        with patch("app.network.socket.getaddrinfo", return_value=[(2,1,6,"",("8.8.8.8",80)),(2,1,6,"",("127.0.0.1",80))]):
            with self.assertRaises(Problem):
                resolve_public("http://example.com")
        for url in ("file:///etc/passwd", "http://user:password@example.com/", "https://example.com:9000/"):
            with self.assertRaises(Problem):
                resolve_public(url)

    def test_rss_atom_and_xml_entity_rejection(self):
        rss = '<rss><channel><item><title>比赛</title><link>https://example.com/1</link><description>&lt;p&gt;报名通知&lt;/p&gt;</description></item></channel></rss>'
        atom = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>讲座</title><link href="/2"/><summary>讲座通知</summary></entry></feed>'
        for payload, title in ((rss, "比赛"), (atom, "讲座")):
            with patch("app.network.download", return_value=(payload, "application/xml", "https://example.com/feed")):
                self.assertEqual(feed("https://example.com/feed")[0]["title"], title)
        with patch("app.network.download", return_value=('<!DOCTYPE rss [<!ENTITY x "x">]><rss/>', "application/xml", "https://example.com/feed")):
            with self.assertRaises(Problem):
                feed("https://example.com/feed")


class DeadlineProposalTests(Base):
    def prepared(self):
        content = NOTICE.replace("12月05日", "12月08日")
        raw = analysis()
        raw["tasks"][0].update(due_at="2026-12-08T17:00:00+08:00", evidence="报名截止：2026年12月08日 17:00")
        item = self.item(content=content, analysis=validate_analysis(raw, content, "fixture"))
        task = self.store.create_task(item["id"], {"title": "我自己的报名事项", "due_at": "2026-12-05T17:00:00+08:00", "remind_minutes": 60})
        return item, task, {"confirmed": True, "item_revision": item["revision"], "task_revision": task["revision"], "proposal_index": 0}

    def test_confirm_updates_original_and_preserves_user_choices(self):
        item, task, payload = self.prepared()
        self.store.update_task(task["id"], {"revision": task["revision"], "done": True})
        payload["task_revision"] += 1
        self.store.create_task(item["id"], {"title": "提交材料", "due_at": "2026-12-10T22:00:00+08:00"})
        self.store.apply_task_deadline(task["id"], {**payload, "due_at": "2099-01-01T00:00:00+08:00"})
        tasks = self.make_store(self.path / "test.sqlite3").tasks()
        updated = next(t for t in tasks if t["id"] == task["id"])
        self.assertEqual(len(tasks), 2)
        for key in ("id", "title", "created_at", "remind_minutes"):
            self.assertEqual(updated[key], task[key])
        self.assertTrue(updated["done"])
        self.assertEqual(updated["due_at"], "2026-12-08T17:00:00+08:00")
        self.assertEqual(updated["evidence"], "报名截止：2026年12月08日 17:00")
        self.assertEqual(updated["revision"], task["revision"] + 2)

    def test_confirmation_and_proposal_bounds(self):
        _, task, payload = self.prepared()
        for changes in ({"confirmed": False}, {"confirmed": "true"}, {"proposal_index": -1}, {"proposal_index": True}, {"proposal_index": 30}):
            with self.subTest(changes=changes), self.assertRaises(Problem):
                self.store.apply_task_deadline(task["id"], {**payload, **changes})
        self.assertEqual(self.store.tasks()[0]["due_at"], task["due_at"])

    def test_source_or_task_revision_change_blocks_stale_confirmation(self):
        item, task, payload = self.prepared()
        item = self.store.update(item["id"], {"revision": item["revision"], "content": "报名安排已取消"})
        with self.assertRaises(Problem) as error:
            self.store.apply_task_deadline(task["id"], payload)
        self.assertEqual(error.exception.status, 409)
        payload["item_revision"] = item["revision"]
        with self.assertRaises(Problem):
            self.store.apply_task_deadline(task["id"], payload)
        self.assertEqual(self.store.tasks()[0]["due_at"], task["due_at"])

    def test_rechecks_evidence_and_full_time_in_current_original(self):
        item, task, payload = self.prepared()
        original = self.store.get(item["id"])["analysis"]
        for changes in ({"evidence": "报名截止：12月08日 17:00"}, {"due_at": "2026-12-09T17:00:00+08:00"}, {"due_at": None}, {"evidence": "未出现在原文的依据"}):
            bad = copy.deepcopy(original)
            bad["tasks"][0].update(changes, verified=True)
            item = self.store.update(item["id"], {"revision": item["revision"], "analysis": bad})
            payload["item_revision"] = item["revision"]
            with self.subTest(changes=changes), self.assertRaises(Problem):
                self.store.apply_task_deadline(task["id"], payload)
            self.assertEqual(self.store.tasks()[0]["due_at"], task["due_at"])

    def test_deleted_source_and_duplicate_target_are_rejected(self):
        item, task, payload = self.prepared()
        self.store.create_task(item["id"], {"title": task["title"], "due_at": "2026-12-08T17:00:00+08:00"})
        with self.assertRaises(Problem):
            self.store.apply_task_deadline(task["id"], payload)
        item = self.store.update(item["id"], {"revision": item["revision"], "deleted": True})
        payload["item_revision"] = item["revision"]
        with self.assertRaises(Problem):
            self.store.apply_task_deadline(task["id"], payload)

    def test_concurrent_confirmation_applies_only_once(self):
        _, task, payload = self.prepared()
        def apply(_):
            try:
                self.store.apply_task_deadline(task["id"], payload)
                return 200
            except Problem as error:
                return error.status
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(apply, range(2))), [200, 409])
        updated = self.store.tasks()[0]
        self.assertEqual(updated["revision"], task["revision"] + 1)
        self.assertEqual(len(self.store.tasks()), 1)


class HTTPTests(Base):
    def setUp(self):
        super().setUp()
        self.server = self.make_server(("127.0.0.1", 0), self.path / "http")
        self.owner = self.server.accounts.register({"account":"test-owner", "name":"Test Owner", "password":"fixture-password-123"})
        self.token = self.server.accounts.new_session(self.owner)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        super().tearDown()

    def request(self, path, body=None, auth=True, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        values = {"Authorization": "Bearer " + self.token} if auth else {}
        if body is not None:
            values["Content-Type"] = "application/json"
        values.update(headers or {})
        connection.request("POST" if body is not None else "GET", path, body=json.dumps(body).encode() if body is not None else None, headers=values)
        result = connection.getresponse()
        raw = result.read()
        code, returned = result.status, dict(result.getheaders())
        connection.close()
        return code, raw, returned

    def test_auth_bootstrap_host_and_origin(self):
        self.assertEqual(self.request("/api/items", auth=False)[0], 401)
        code, _, headers = self.request("/", auth=False)
        self.assertEqual(code, 200)
        self.assertNotIn("Set-Cookie", headers)
        code, _, headers = self.request("/api/auth/login", {"account":"test-owner", "password":"fixture-password-123"}, auth=False)
        self.assertEqual(code, 200)
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", headers["Set-Cookie"])
        self.assertEqual(self.request("/api/items", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("/api/demo", {}, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("/api/items", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("/%2e%2e/server.py")[0], 404)

    def test_http_create_duplicate_task_and_export(self):
        payload = {"title": "测试比赛", "content": NOTICE, "category": "比赛"}
        code, raw, _ = self.request("/api/items", payload)
        self.assertEqual(code, 201)
        item = json.loads(raw)
        self.assertEqual(self.request("/api/items", payload)[0], 409)
        self.assertEqual(self.request("/api/items/" + item["id"] + "/tasks", {"title": "报名", "due_at": "2026-12-05T17:00:00+08:00"})[0], 201)
        code, data, headers = self.request("/api/calendar")
        self.assertEqual(code, 200)
        self.assertIn(b"BEGIN:VEVENT", data)
        self.assertIn("attachment", headers["Content-Disposition"])
        backup = json.loads(self.request("/api/export")[1])
        self.assertEqual(len(backup["tasks"]), 1)
        self.assertNotIn(self.token, json.dumps(backup))

    def test_ai_unconfigured_and_malformed_input(self):
        self.server.ai.key = ""
        self.assertEqual(self.request("/api/analyze", {"content": NOTICE})[0], 503)
        self.assertEqual(self.request("/api/items", [1, 2])[0], 400)
        self.assertEqual(self.request("/api/items", {"title": "", "content": ""})[0], 400)
        self.assertEqual(self.request("/api/auth/login", {"account":"test-owner", "password":"wrong"}, auth=False)[0], 401)

    def test_apply_deadline_endpoint_and_account_isolation(self):
        content = NOTICE.replace("12月05日", "12月08日")
        raw = analysis()
        raw["tasks"][0].update(due_at="2026-12-08T17:00:00+08:00", evidence="报名截止：2026年12月08日 17:00")
        item = json.loads(self.request("/api/items", {"title": "更新验收", "content": content, "analysis": validate_analysis(raw, content, "fixture")})[1])
        task = json.loads(self.request("/api/items/" + item["id"] + "/tasks", {"title": "报名", "due_at": "2026-12-05T17:00:00+08:00"})[1])
        path = "/api/tasks/" + task["id"] + "/apply-deadline"
        payload = {"confirmed": True, "item_revision": item["revision"], "task_revision": task["revision"], "proposal_index": 0}
        self.assertEqual(self.request(path, payload, auth=False)[0], 401)
        other = self.server.accounts.register({"account": "deadline-other", "password": "fixture-other-123"})
        token = self.server.accounts.new_session(other)
        self.assertEqual(self.request(path, payload, headers={"Authorization": "Bearer " + token})[0], 404)
        self.assertEqual(self.request(path, {**payload, "confirmed": False})[0], 400)
        self.assertEqual(self.request(path, payload)[0], 200)
        self.assertEqual(self.request(path, payload)[0], 409)
        tasks = json.loads(self.request("/api/tasks")[1])["tasks"]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["id"], task["id"])
        self.assertEqual(tasks[0]["due_at"], "2026-12-08T17:00:00+08:00")
        self.assertIn(b"DTSTART:20261208T090000Z", self.request("/api/calendar")[1])

    def test_delete_task_endpoint_isolated_and_reversible(self):
        item = json.loads(self.request("/api/items", {"title": "单条删除验收", "content": NOTICE})[1])
        task = json.loads(self.request("/api/items/" + item["id"] + "/tasks", {"title": "多余报名", "due_at": "2026-12-07T17:00:00+08:00"})[1])
        path = "/api/tasks/" + task["id"]
        payload = {"revision": task["revision"], "deleted": True}
        other = self.server.accounts.register({"account": "delete-other", "password": "fixture-other-123"})
        token = self.server.accounts.new_session(other)
        self.assertEqual(self.request(path, payload, auth=False)[0], 401)
        self.assertEqual(self.request(path, payload, headers={"Authorization": "Bearer " + token})[0], 404)
        code, raw, _ = self.request(path, payload)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(self.request("/api/tasks")[1])["tasks"], [])
        self.assertEqual(self.request(path, payload)[0], 409)
        self.assertEqual(self.request(path, {"revision": json.loads(raw)["revision"], "deleted": False})[0], 200)
        self.assertEqual(json.loads(self.request("/api/tasks")[1])["tasks"][0]["id"], task["id"])

    def test_users_are_isolated_for_reads_writes_search_and_export(self):
        item = json.loads(self.request("/api/items", {"title":"Private A", "content":NOTICE})[1])
        self.request("/api/items/"+item["id"]+"/tasks", {"title":"Private task A"})
        other = self.server.accounts.register({"account":"test-other", "password":"fixture-password-456"})
        token = self.server.accounts.new_session(other)
        headers = {"Authorization":"Bearer "+token}
        self.assertEqual(json.loads(self.request("/api/items", headers=headers)[1])["items"], [])
        self.assertEqual(json.loads(self.request("/api/tasks", headers=headers)[1])["tasks"], [])
        self.assertEqual(json.loads(self.request("/api/items?q=%E6%8A%A5%E5%90%8D", headers=headers)[1])["items"], [])
        self.assertEqual(self.request("/api/items/"+item["id"], {"revision":1,"title":"Attempted overwrite"}, headers=headers)[0],404)
        self.assertEqual(self.request("/api/items/"+item["id"]+"/tasks", {"title":"Attempted task"}, headers=headers)[0],404)
        backup=json.loads(self.request("/api/export", headers=headers)[1])
        self.assertEqual(backup["items"],[])
        self.assertEqual(self.server.user_store(self.owner["id"]).get(item["id"])["title"],"Private A")

    def test_registration_password_storage_and_logout(self):
        code, raw, headers=self.request("/api/auth/register", {"account":"new-user", "name":"New User", "password":"fixture-strong-password"}, auth=False)
        self.assertEqual(code,201)
        user=json.loads(raw)["user"]
        self.assertEqual(set(user),{"id","account","name"})
        cookie=headers["Set-Cookie"].split(";")[0]
        self.assertEqual(self.request("/api/me",auth=False,headers={"Cookie":cookie})[0],200)
        self.request("/api/auth/logout",{},auth=False,headers={"Cookie":cookie})
        self.assertEqual(self.request("/api/me",auth=False,headers={"Cookie":cookie})[0],401)
        with self.server.accounts.connect() as db:
            row=db.execute("SELECT password_hash FROM users WHERE id=?",(user["id"],)).fetchone()
        self.assertNotEqual(row["password_hash"],"fixture-strong-password")
        self.assertEqual(len(row["password_hash"]),64)

    def test_no_browser_key_configuration_and_per_user_ai_quota(self):
        self.server.ai.key="sk-fixture-hidden-owner-key"
        status=json.loads(self.request("/api/ai-status")[1])
        self.assertEqual(set(status),{"configured","quota"})
        self.assertNotIn(self.server.ai.key,json.dumps(status))
        self.assertEqual(self.request("/api/settings",{"key":"overwrite-attempt"})[0],404)
        self.assertEqual(self.server.ai.key,"sk-fixture-hidden-owner-key")
        self.server.ai_daily_limit=1
        self.server.ai.transport=lambda *_: response(analysis())
        self.assertEqual(self.request("/api/analyze",{"content":NOTICE})[0],200)
        self.assertEqual(self.request("/api/analyze",{"content":NOTICE})[0],429)
        status=json.loads(self.request("/api/ai-status")[1])
        self.assertEqual(status["quota"],{"used":1,"limit":1})

    def test_batch_import_retains_similar_updates_but_rejects_exact_duplicates(self):
        first = {"title":"第一版报名通知", "content":NOTICE, "url":"https://example.com/version1"}
        second = {"title":"更正后的报名通知", "content":NOTICE.replace("12月05日", "12月08日"),
                  "url":"https://example.com/version2", "allow_similar":True}
        self.assertEqual(self.request("/api/items", first)[0],201)
        self.assertEqual(self.request("/api/items", second)[0],201)
        self.assertEqual(self.request("/api/items", {**first,"allow_similar":True})[0],409)
        self.assertEqual(len(json.loads(self.request("/api/items")[1])["items"]),2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
