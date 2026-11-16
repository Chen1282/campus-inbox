"""Package committed source only; never include local data or credentials."""
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "submission" / "generated"


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def main():
    if git("status", "--porcelain").strip():
        raise SystemExit("Commit the current source changes before packaging. No files were packaged.")
    revision = git("rev-parse", "HEAD").decode().strip()
    files = [x.decode("utf-8") for x in git("ls-files", "-z").split(b"\0") if x]
    for name in files:
        p = Path(name)
        if p.parts[0] in ("data", "artifacts", ".git", ".venv") or p.name == ".env":
            raise SystemExit("Refusing to package sensitive local state: " + name)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / "campus-inbox-source-v1.2.0.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.writestr("campus-inbox/" + name, git("show", revision + ":" + name))
        z.writestr("campus-inbox/BUILD-INFO.json", json.dumps({"version": "1.2.0", "commit": revision,
                       "source": "committed Git tree", "contains_user_data": False}, indent=2))
    bundle = OUTPUT / "campus-inbox-history.bundle"
    subprocess.run(["git", "-C", str(ROOT), "bundle", "create", str(bundle), "--all"], check=True)
    sums = []
    for path in (archive, bundle):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        sums.append(digest + "  " + path.name)
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", "utf-8")
    print("Source ZIP: " + str(archive))
    print("Git history: " + str(bundle))
    print("Commit: " + revision)


if __name__ == "__main__":
    main()
