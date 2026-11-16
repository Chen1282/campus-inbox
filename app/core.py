"""Persistence, validation, extraction and retrieval. No network side effects."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

TZ = timezone(timedelta(hours=8))
CATEGORIES = ("比赛", "讲座", "活动", "课程", "其他")
STATUSES = ("pending", "processed", "archived")
MAX_TEXT = 60000


class Problem(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status
        super().__init__(message)


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def text(value, limit=MAX_TEXT):
    if not isinstance(value, str):
        raise Problem("文本字段格式不正确")
    if len(value) > limit:
        raise Problem(f"文本超过 {limit} 字符，请拆分后保存")
    return value.replace("\x00", "").strip()


def date_value(value):
    if not value:
        return None
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if d.tzinfo is None:
            raise ValueError()
        if not 2000 <= d.year <= 2100:
            raise ValueError()
        return d.astimezone(TZ).isoformat(timespec="seconds")
    except (ValueError, TypeError, AttributeError):
        raise Problem("时间必须是 2000–2100 年间含时区的 ISO 日期")


def canonical_url(value):
    if not value:
        return ""
    value = text(value, 4096)
    try:
        p = urlsplit(value)
        p.port  # Validate malformed ports and bracketed addresses before persistence.
    except ValueError:
        raise Problem("链接的主机或端口格式不正确")
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise Problem("请输入不含用户名密码的 http/https 链接")
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("from", "spm", "fbclid")]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", urlencode(query), ""))


def normalized(value):
    return re.sub(r"\W+", "", value.lower())


def grams(value):
    s = normalized(value)
    return {s[i:i + 3] for i in range(max(1, len(s) - 2))} if s else set()


class Reader(HTMLParser):
    """Extract visible text; never execute or return third-party markup."""
    BLOCKED = {"script", "style", "nav", "footer", "header", "noscript", "svg", "iframe", "form"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.stack = []
        self.parts, self.article, self.title_parts = [], [], []
        self.in_title = False
        self.in_article = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCKED:
            self.hidden += 1
            self.stack.append(tag)
        if tag == "title":
            self.in_title = True
        if tag in ("article", "main"):
            self.in_article += 1
        if not self.hidden and tag in ("p", "div", "br", "li", "h1", "h2", "h3", "section", "tr"):
            self.parts.append("\n")
            if self.in_article:
                self.article.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCKED and tag in self.stack:
            self.stack.remove(tag)
            self.hidden = max(0, self.hidden - 1)
        if tag == "title":
            self.in_title = False
        if tag in ("article", "main"):
            self.in_article = max(0, self.in_article - 1)
        if not self.hidden and tag in ("p", "div", "li", "h1", "h2", "h3", "section", "tr"):
            self.parts.append("\n")
            if self.in_article:
                self.article.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if not self.hidden and not self.in_title:
            self.parts.append(data)
            if self.in_article:
                self.article.append(data)

    def result(self):
        preferred = "".join(self.article)
        body = preferred if len(preferred.strip()) > 100 else "".join(self.parts)
        lines = [re.sub(r"[\t \r]+", " ", line).strip() for line in body.splitlines()]
        return {"title": "".join(self.title_parts).strip()[:240],
                "content": "\n\n".join(x for x in lines if x)[:MAX_TEXT]}


def read_html(html):
    reader = Reader()
    reader.feed(html)
    return reader.result()


def rule_analysis(content, title=""):
    lines = [x.strip() for x in content.splitlines() if x.strip()]
    category = "其他"
    for cat, pattern in (("比赛", r"比赛|竞赛|赛题|参赛"), ("讲座", r"讲座|报告会|学术报告"),
                         ("课程", r"作业|课程|选课"), ("活动", r"活动|招募|社团")):
        if re.search(pattern, title + content):
            category = cat
            break
    entities, tasks, warnings = [], [], []
    for line in lines:
        match = re.search(r"(20\d{2})[年/.-](\d{1,2})[月/.-](\d{1,2})日?(?:[^\d\n]{0,8}(\d{1,2})[:：](\d{2}))?", line)
        if match:
            role = "截止时间" if re.search(r"截止|截至|报名.*前|提交.*前", line) else "活动时间"
            due = None
            try:
                year, month, day, hour, minute = match.groups()
                if hour is not None:
                    due = datetime(int(year), int(month), int(day), int(hour), int(minute), tzinfo=TZ).isoformat()
                else:
                    datetime(int(year), int(month), int(day))
                    warnings.append("原文只给出日期，未给具体时刻，请手动确认。")
            except ValueError:
                warnings.append("原文包含无效日期，请核对。")
            entities.append({"name": role, "value": match.group(0), "evidence": line[:400], "verified": True})
            if role == "截止时间":
                task_title = "提交作品材料" if re.search(r"提交|材料", line) else "完成预约" if "预约" in line else "完成报名" if "报名" in line else "处理截止事项"
                tasks.append({"title": task_title, "due_at": due, "evidence": line[:400], "verified": True})
        for name, pat in (("地点", r"(?:活动地点|讲座地点|地点)[：:]\s*(.+)"),
                          ("主办方", r"(?:主办单位|主办方|主办)[：:]\s*(.+)"),
                          ("报名方式", r"(?:报名方式|报名链接)[：:]\s*(.+)")):
            m = re.search(pat, line)
            if m:
                entities.append({"name": name, "value": m.group(1)[:300], "evidence": line[:400], "verified": True})
    if re.search(r"明天|后天|本周|下周|今晚|月底", content):
        warnings.append("包含相对日期，需要结合通知发布时间确认，未自动换算。")
    if not re.search(r"20\d{2}[年/.-]", content) and re.search(r"\d{1,2}月\d{1,2}日", content):
        warnings.append("通知日期缺少年份，请手动确认。")
    return {"title": title or (lines[0][:100] if lines else "未命名通知"), "summary": "；".join(lines[:3])[:360],
            "category": category, "tags": [category] if category != "其他" else [],
            "entities": entities[:16], "tasks": tasks[:8], "warnings": list(dict.fromkeys(warnings)),
            "provider": "rules", "model": "local-rules-v1", "created_at": now()}


def validate_analysis(data, content, model):
    if not isinstance(data, dict):
        raise Problem("AI 返回的结构不是对象，请重试", 502)
    result = {"title": text(data.get("title", ""), 240), "summary": text(data.get("summary", ""), 1600),
              "category": data.get("category") if data.get("category") in CATEGORIES else "其他",
              "tags": [], "entities": [], "tasks": [], "warnings": [],
              "provider": "openai", "model": model, "created_at": now()}
    if not result["summary"]:
        raise Problem("AI 未返回有效摘要，请重试", 502)
    if not isinstance(data.get("tags", []), list):
        raise Problem("AI 返回的标签格式不正确", 502)
    for tag in data.get("tags", [])[:8]:
        if isinstance(tag, str) and tag.strip():
            result["tags"].append(tag.strip()[:24])
    evidence_base = re.sub(r"\s+", "", content)
    for kind in ("entities", "tasks"):
        values = data.get(kind, [])
        if not isinstance(values, list):
            raise Problem("AI 返回的字段格式不正确", 502)
        for row in values[:16]:
            if not isinstance(row, dict):
                continue
            evidence = text(row.get("evidence", ""), 500)
            verified = bool(evidence) and re.sub(r"\s+", "", evidence) in evidence_base
            if not verified:
                result["warnings"].append("部分提取未能匹配原文依据，已标记为待核对。")
            if kind == "entities":
                name, value = text(row.get("name", ""), 40), text(row.get("value", ""), 400)
                value_matches = bool(normalized(value)) and normalized(value) in normalized(evidence)
                if not value_matches:
                    try:
                        actual = datetime.fromisoformat(date_value(value))
                        explicit = re.search(r"(20\d{2})[年/.-](\d{1,2})[月/.-](\d{1,2})日?(?:[^\d\n]{0,8}(\d{1,2})[:：](\d{2}))?", evidence)
                        parts = tuple(map(int, explicit.groups())) if explicit and explicit[4] is not None else ()
                        value_matches = parts == (actual.year, actual.month, actual.day, actual.hour, actual.minute)
                    except (Problem, TypeError):
                        pass
                verified = verified and value_matches
                if not verified:
                    result["warnings"].append("部分实体的值未能与原文依据对应，请核对标记项。")
                result[kind].append({"name": name, "value": value,
                                     "evidence": evidence, "verified": verified})
            else:
                due = None
                if row.get("due_at"):
                    try:
                        due = date_value(row["due_at"]) if verified else None
                        if due:
                            actual = datetime.fromisoformat(due)
                            explicit = re.search(r"(20\d{2})[年/.-](\d{1,2})[月/.-](\d{1,2})日?(?:[^\d\n]{0,8}(\d{1,2})[:：](\d{2}))?", evidence)
                            parts = tuple(map(int, explicit.groups())) if explicit and explicit[4] is not None else ()
                            if parts != (actual.year, actual.month, actual.day, actual.hour, actual.minute):
                                due = None
                                result["warnings"].append("提取时间未能与依据中的完整日期和时刻对应，已清除，请手动确认。")
                            if re.search(r"报名|提交|预约", str(row.get("title", ""))) and re.search(r"活动时间|讲座时间|开始时间|集合时间", evidence) and not re.search(r"截止|截至|报名|提交|预约", evidence):
                                due = None
                                result["warnings"].append("活动开始时间不能作为报名或提交截止时间，已清除该候选时间。")
                    except Problem:
                        result["warnings"].append("AI 返回的日期无效，已移除，请手动设置。")
                result[kind].append({"title": text(row.get("title", ""), 180), "due_at": due,
                                     "evidence": evidence, "verified": verified})
    raw_warnings = data.get("warnings", [])
    if isinstance(raw_warnings, list):
        result["warnings"] += [x[:300] for x in raw_warnings[:8] if isinstance(x, str)]
    result["warnings"] = list(dict.fromkeys(result["warnings"]))
    return result


class Store:
    same_due = "due_at IS ?"

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS items (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
                    source TEXT NOT NULL, url TEXT NOT NULL, category TEXT NOT NULL,
                    tags TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                    starred INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '',
                    analysis TEXT, demo INTEGER NOT NULL DEFAULT 0, deleted INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items(id),
                    title TEXT NOT NULL, due_at TEXT, remind_minutes INTEGER NOT NULL DEFAULT 1440,
                    done INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '',
                    deleted INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE INDEX IF NOT EXISTS task_item ON tasks(item_id);
                CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED, body, tokenize='trigram');
                CREATE TRIGGER IF NOT EXISTS item_insert AFTER INSERT ON items BEGIN
                  INSERT INTO search(id,body) VALUES(new.id, new.title||' '||new.content||' '||new.tags||' '||new.notes||' '||coalesce(new.analysis,''));
                END;
                CREATE TRIGGER IF NOT EXISTS item_update AFTER UPDATE ON items BEGIN
                  DELETE FROM search WHERE id=old.id;
                  INSERT INTO search(id,body) VALUES(new.id, new.title||' '||new.content||' '||new.tags||' '||new.notes||' '||coalesce(new.analysis,''));
                END;
            """)

            # Existing workspaces gain recoverable per-task removal without resetting data.
            db.execute("BEGIN IMMEDIATE")
            if "deleted" not in {row[1] for row in db.execute("PRAGMA table_info(tasks)")}:
                db.execute("ALTER TABLE tasks ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")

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

    def begin_write(self, db):
        db.execute("BEGIN IMMEDIATE")

    @staticmethod
    def unpack(row):
        d = dict(row)
        d["tags"] = json.loads(d["tags"])
        d["analysis"] = json.loads(d["analysis"]) if d["analysis"] else None
        for key in ("starred", "deleted", "demo"):
            d[key] = bool(d[key])
        return d

    def items(self, q="", deleted=False):
        sql, args = "SELECT * FROM items WHERE deleted=?", [int(deleted)]
        for token in q.strip().split()[:12]:
            if len(token) >= 3:
                sql += " AND id IN (SELECT id FROM search WHERE search MATCH ?)"
                args.append('"' + token.replace('"', '""') + '"')
            else:
                sql += " AND id IN (SELECT id FROM search WHERE instr(lower(body),lower(?))>0)"
                args.append(token)
        with self.connect() as db:
            return [self.unpack(r) for r in db.execute(sql + " ORDER BY created_at DESC,rowid DESC", args)]

    def get(self, item_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if not row:
            raise Problem("这条资料不存在", 404)
        return self.unpack(row)

    def duplicates(self, content, url="", exclude=""):
        source_grams = grams(content)
        matches = []
        for item in self.items():
            if item["id"] == exclude:
                continue
            exact_url = bool(url and canonical_url(item["url"]) == canonical_url(url))
            target = grams(item["content"])
            score = len(source_grams & target) / max(1, len(source_grams | target))
            exact = bool(content and normalized(content) == normalized(item["content"]))
            if exact_url or exact or (len(normalized(content)) >= 24 and score >= .42):
                matches.append({"id": item["id"], "title": item["title"], "score": round(score, 3),
                                "reason": "相同链接" if exact_url else "相同正文" if exact else "正文相似"})
        return sorted(matches, key=lambda x: x["score"], reverse=True)[:6]

    def create(self, data):
        title = text(data.get("title", ""), 240)
        content = text(data.get("content", ""))
        if not title or not content:
            raise Problem("标题和正文不能为空")
        category = data.get("category", "其他")
        if category not in CATEGORIES:
            raise Problem("分类不正确")
        tags = self.clean_tags(data.get("tags", []))
        item_id, timestamp = uuid.uuid4().hex, now()
        url = canonical_url(data.get("url", ""))
        analysis = data.get("analysis")
        if analysis is not None:
            if not isinstance(analysis, dict):
                raise Problem("分析格式不正确")
            if len(json.dumps(analysis)) > 30000:
                raise Problem("分析结果过长")
        with self.connect() as db:
            db.execute("""INSERT INTO items(id,title,content,source,url,category,tags,analysis,demo,created_at,updated_at)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       (item_id, title, content, text(data.get("source", "手动收集"), 100), url, category,
                        json.dumps(tags, ensure_ascii=False), json.dumps(analysis, ensure_ascii=False) if analysis else None,
                        int(bool(data.get("demo", False))), timestamp, timestamp))
        return self.get(item_id)

    @staticmethod
    def clean_tags(tags):
        if not isinstance(tags, list) or len(tags) > 12 or any(not isinstance(t, str) for t in tags):
            raise Problem("标签应为最多 12 个文本标签")
        return list(dict.fromkeys(text(t, 24) for t in tags if t.strip()))

    def update(self, item_id, data):
        with self.connect() as db:
            old = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
            if not old:
                raise Problem("资料不存在", 404)
            if data.get("revision") != old["revision"]:
                raise Problem("资料已在另一页面修改，请刷新后再保存", 409)
            values = {}
            for key, limit in (("title", 240), ("content", MAX_TEXT), ("source", 100), ("notes", 12000)):
                if key in data:
                    values[key] = text(data[key], limit)
                    if key in ("title", "content") and not values[key]:
                        raise Problem("标题和正文不能为空")
            for key, allowed in (("category", CATEGORIES), ("status", STATUSES)):
                if key in data:
                    if data[key] not in allowed:
                        raise Problem("分类或状态不正确")
                    values[key] = data[key]
            if "tags" in data:
                values["tags"] = json.dumps(self.clean_tags(data["tags"]), ensure_ascii=False)
            for key in ("starred", "deleted"):
                if key in data:
                    if not isinstance(data[key], bool):
                        raise Problem("状态格式不正确")
                    values[key] = int(data[key])
            if "analysis" in data:
                if data["analysis"] is not None and (not isinstance(data["analysis"], dict) or len(json.dumps(data["analysis"])) > 30000):
                    raise Problem("分析格式不正确")
                values["analysis"] = json.dumps(data["analysis"], ensure_ascii=False) if data["analysis"] is not None else None
            if "content" in values and values["content"] != old["content"]:
                values["analysis"] = None
            if values:
                values["updated_at"] = now()
                clauses = ",".join(f"{k}=?" for k in values)
                changed = db.execute(f"UPDATE items SET {clauses},revision=revision+1 WHERE id=? AND revision=?", [*values.values(), item_id, old["revision"]])
                if changed.rowcount != 1:
                    raise Problem("资料已在另一页面修改，请刷新后再保存", 409)
        return self.get(item_id)

    def tasks(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("""SELECT t.*,i.title AS item_title,i.category,i.demo FROM tasks t
                JOIN items i ON i.id=t.item_id WHERE i.deleted=0 AND t.deleted=0 ORDER BY t.done,t.due_at IS NULL,t.due_at,t.created_at""")]

    def create_task(self, item_id, data):
        item = self.get(item_id)
        if item["deleted"]:
            raise Problem("回收站资料不能添加待办")
        title = text(data.get("title", ""), 180)
        if not title:
            raise Problem("待办标题不能为空")
        due = date_value(data.get("due_at"))
        minutes = data.get("remind_minutes", 1440)
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 0 <= minutes <= 43200:
            raise Problem("提醒提前量应为 0–43200 分钟")
        task_id = uuid.uuid4().hex
        with self.connect() as db:
            self.begin_write(db)
            inserted = db.execute(f"""INSERT INTO tasks(id,item_id,title,due_at,remind_minutes,evidence,created_at)
                SELECT ?,?,?,?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM tasks WHERE item_id=? AND title=? AND {self.same_due} AND deleted=0)""",
                (task_id, item_id, title, due, minutes, text(data.get("evidence", ""), 500), now(), item_id, title, due))
            if inserted.rowcount != 1:
                raise Problem("相同待办已存在，可在上方编辑或重新打开", 409)
        return next(t for t in self.tasks() if t["id"] == task_id)

    def update_task(self, task_id, data):
        with self.connect() as db:
            self.begin_write(db)
            old = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not old:
                raise Problem("待办不存在", 404)
            if data.get("revision") != old["revision"]:
                raise Problem("待办已变更，请刷新后再试", 409)
            values = {}
            if old["deleted"] and data.get("deleted") is not False:
                raise Problem("这条待办已删除", 404)
            if "deleted" in data:
                if not isinstance(data["deleted"], bool):
                    raise Problem("待办删除状态不正确")
                if old["deleted"] and db.execute(f"SELECT 1 FROM tasks WHERE item_id=? AND title=? AND {self.same_due} AND deleted=0 AND id<>?",
                                                 (old["item_id"], old["title"], old["due_at"], task_id)).fetchone():
                    raise Problem("已存在相同待办，无法重复恢复", 409)
                values["deleted"] = int(data["deleted"])
            if "done" in data:
                if not isinstance(data["done"], bool):
                    raise Problem("完成状态不正确")
                values["done"] = int(data["done"])
            if "due_at" in data:
                values["due_at"] = date_value(data["due_at"])
            if "title" in data:
                values["title"] = text(data["title"], 180)
                if not values["title"]:
                    raise Problem("待办标题不能为空")
            if values:
                changed = db.execute("UPDATE tasks SET " + ",".join(f"{k}=?" for k in values) + ",revision=revision+1 WHERE id=? AND revision=?", [*values.values(), task_id, old["revision"]])
                if changed.rowcount != 1:
                    raise Problem("待办已变更，请刷新后再试", 409)
        return {"ok": True, "revision": old["revision"] + bool(values)}

    def apply_task_deadline(self, task_id, data):
        if data.get("confirmed") is not True:
            raise Problem("请先核对原文并确认更新截止时间")
        index = data.get("proposal_index")
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            raise Problem("请选择有效的时间建议")
        with self.connect() as db:
            # Check the source and task revisions under the same write lock.
            self.begin_write(db)
            task = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task or task["deleted"]:
                raise Problem("待办不存在", 404)
            item = db.execute("SELECT * FROM items WHERE id=?", (task["item_id"],)).fetchone()
            if item["deleted"]:
                raise Problem("请先恢复资料，再更新时间", 409)
            if task["revision"] != data.get("task_revision") or item["revision"] != data.get("item_revision"):
                raise Problem("通知或待办已变更，请刷新后重新核对", 409)
            analysis = json.loads(item["analysis"]) if item["analysis"] else None
            if not analysis or not isinstance(analysis.get("tasks"), list) or index >= len(analysis["tasks"]):
                raise Problem("整理建议已失效，请重新整理通知", 409)
            # Recheck against current original text instead of trusting browser dates.
            candidate = analysis["tasks"][index]
            if not isinstance(candidate, dict):
                raise Problem("时间建议无效，请手动核对修改")
            checked = validate_analysis({**analysis, "tasks": [candidate]}, item["content"], analysis.get("model", ""))
            proposal = checked["tasks"][0]
            due = proposal["due_at"]
            if not proposal["verified"] or not due:
                raise Problem("该建议缺少能与原文核对的完整时间，请手动修改待办")
            if due == task["due_at"]:
                raise Problem("截止时间已经一致，无需更新", 409)
            if db.execute("SELECT 1 FROM tasks WHERE item_id=? AND title=? AND due_at=? AND id<>? AND deleted=0",
                          (task["item_id"], task["title"], due, task_id)).fetchone():
                raise Problem("已有相同事项与截止时间，请先核对现有待办", 409)
            db.execute("UPDATE tasks SET due_at=?,evidence=?,revision=revision+1 WHERE id=?",
                       (due, proposal["evidence"], task_id))
        return {"ok": True, "due_at": due}

    def export(self):
        with self.connect() as db:
            tasks = [dict(r) for r in db.execute("SELECT * FROM tasks WHERE deleted=0")]
        return {"format": "campus-inbox", "version": 1, "exported_at": now(),
                    "items": self.items() + self.items(deleted=True), "tasks": tasks}

    def restore(self, data):
        if not isinstance(data, dict) or data.get("format") != "campus-inbox" or data.get("version") != 1:
            raise Problem("这不是拾页 v1 备份")
        items, tasks = data.get("items"), data.get("tasks")
        if not isinstance(items, list) or not isinstance(tasks, list) or len(items) > 5000 or len(tasks) > 20000:
            raise Problem("备份结构或大小不正确")
        # Validate the complete import before starting an atomic, non-destructive insert.
        mapped = {}
        clean = []
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in mapped:
                raise Problem("备份资料 ID 无效或重复")
            mapped[item["id"]] = uuid.uuid4().hex
            title, content = text(item.get("title", ""), 240), text(item.get("content", ""))
            if not title or not content or item.get("category") not in CATEGORIES or item.get("status") not in STATUSES:
                raise Problem("备份资料内容无效")
            analysis = item.get("analysis")
            if analysis is not None and (not isinstance(analysis, dict) or len(json.dumps(analysis)) > 30000):
                raise Problem("备份分析无效")
            clean.append((mapped[item["id"]], title, content, text(item.get("source", "备份导入"), 100),
                          canonical_url(item.get("url", "")), item["category"], json.dumps(self.clean_tags(item.get("tags", [])), ensure_ascii=False),
                          item["status"], int(bool(item.get("starred"))), text(item.get("notes", ""), 12000),
                          json.dumps(analysis, ensure_ascii=False) if analysis else None, int(bool(item.get("demo"))),
                          int(bool(item.get("deleted"))), date_value(item.get("created_at")) or now(), now()))
        clean_tasks = []
        for task in tasks:
            if not isinstance(task, dict) or task.get("item_id") not in mapped:
                raise Problem("备份待办关联资料不存在")
            minutes = task.get("remind_minutes", 1440)
            if not isinstance(minutes, int) or not 0 <= minutes <= 43200:
                raise Problem("备份提醒提前量无效")
            task_title = text(task.get("title", ""), 180)
            if not task_title:
                raise Problem("备份待办标题无效")
            clean_tasks.append((uuid.uuid4().hex, mapped[task["item_id"]], task_title, date_value(task.get("due_at")),
                                minutes, int(bool(task.get("done"))), text(task.get("evidence", ""), 500), date_value(task.get("created_at")) or now()))
        with self.connect() as db:
            db.executemany("""INSERT INTO items(id,title,content,source,url,category,tags,status,starred,notes,analysis,demo,deleted,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", clean)
            db.executemany("INSERT INTO tasks(id,item_id,title,due_at,remind_minutes,done,evidence,created_at) VALUES(?,?,?,?,?,?,?,?)", clean_tasks)
        return {"items": len(clean), "tasks": len(clean_tasks)}


def calendar(tasks):
    def escape(s):
        return s.replace("\\", "\\\\").replace("\r", "").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")

    def stamp(s):
        return datetime.fromisoformat(s).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Campus Inbox//ZH", "CALSCALE:GREGORIAN"]
    for task in tasks:
        if not task["due_at"] or task["done"]:
            continue
        d = datetime.fromisoformat(task["due_at"])
        lines += ["BEGIN:VEVENT", f"UID:{task['id']}@campus-inbox.local", f"DTSTAMP:{stamp(now())}",
                  f"DTSTART:{stamp(task['due_at'])}", f"DTEND:{stamp((d + timedelta(minutes=15)).isoformat())}",
                  "SUMMARY:" + escape(task["title"]), "DESCRIPTION:" + escape(task["item_title"] + "\n" + task["evidence"]),
                  "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:拾页待办提醒",
                  f"TRIGGER:-PT{task['remind_minutes']}M", "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    # RFC 5545 folding: max 75 octets, never split UTF-8 code points.
    folded = []
    for line in lines:
        current = ""
        for char in line:
            if len((current + char).encode("utf-8")) > 75:
                folded.append(current)
                current = " "
            current += char
        folded.append(current)
    return "\r\n".join(folded) + "\r\n"


def retrieve(items, question, limit=8):
    q = normalized(question)
    qgrams = {q[i:i + 2] for i in range(max(0, len(q) - 1))}
    tokens = re.findall(r"[a-z0-9]{2,}|[\u4e00-\u9fff]{2,}", question.lower())
    ranked = []
    for item in items:
        body = normalized(item["title"] + " " + item["content"] + " " + " ".join(item["tags"]))
        score = sum(3 for token in tokens if token in body) + sum(1 for gram in qgrams if gram in body)
        if score:
            ranked.append((score, item))
    return [i for _, i in sorted(ranked, key=lambda x: x[0], reverse=True)[:limit]]
