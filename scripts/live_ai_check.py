"""Opt-in live GPT acceptance on synthetic data. Exactly three billable requests."""
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ai import AI
from app.core import Problem, now


def poster_checks(vision):
    analysis = vision["analysis"]
    def found(value):
        return any(t.get("due_at") == value and t.get("verified") for t in analysis["tasks"]) or any(
            e.get("value") == value and e.get("verified") for e in analysis["entities"])
    return {"poster_transcription": "编程挑战赛" in vision["content"],
            "poster_registration_date": found("2026-12-05T17:00:00+08:00"),
            "poster_submission_date": found("2026-12-10T22:00:00+08:00")}


def main():
    if "--run" not in sys.argv:
        print("No requests made. Configure OPENAI_API_KEY or data/server.env, then run with --run.")
        print("This check sends only original synthetic fixtures and makes 3 billable OpenAI requests.")
        return 0
    client = AI(ROOT / "data")
    if not client.key:
        print("No key found. Configure OPENAI_API_KEY or data/server.env on the backend.")
        return 2
    content = (ROOT / "examples" / "演示通知.txt").read_text("utf-8")
    poster = ROOT / "web" / "sample-poster.jpg"
    if not poster.exists():
        print("Synthetic poster fixture is missing. No requests made.")
        return 2
    try:
        extracted = client.analyze(content, "校园创意编程挑战赛")["analysis"]
        image = "data:image/jpeg;base64," + base64.b64encode(poster.read_bytes()).decode()
        vision = client.analyze("", image=image)
        answer = client.ask("校园创意编程挑战赛要提交什么材料？", [{"id": "synthetic-fixture", "title": "校园创意编程挑战赛", "content": content, "tags": ["比赛"]}])
        checks = {
            "text_category": extracted["category"] == "比赛",
            "text_registration_deadline": any(t.get("due_at") == "2026-12-05T17:00:00+08:00" for t in extracted["tasks"]),
            "text_submission_deadline": any(t.get("due_at") == "2026-12-10T22:00:00+08:00" for t in extracted["tasks"]),
            **poster_checks(vision),
            "qa_valid_source": any(c["id"] == "synthetic-fixture" for c in answer["citations"]),
            "qa_materials": all(term in answer["answer"] for term in ("代码", "文档", "视频")),
        }
        report = {"tested_at": now(), "model": client.model, "live_api": True, "synthetic_data_only": True,
                  "passed": all(checks.values()), "checks": checks, "usage": client.status()["usage"]}
        output = ROOT / "artifacts" / "live-ai-check.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        (output.parent / "live-ai-details.json").write_text(json.dumps({"text": extracted, "poster": vision, "qa": answer}, ensure_ascii=False, indent=2), "utf-8")
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0 if report["passed"] else 1
    except Problem as error:
        print(json.dumps({"error": error.message, "status": error.status}, ensure_ascii=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
