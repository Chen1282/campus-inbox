"""Check local runtime without contacting external services or reading API keys."""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    checks = []
    checks.append(("Python >= 3.11", sys.version_info >= (3, 11), sys.version.split()[0]))
    with sqlite3.connect(":memory:") as db:
        try:
            db.execute("CREATE VIRTUAL TABLE test USING fts5(body, tokenize='trigram')")
            checks.append(("SQLite FTS5 trigram", True, sqlite3.sqlite_version))
        except sqlite3.OperationalError:
            checks.append(("SQLite FTS5 trigram", False, "Use the official current Python distribution"))
    checks.append(("Application assets", all((ROOT / "web" / p).is_file() for p in ("index.html", "app.js", "style.css")), "web/"))
    temp_root = ROOT / "artifacts" / "doctor"
    temp_root.mkdir(parents=True, exist_ok=True)
    try:
        from app.core import Store
        with tempfile.TemporaryDirectory(dir=temp_root) as directory:
            store = Store(Path(directory) / "doctor.sqlite3")
            item = store.create({"title": "Runtime check", "content": "Persistence and search check"})
            checks.append(("SQLite persistence", store.get(item["id"])["title"] == "Runtime check", "isolated temporary database"))
    except Exception as error:
        checks.append(("SQLite persistence", False, type(error).__name__))
    for name, passed, detail in checks:
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
    print("OpenAI connectivity: not tested; configure the backend and run scripts/live_ai_check.py --run.")
    return 0 if all(passed for _, passed, _ in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
