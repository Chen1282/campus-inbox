"""Owner-only terminal setup; password input is hidden and never logged."""
import getpass
import os
from pathlib import Path


def main():
    target = Path(__file__).resolve().parents[1] / "data" / "server.env"
    key = getpass.getpass("OpenAI API Key (hidden): ").strip()
    if not key or any(c.isspace() for c in key):
        raise SystemExit("Key is empty or invalid. Nothing was saved.")
    model = input("Model [gpt-4.1-mini]: ").strip() or "gpt-4.1-mini"
    import re
    if not re.fullmatch(r"[A-Za-z0-9._:-]+", model):
        raise SystemExit("Model name is invalid. Nothing was saved.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write("OPENAI_API_KEY=" + key + "\nOPENAI_MODEL=" + model + "\n")
    temporary.replace(target)
    print("Backend configuration saved. Restart the server to apply. Users do not need a key.")


if __name__ == "__main__":
    main()
