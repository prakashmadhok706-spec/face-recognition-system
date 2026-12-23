"""Run from the project venv with Playwright and Chrome installed. Uses disposable local data."""

import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ADMIN = "Analytics|Attendance Roster|Early Warning AI|Face AI|QR Attendance|Programmes|Student ERP|Courses|Certificates|Job Portal|AI Advisor"
STUDENT = "My Analytics & Graphs|My Performance AI|My Courses|Face AI Attendance|QR Check-In|Programmes|My Certificates|Job Board|Student Directory|AI Advisor"
SEED = """
from main import app
from database import User, SessionLocal, Certificate, Course
from auth.security import hash_password
from fastapi.staticfiles import StaticFiles
import os
with SessionLocal() as db:
 for role, sid in [('admin','ADM998'), ('student','99001')]:
  user=User(name='Demo '+role,role=role,student_id=sid,email=role+'@example.test',password_hash=hash_password(os.environ['TEST_PASSWORD']))
  db.add(user)
  db.flush()
  if role=='student':
   course=db.query(Course).first()
   if course:
    db.add(Certificate(user_id=user.id,course_id=course.id,course_title=course.title,student_name=user.name,certificate_no='QA20260001',issue_date='2026-01-01'))
 db.commit()
app.mount('/', StaticFiles(directory='../web',html=True),name='web')
"""


@contextmanager
def sync_student(browser, url, password):
    context = browser.new_context()
    try:
        context.add_init_script("""
            let attempts = 0;
            navigator.geolocation.getCurrentPosition = callback => callback({
                coords: {latitude:28.6139, longitude:77.2090, accuracy: ++attempts === 1 ? 146 : 5},
                timestamp: Date.now()
            });
        """)
        context.route(
            "**/*",
            lambda r: r.continue_() if r.request.url.startswith(url) else r.abort(),
        )
        page = context.new_page()
        page.set_default_timeout(8000)
        page.goto(url)
        page.get_by_role("button", name="Login as Student").click()
        page.locator("input:visible").first.fill("student@example.test")
        page.get_by_placeholder("Enter your password", exact=True).fill(password)
        page.get_by_role("button", name="Sign In to Student Portal").click()
        yield page
    finally:
        context.close()


def check(url, password):
    failures = []
    passed = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", headless=True, chromium_sandbox=True
        )
        for role, labels in [("Admin", ADMIN), ("Student", STUDENT)]:
            check_role(browser, url, password, role, labels, passed, failures)
        browser.close()
    print("Passed actions:", len(passed), "Failures:", failures)
    if failures:
        raise AssertionError("Some browser checks failed")


