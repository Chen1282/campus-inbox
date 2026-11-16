"""Save a private cloud connection without terminal history or echoed secrets."""
import argparse
import getpass
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core import Problem
from app.postgres import normalize_database_url


def main():
    parser = argparse.ArgumentParser(description="保存私密 PostgreSQL 连接配置")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "cloud-test")
    args = parser.parse_args()
    try:
        value = normalize_database_url(getpass.getpass("Neon/PostgreSQL connection URL (hidden): ").strip())
    except Problem as error:
        parser.exit(1, error.message + "\nNothing was saved.\n")
    target = args.data_dir / "database.env"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write("DATABASE_URL=" + value + "\n")
    temporary.replace(target)
    print("Cloud database configuration saved. No connection was sent or tested.")
    print("Default cloud-test configuration keeps the existing local SQLite workspace separate.")
    print('Next: python scripts/check_database.py --data-dir "' + str(args.data_dir) + '"')


if __name__ == "__main__":
    main()
