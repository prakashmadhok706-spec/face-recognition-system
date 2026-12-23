"""Local continuous attendance checks using an isolated test database.

Default: replay local enrolled sample directories, in order. With --webcam ID,
read live OpenCV frames for that ID only during the test. No frames are saved.
"""

import argparse
import base64
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import browser_check
import cv2
import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SOURCE = """
navigator.mediaDevices.getUserMedia = async () => {
  const surface = document.createElement('canvas');
  surface.width=640; surface.height=480;
  const ctx=surface.getContext('2d');
  const stream=surface.captureStream(15);
  async function draw(){
    if (!stream.active) return;
    const frame = new Image();
    frame.src='data:image/jpeg;base64,' + await window.testFrame();
    await frame.decode();
    ctx.drawImage(frame,0,0);
    setTimeout(draw,70);
  }
  await draw();
  return stream;
};
"""


def run(ids, live):
    if not ids or not all(s.isdigit() for s in ids):
        raise ValueError("Specify numeric student IDs")
    if live and len(ids) != 1:
        raise ValueError("Use one expected ID for a live run")
    database = None

    def prepare(root, work):
        nonlocal database
        database = root / "qa.db"
        (root / "data").mkdir()
        shutil.copyfile(ROOT / "data/classifier.xml", root / "data/classifier.xml")
        with (work / "test_server.py").open("a") as seed:
            seed.write(f"""
with SessionLocal() as db:
    for sid in {ids!r}:
        db.add(User(role='student', name='Test '+sid, student_id=sid,
                    email=sid+'@example.test', password_hash='!'))
    db.commit()
""")

    def check(url, password):
        camera = None
        current = None
        frames = {}
        if not live:
            for sid in ids:
                img = cv2.imread(str(min((ROOT / "dataset" / sid).glob("*.jpg"))))
                frame = np.full((480, 640, 3), 115, np.uint8)
                frame[140:340, 220:420] = cv2.resize(img, (200, 200))
                frames[sid] = frame

        def read_frame():
            if current is None:
                frame = np.zeros((480, 640, 3), np.uint8)
            elif live:
                ok, frame = camera.read()
                if not ok:
                    raise RuntimeError("Webcam frame unavailable")
            else:
                frame = frames[current]
            return base64.b64encode(cv2.imencode(".jpg", frame)[1]).decode("ascii")

        def records():
            with closing(sqlite3.connect(database)) as db:
                return db.execute(
                    "SELECT student_id,status FROM attendances ORDER BY id"
                ).fetchall()

        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                channel="chrome", headless=True, chromium_sandbox=True
            )
            try:
                context = browser.new_context()
                context.route(
                    "**/*",
                    lambda r: (
                        r.continue_() if r.request.url.startswith(url) else r.abort()
                    ),
                )
                page = context.new_page()
                page.set_default_timeout(10000)
                page.expose_function("testFrame", read_frame)
                page.add_init_script(SOURCE)
                errors = []
                calls = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "request",
                    lambda r: (
                        calls.append(1) if r.url.endswith("/face-recognize") else None
                    ),
                )
                page.goto(url)

                def click(name):
                    page.get_by_role("button", name=name, exact=True).first.click()

                click("Login as Admin")
                page.locator("input:visible").first.fill("admin@example.test")
                page.get_by_placeholder("Enter your password", exact=True).fill(
                    password
                )
                click("Sign In to Admin Portal")
                page.locator("nav").get_by_text("Face AI", exact=True).click()
                click("Start continuous attendance")
                page.get_by_text("Ready for the next student.", exact=True).wait_for()
                assert not records()
                if live:
                    camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)
                    if not camera.isOpened():
                        camera = cv2.VideoCapture(0)
                    assert camera.isOpened()
                for index, sid in enumerate(ids, 1):
                    current = sid
                    page.get_by_text(f"{index} newly marked", exact=True).wait_for(
                        timeout=16000
                    )
                    assert records() == [(s, "Present") for s in ids[:index]], records()
                    print("Confirmed new attendance", index, flush=True)
                page.wait_for_timeout(3600)
                assert len(records()) == len(ids)
                current = None
                if camera is not None:
                    camera.release()
                page.get_by_text("Ready for the next student.", exact=True).wait_for()
                if not live:
                    current = ids[0]
                    page.get_by_text(
                        "Attendance already marked", exact=False
                    ).first.wait_for()
                    assert len(records()) == len(ids)
                click("Stop continuous attendance")
                stopped = len(calls)
                page.wait_for_timeout(2200)
                assert len(calls) == stopped
                assert not errors, errors
                print(
                    "PASS: one start, correct rows, no repeat, clear frame and stop",
                    flush=True,
                )
            finally:
                if camera is not None:
                    camera.release()
                browser.close()

    browser_check.run(check, prepare)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--webcam", action="store_true")
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()
    run(args.ids, args.webcam)