def check_role(browser, url, password, role, labels, passed, failures):
    ctx = browser.new_context(viewport={"width": 1500, "height": 900})
    ctx.route(
        "**/*",
        lambda r: r.continue_() if r.request.url.startswith(url) else r.abort(),
    )
    p = ctx.new_page()
    p.set_default_timeout(6500)
    p.set_default_navigation_timeout(60000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)[:120]))
    p.on(
        "response",
        lambda r: (
            errors.append(str(r.status) + " " + r.url.split("?")[0].replace(url, ""))
            if r.status >= 400
            else None
        ),
    )
    messages = []
    p.on("dialog", lambda d: (messages.append(d.message), d.dismiss()))
    p.goto(url)

    def button(label):
        return p.get_by_role("button", name=label, exact=True).first

    button("Login as " + role).click()
    if role == "Admin":
        p.get_by_text(re.compile("Sign Up$")).first.click()
        p.get_by_text("Register Admin Account", exact=True).wait_for()
        p.get_by_text("Sign in here", exact=True).click()
    p.locator("input:visible").first.fill(role.lower() + "@example.test")
    p.get_by_placeholder("Enter your password", exact=True).fill(password)
    button("Sign In to " + role + " Portal").click()
    p.locator("main").wait_for(timeout=10000)
    main = p.locator("main")

    def visit(tab):
        nav = p.locator("nav").get_by_text(tab, exact=True)
        try:
            nav.click(timeout=1000)
        except PlaywrightError:
            p.reload()
            nav.click(timeout=5000)
        p.wait_for_timeout(600)
        main.get_by_text("Loading module...", exact=True).wait_for(state="hidden")
        body = main.inner_text()
        if "Something went wrong" in body or not body.strip():
            raise AssertionError(tab + " " + body[:160])

    def settle():
        p.wait_for_timeout(200)
        p.wait_for_load_state("networkidle", timeout=16000)
        if "Something went wrong" in main.inner_text():
            raise AssertionError(main.inner_text()[:160])

    def click(pattern):
        item = main.get_by_role("button", name=re.compile(pattern, re.IGNORECASE)).first
        item.click(timeout=2300)
        settle()

    def submit():
        main.locator("button[type=submit]:visible").last.click()
        settle()

    def fill(pattern, value):
        main.get_by_placeholder(re.compile(pattern, re.IGNORECASE)).first.fill(
            value, timeout=2000
        )

    def see(text):
        main.get_by_text(text, exact=False).first.wait_for(timeout=2800)

    def dismiss():
        close = main.get_by_role(
            "button", name=re.compile(r"^(Close|Cancel|Dismiss|Got it)", re.IGNORECASE)
        )
        if close.count():
            close.last.click()
        else:
            icons = main.locator("button:visible").filter(has=p.locator("svg.lucide-x"))
            if icons.count():
                icons.last.click()

    def download(pattern):
        with p.expect_download(timeout=4500) as info:
            click(pattern)
        assert info.value.path().stat().st_size > 0

    def course():
        click("Create New Course")
        fill("Distributed Operating", "Browser QA Computing")
        fill("syllabus and engineering", "Test syllabus")
        submit()
        see("Browser QA Computing")

    def job():
        click("Post New Job")
        for key, value in [
            ("Job Title", "Browser QA Analyst"),
            ("Organization", "Example"),
            ("Location", "Delhi"),
            ("Salary", "10000"),
            ("Required Skills", "Python"),
            ("Role Description", "Test role"),
        ]:
            fill(key, value)
        submit()
        see("Browser QA Analyst")

    def programme():
        click("New Programme")
        fill("Cooperative Audit", "Browser QA Programme")
        fill("15 Jan", "15 Jan 2027")
        submit()
        see("Browser QA Programme")

    def manual():
        click("Mark Manual")
        submit()
        main.get_by_title("Edit Attendance Status / Method").first.wait_for()

    def rosteredit():
        main.get_by_title("Edit Attendance Status / Method").first.click()
        click("Save|Update")

    def filters():
        for term in (
            "Computer Engineering",
            "Machine Learning",
            "Full-Stack",
            "Cybersecurity",
            "Cooperative Governance",
            "All Courses",
        ):
            click(term)
        field = main.get_by_placeholder(re.compile("Search popular"))
        field.fill("NoMatchingCourse999")
        assert not main.get_by_role("button", name=re.compile("Syllabus")).count()
        field.fill("")
        click("Syllabus")
        dismiss()

    def button_names():
        return "|".join(
            dict.fromkeys(
                main.locator("button:visible").evaluate_all(
                    "bs=>bs.map(b=>(b.disabled?'!':'')+(b.innerText.trim()||b.title||b.ariaLabel||'_'))"
                )
            )
        ).replace("\n", " ")

    def scenario(name, action):
        try:
            action()
            settle()
            errors.extend(messages)
            if errors:
                raise AssertionError(str(errors))
            passed.append((tab, name))
            print("OK", name, flush=True)
        except (PlaywrightError, AssertionError, OSError, ValueError, KeyError) as e:
            failures.append((tab, name))
            print(
                "FAIL",
                name,
                str(e).partition("\n")[0][:135],
                button_names()[-200:],
                errors,
                flush=True,
            )
        messages.clear()
        errors.clear()

    for tab in labels.split("|"):
        visit(tab)
        settle()
        if errors:
            failures.append((tab, list(errors)))
        print(role, tab, errors, flush=True)
        errors.clear()
        if tab == "Analytics":
            scenario("CSV", lambda: download("Export"))
            scenario("warning shortcut", lambda: click("Early Warning"))
        if tab == "Attendance Roster":
            scenario("mark", manual)
            scenario("edit", rosteredit)
            scenario("audit CSV", lambda: download("Export"))
            scenario("geofence", lambda: (click("Campus Geofence"), submit()))
            scenario(
                "remove test attendance",
                lambda: (
                    main.get_by_title("Delete Record").first.click(),
                    click("Confirm Delete"),
                ),
            )
        if tab == "Early Warning AI":
            scenario(
                "prediction",
                lambda: (
                    click("Recalculate"),
                    main.get_by_role("button", name=re.compile("Recalculate")).wait_for(
                        timeout=60000
                    ),
                ),
            )
            scenario("telemetry", lambda: click("Telemetry"))

            def train(label):
                with p.expect_response(
                    "**/api/risk/model/retrain", timeout=60000
                ) as result:
                    main.get_by_role("button", name=label).click()
                response = result.value.json()
                assert response.get("success"), response.get("error")
                settle()
                assert messages.pop() == str(response.get("message", "undefined"))

            scenario("logistic regression", lambda: train("Train Logistic Regression"))
            scenario("random forest", lambda: train("Retrain Random Forest"))
            dismiss()

            def intervene():
                click("Explain & Intervene")
                fill("Mandatory DSA", "Browser check")
                fill("Document specific", "Test feedback")
                click("Record Intervention")
                p.route("**/api/risk/feedback", lambda route: route.abort(), times=1)
                click("Overestimated Risk")
                see("Feedback was not saved")
                assert "Feedback Logged" not in main.inner_text()
                click("Accurate Prediction")
                see("Feedback Logged")
                dismiss()

            scenario("intervention", intervene)
        if tab.startswith("Face AI"):
            if role == "Student":
                assert not main.get_by_text("Launch Desktop OpenCV GUI").count()
            scenario("refresh", lambda: click("Refresh Roster"))
            scenario("simulation", lambda: click("Scan Face"))
            if role == "Admin":

                def training_request():
                    with p.expect_response("**/api/train") as result:
                        click("Train LBPH")
                    assert result.value.json().get("success")

                scenario("LBPH training request", training_request)

                def sample_options():
                    click("Web Face Enrollment")
                    for n in (75, 100, 50):
                        click(str(n) + " samples")
                    dismiss()

                scenario("enrollment options", sample_options)
        if tab.startswith("QR") and role == "Admin":
            scenario("QR refresh", lambda: click("Refresh Token"))
            scenario("switch scanner", lambda: click("Student Mobile"))
            scenario("switch broadcast", lambda: click("Trainer Broadcast"))

            def qr_test():
                with p.expect_response("**/attendance/qr/generate") as generated:
                    click("Refresh Token")
                token = generated.value.json()["raw_token"]
                with sync_student(browser, url, password) as student:
                    student.locator("nav").get_by_text(
                        "QR Check-In", exact=True
                    ).click()
                    student.get_by_placeholder(re.compile("Scan or paste")).fill(token)
                    with student.expect_response("**/attendance/qr/verify") as result:
                        student.get_by_role(
                            "button", name="Verify GPS & Mark Attendance"
                        ).click()
                    body = result.value.json()
                    assert body.get("success"), body.get("error")

            scenario("student QR and simulated GPS", qr_test)
        if tab == "Programmes":
            if role == "Admin":
                scenario("add programme", programme)
            for term in [
                "Open",
                "Closed",
                "Upcoming",
                "All",
                "Nominate Trainee",
            ]:
                scenario(term, lambda term=term: click("^" + term + "$"))
        if tab == "Student ERP":

            def register():
                click("Register Student")
                fill("568250", "99002")
                fill("Prakash", "Sample Student")
                fill("240030", "99002")
                click("Proceed to Web")
                submit()
                see("Sample Student")

            scenario("registration", lambda: (register(), click("^Done$")))
            scenario(
                "skills",
                lambda: (click("Edit Tech Stack"), click("Save Tech Stack")),
            )
            scenario("graphs", lambda: (click("Graphs"), dismiss()))

            def remove_sample():
                fill("Search by name", "99002")
                see("Sample Student")
                click("Delete Record")
                click("Confirm Delete")
                main.get_by_text("Sample Student", exact=True).first.wait_for(
                    state="hidden"
                )

            scenario("remove temporary student", remove_sample)
        if tab == "Student Directory":
            scenario("graphs", lambda: click("Graphs"))
        if tab.endswith("Courses"):
            main.locator('img[src="/course-placeholder.svg"]').first.wait_for()
            if role == "Admin":
                scenario("create course", course)
            else:
                scenario("enroll", lambda: (click("^Enroll$"), see("Study")))

                def study():
                    with ctx.expect_page() as link:
                        click("Study")
                    link.value.close()

                scenario("study link", study)
            scenario("filter/search/syllabus", filters)
        if tab == "Certificates":
            scenario("issue", lambda: click("Issue"))
        if tab == "My Certificates":
            scenario("certificate PDF", lambda: download("Download PDF"))
            scenario(
                "verify",
                lambda: (
                    click("Verify"),
                    see("Public Credential Authenticated"),
                    click("Close Verification"),
                ),
            )
        if tab == "Job Portal":
            scenario("post job", job)
            scenario(
                "remove listing",
                lambda: (click("Remove Listing"), see("Job listing removed.")),
            )
        if tab == "Job Board":
            scenario("apply", lambda: (click("Apply with ERP"), see("Withdraw")))
            scenario(
                "withdraw",
                lambda: (click("Withdraw"), see("Application withdrawn.")),
            )
        if tab == "AI Advisor":
            for term in ["How many", "Recommend jobs", "What is machine"]:
                scenario(term, lambda term=term: click(term))
            if role == "Admin":
                scenario("settings", lambda: click("AI Settings"))
        if errors:
            failures.append((tab, list(errors)))

    p.reload()
    p.locator("nav").wait_for()
    p.get_by_text("Exit Portal", exact=True).click()
    button("Login as " + role).wait_for()
    ctx.close()


