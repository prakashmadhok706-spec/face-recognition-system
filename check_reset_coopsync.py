"""Exercise reset_coopsync.bat against disposable SQLite databases only."""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from contextlib import closing


def test():
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root = base / "test app"
        backend = root / "CoopSyncAI/backend"
        backend.mkdir(parents=True)
        for name in ("reset_coopsync.bat", "reset_coopsync.py"):
            shutil.copy2(source / name, root / name)
        shutil.copy2(source / "CoopSyncAI/backend/database.py", backend)
        env = dict(os.environ, LOCALAPPDATA=str(base / "local"),
                   PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
        for key in ("DATABASE_URL", "STORAGE_ROOT", "DATA_DIR"):
            env.pop(key, None)
        db = backend / "coopsync.db"

        def run(code):
            subprocess.run([sys.executable, "-c", "from database import *;init_db();" + code],
                           cwd=backend, env=env, check=True)

        def menu(keys, ok=True):
            result = subprocess.run(["cmd.exe", "/d", "/c", "reset_coopsync.bat"],
                                    cwd=root, env=env, input=keys + "\n\n", text=True,
                                    capture_output=True, timeout=60)
            assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
            return result.stdout

        def counts(path):
            with closing(sqlite3.connect(path)) as conn:
                return [conn.execute("SELECT count(*) FROM " + table).fetchone()[0]
                        for table in ("users", "attendances", "courses", "jobs",
                                      "student_skills", "course_enrollments")]

        run("s=SessionLocal();s.add_all([User(name=r,role=r,email=r+'@example.test',"
            "password_hash='!') for r in ['admin','student','trainer']]);s.commit()")
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("INSERT INTO attendances (user_id) VALUES (2)")
            conn.execute("INSERT INTO course_enrollments (student_id,course_id) VALUES (2,1)")
            conn.execute("INSERT INTO student_skills (user_id,skill_name) VALUES (2,'demo')")
            conn.commit()
        samples = ["attendance.csv", "CoopSyncAI/attendance.csv", "students.csv",
                   "data/classifier.xml", "data/classifier.xml.bak", "data/labels.csv",
                   "dataset/STU99/a.jpg", "CoopSyncAI/dataset/123/b.png",
                   "CoopSyncAI/backend/certificates/certificate_demo.pdf", "data/risk_classifier.joblib"]
        for name in samples + ["data/haarcascade_frontalface_default.xml", "dataset/123/notes.txt"]:
            f = root / name
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_bytes(b"test")
        initial = counts(db)
        backups = base / "local/CoopSyncAI/Backups"
        menu("0")
        menu("3\nwrong")
        assert counts(db) == initial and not backups.exists()
        backups.parent.mkdir(parents=True)
        backups.write_text("blocked")
        menu("3\nRESET FACTORY", False)
        assert counts(db) == initial and all((root / name).exists() for name in samples)
        backups.unlink()
        print("PASS cancel and failed backup")
        for i, word in enumerate(["ATTENDANCE", "STUDENTS", "FACTORY"], 1):
            before = counts(db)
            result = menu(f"{i}\nRESET {word}")
            assert "Reset complete" in result, result
            backup = next(backups.glob("*-" + word + "-*"))
            assert counts(backup / db.relative_to(root)) == before
            assert (backup / "manifest.json").is_file()
            assert (root / "data/haarcascade_frontalface_default.xml").exists()
            assert (root / "dataset/123/notes.txt").exists()
            if i == 1:
                assert counts(db) == [initial[0], 0, *initial[2:]]
                assert all((root / f).exists() for f in samples[2:])
                assert (backup / samples[0]).read_bytes() == b"test"
                with closing(sqlite3.connect(db)) as conn:
                    conn.execute("INSERT INTO attendances (user_id) VALUES (2)")
                    conn.commit()
            elif i == 2:
                assert counts(db) == [2, 0, *initial[2:4], 0, 0]
                assert all(not (root / f).exists() for f in samples)
                assert all((backup / f).read_bytes() == b"test" for f in samples[2:])
            else:
                assert counts(db) == [0]*6
                run("")
                assert counts(db) == [0]*6
            print("PASS", word, "and backup")


if __name__ == "__main__":
    test()

