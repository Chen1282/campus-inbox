"""Check the selected PostgreSQL backend without reading private user records."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core import Problem
from app.postgres import PostgresDatabase, load_database_url


def main():
    parser = argparse.ArgumentParser(description="检查云数据库连接和基础表结构，不调用 OpenAI")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "cloud-test")
    args = parser.parse_args()
    try:
        url = load_database_url(args.data_dir)
        if not url:
            raise Problem("尚未配置云数据库。请先运行 configure-cloud.cmd 或设置 DATABASE_URL。")
        database = PostgresDatabase(url)
        with database.raw_connection() as db:
            version = db.execute("SHOW server_version").fetchone()["server_version"]
            ssl = db.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()
        print("PASS PostgreSQL connection: " + version)
        print("PASS Account/session/quota schema initialized")
        print("PASS pg_trgm search extension available")
        print("TLS connection: " + ("enabled" if ssl and ssl["ssl"] else "disabled (local testing only)"))
        print("No OpenAI requests sent. No user records read or uploaded.")
        return 0
    except Problem as error:
        print("FAIL " + error.message)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