def run(test=check, prepare=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        work = root / "app" / "backend"
        work.mkdir(parents=True)
        for name in ("app", "auth"):
            shutil.copytree(
                HERE / "backend" / name,
                work / name,
                ignore=shutil.ignore_patterns("__pycache__", ".env"),
            )
        for f in (HERE / "backend").glob("*.py"):
            shutil.copyfile(f, work / f.name)
        (work / "test_server.py").write_text(SEED)
        if prepare is not None:
            prepare(root, work)
        web = work.parent / "web"
        subprocess.run(
            [
                "npm.cmd" if os.name == "nt" else "npm",
                "run",
                "build",
                "--",
                "--outDir",
                str(web),
                "--emptyOutDir",
            ],
            cwd=HERE / "frontend",
            env={**os.environ, "VITE_API_URL": "/api"},
            check=True,
            stdout=subprocess.DEVNULL,
        )
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/"
        password = secrets.token_urlsafe(20)
        env = {
            **os.environ,
            "APP_ENV": "development",
            "DATABASE_URL": "sqlite:///" + (root / "qa.db").as_posix(),
            "STORAGE_ROOT": tmp,
            "DATA_DIR": str(root / "data"),
            "TEST_PASSWORD": password,
            "PYTHONUTF8": "1",
        }
        with open(root / "server.log", "w") as log:
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "test_server:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=work,
                env=env,
                stdout=log,
                stderr=log,
            )
            try:
                for _ in range(90):
                    if server.poll() is not None:
                        raise RuntimeError(
                            (root / "server.log").read_text(errors="replace")[-700:]
                        )
                    try:
                        with urlopen(url + "api/health", timeout=1) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        time.sleep(0.5)
                else:
                    raise RuntimeError("API startup timeout")
                test(url, password)
            finally:
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    run()
