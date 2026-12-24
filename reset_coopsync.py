"""Interactive, local-only CoopSync reset. Uses only the Python standard library."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime

ROOT = Path(__file__).resolve().parent
APP = Path("CoopSyncAI")
BACKEND = APP / "backend"
DB = BACKEND / "coopsync.db"
MARKER = BACKEND / ".no_demo_catalog"
OPTIONS = {
    "1": ("ATTENDANCE", "Clear attendance rows and attendance CSVs only."),
    "2": ("STUDENTS", "Clear attendance, students, faces, learning progress, certificates,\n"
          "   applications and risk history. Keep staff, settings, courses and jobs."),
    "3": ("FACTORY", "Clear all local accounts (including admins), records, catalog,\n"
          "   settings and trained models. Disable demo catalog seeding."),
}
DEPENDENTS = (
    "prediction_feedback", "student_interventions", "student_risk_predictions",
    "student_assessments", "student_skills", "job_applications", "certificates",
    "course_module_progress", "course_enrollments", "ml_model_metadata",
)
CATALOG = ("course_syllabi", "jobs", "courses", "institution_config")
KNOWN = set(DEPENDENTS + CATALOG + ("users", "attendances", "alembic_version"))


def check_path(root, rel):
    path = root
    for part in rel.parts:
        path /= part
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError(f"Linked path refused: {path}")
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError(f"Unexpected storage path: {path}")
    return path


def inventory(root, mode):
    files = set()
    for base in (Path("."), APP, BACKEND):
        files.add(base / "attendance.csv")
        if mode == "1":
            continue
        files.add(base / "students.csv")
        for name in ("classifier.xml", "classifier.xml.bak", "classifier_tmp.xml",
                     "labels.csv", "risk_classifier.joblib"):
            files.add(base / "data" / name)
        folder = check_path(root, base / "dataset")
        if folder.is_dir():
            for sub in folder.iterdir():
                check_path(root, sub.relative_to(root))
                if sub.is_dir():
                    for image in sub.iterdir():
                        if image.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp"):
                            files.add(image.relative_to(root))
                elif sub.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp"):
                    files.add(sub.relative_to(root))
    if mode != "1":
        folder = check_path(root, BACKEND / "certificates")
        for pattern in ("certificate_*.pdf", "qr_*.png"):
            for file in folder.glob(pattern):
                files.add(file.relative_to(root))
    return sorted(rel for rel in files if check_path(root, rel).is_file())


def guard(root):
    for key in ("DATABASE_URL", "STORAGE_ROOT", "DATA_DIR"):
        if os.getenv(key):
            raise ValueError(f"{key} is set. Custom storage is not supported.")
    env = root / BACKEND / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip().removeprefix("export ") in ("DATABASE_URL", "STORAGE_ROOT", "DATA_DIR") and value.strip():
                raise ValueError("Custom storage in .env is not supported.")
    for port in (8000, 5173):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise ValueError(f"Port {port} is active. Stop both project servers first.")
    for suffix in ("", "-wal", "-shm", "-journal"):
        check_path(root, Path(str(DB) + suffix))
    check_path(root, MARKER)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def snapshot(root, destination, files, mode):
    destination.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-") +
                                   OPTIONS[mode][0] + "-", dir=destination))
    print("Backup folder:", backup, flush=True)
    saved = backup / DB
    saved.parent.mkdir(parents=True)
    # Separate reader includes committed WAL records while the writer holds BEGIN IMMEDIATE.
    with closing(sqlite3.connect((root / DB).as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(saved)) as out:
        src.backup(out)
        out.execute("PRAGMA journal_mode=DELETE")
        if out.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Database backup failed its integrity check.")
    hashes = {str(DB): digest(saved)}
    for rel in files:
        target = backup / rel
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(root / rel, target)
        hashes[str(rel)] = digest(target)
        if hashes[str(rel)] != digest(root / rel):
            raise ValueError(f"Backup verification failed for {rel}")
    (backup / "manifest.json").write_text(json.dumps({
        "mode": OPTIONS[mode][0], "demo_disabled": (root / MARKER).exists(),
        "sha256": hashes}, indent=2), encoding="utf8")
    print("Verified database and", len(files), "affected files.", flush=True)
    return backup, hashes


def clear_rows(db, mode):
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
              if not row[0].startswith("sqlite_")}
    if not {"users", "attendances"} <= tables or tables - KNOWN:
        raise ValueError("Unexpected database schema. Reset cancelled.")
    db.execute("DELETE FROM attendances")
    if mode == "1":
        return
    for table in DEPENDENTS:
        if table in tables:
            db.execute(f'DELETE FROM "{table}"')
    if mode == "3":
        for table in CATALOG:
            if table in tables:
                db.execute(f'DELETE FROM "{table}"')
        db.execute("DELETE FROM users")
    else:
        db.execute("DELETE FROM users WHERE lower(role)='student'")
        if "courses" in tables:
            db.execute("UPDATE courses SET enrolled_count=0, progress_percentage=0")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Database relationship check failed.")


def reset(root, destination, mode):
    guard(root)
    files = inventory(root, mode)
    with closing(sqlite3.connect((root / DB).as_uri() + "?mode=rw", uri=True, timeout=2)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        backup, hashes = snapshot(root, destination, files, mode)
        removed = []
        made_marker = False
        try:
            clear_rows(db, mode)
            if mode == "3" and not (root / MARKER).exists():
                (root / MARKER).touch(exist_ok=False)
                made_marker = True
            for rel in files:
                path = check_path(root, rel)
                if digest(path) != hashes[str(rel)]:
                    raise ValueError(f"File changed during backup: {rel}")
                path.unlink()
                removed.append(rel)
            db.commit()
        except BaseException:
            db.rollback()
            if made_marker:
                (root / MARKER).unlink(missing_ok=True)
            for rel in removed:
                try:
                    shutil.copy2(backup / rel, root / rel)
                except OSError:
                    print("Restore this file manually from the backup:", rel)
            raise
    # Only remove now-empty sample folders, never unrelated files.
    for rel in files:
        if rel.parent.parent.name == "dataset":
            try:
                (root / rel.parent).rmdir()
            except OSError:
                pass
    return backup


def main():
    print("CoopSync AI - local reset\nSign out and close the portal, both servers and desktop tools first.")
    print("Do not sync old offline attendance after a reset. Clear any pending browser queue.")
    print("The backup includes private records. Keep it secure.")
    print("Configuration files, source code, reports and previous backups are preserved.\n")
    for key, (_, message) in OPTIONS.items():
        print(key + ".", message)
    print("0. Cancel")
    mode = input("Select 0, 1, 2 or 3: ").strip()
    if mode not in OPTIONS:
        print("Cancelled.")
        return
    guard(ROOT)
    destination = Path(os.environ["LOCALAPPDATA"]) / "CoopSyncAI" / "Backups"
    if destination.resolve().is_relative_to(ROOT):
        raise ValueError("Backups must be outside the project.")
    with closing(sqlite3.connect((ROOT / DB).as_uri() + "?mode=ro", uri=True)) as db:
        print("Database:", ROOT / DB)
        print("Attendance rows:", db.execute("SELECT count(*) FROM attendances").fetchone()[0])
        if mode != "1":
            print("Accounts to remove:", db.execute("SELECT count(*) FROM users" +
                  (" WHERE lower(role)='student'" if mode == "2" else "")).fetchone()[0])
    print("Files to clear:", len(inventory(ROOT, mode)))
    print("Backup location:", destination)
    word, description = OPTIONS[mode]
    print(description)
    if input(f"Type RESET {word} to confirm: ").strip() != "RESET " + word:
        print("Cancelled. No changes made.")
        return
    backup = reset(ROOT, destination, mode)
    print("Reset complete. Backup:", backup)
    print("Run start_coopsync.bat to restart.")
    if mode == "3":
        print("Register a new administrator. Default institution settings will be recreated.")
    elif mode == "1":
        print("Recalculate Early Warning predictions if needed.")


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print("Reset stopped:", exc or "Cancelled")
        sys.exit(1)
