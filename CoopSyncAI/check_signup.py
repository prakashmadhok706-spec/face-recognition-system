"""Exercise staff signup in Chrome against a disposable, empty installation."""
import re

from playwright.sync_api import sync_playwright

import browser_check


def prepare(root, work):
    (work / "test_server.py").write_text(
        "from main import app\n"
        "from fastapi.staticfiles import StaticFiles\n"
        "from database import SessionLocal, Course, Job\n"
        "with SessionLocal() as db:\n"
        "    db.query(Job).delete()\n"
        "    db.query(Course).delete()\n"
        "    db.commit()\n"
        "app.mount('/', StaticFiles(directory='../web', html=True), name='web')\n"
    )


def check(url, password):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", chromium_sandbox=True)
        for role in ("admin", "trainer", "retry"):
            page = browser.new_page()
            page.set_default_timeout(12000)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
            page.goto(url)
            page.get_by_role("button", name="Login as Admin").click()
            page.get_by_text(re.compile("Sign Up$")).first.click()
            page.get_by_placeholder(re.compile("^e.g. Dr")).fill("Test Staff")
            page.get_by_placeholder("e.g. admin@coopsync.edu", exact=True).fill(role + "@example.test")
            page.locator("form select").select_option("trainer" if role == "trainer" else "admin")
            page.get_by_placeholder("Create admin password").fill(password)
            page.get_by_placeholder("Re-enter password").fill(password)
            if role == "retry":
                page.route("**/auth/login", lambda route: route.abort(), times=1)
            page.get_by_role("button", name="Register Admin Account").click()
            if role == "retry":
                page.get_by_text("Account created. Please sign in to open your dashboard.").wait_for()
                page.get_by_placeholder("Enter your password", exact=True).fill(password)
                page.get_by_role("button", name="Sign In to Admin Portal").click()
            for refresh in (False, True):
                if refresh:
                    page.reload()
                page.get_by_text("Cooperative ERP Intelligence & Analytics").first.wait_for()
            print("PASS signup, analytics and refresh:", role, flush=True)
            if role == "admin":
                # Simulate an expired access token while preserving the refresh token.
                page.evaluate("sessionStorage.removeItem('coopsync_access_token')")
                page.locator("nav").get_by_text("QR Attendance", exact=True).click()
                qr = page.get_by_alt_text("Attendance QR", exact=True)
                qr.wait_for()
                page.wait_for_function("document.querySelector('img[alt=\"Attendance QR\"]')?.naturalWidth > 0")
                print("PASS QR image with automatic session recovery", flush=True)
                page.evaluate("sessionStorage.clear()")
                page.get_by_role("button", name="Refresh Token Now").click()
                page.get_by_text("Your session ended. Sign in again to continue.").wait_for()
                page.get_by_role("button", name="Login as Admin").click()
                page.locator("input:visible").first.fill("admin@example.test")
                page.get_by_placeholder("Enter your password", exact=True).fill(password)
                page.get_by_role("button", name="Sign In to Admin Portal").click()
                page.locator("nav").get_by_text("QR Attendance", exact=True).click()
                qr.wait_for()
                print("PASS session expiry, sign-in and QR regeneration", flush=True)
                courses = page.locator("nav").get_by_text("Courses", exact=True)
                courses.click()
                page.get_by_role("button", name="Create New Course").click()
                title = page.get_by_placeholder(re.compile("Distributed Operating"))
                await_title = "Course persistence check"
                title.fill(await_title)
                page.get_by_placeholder(re.compile("syllabus and engineering")).fill("Test syllabus")
                publish = page.get_by_role("button", name="Publish Course")
                page.route("**/api/courses", lambda r: r.fulfill(status=500, json={"detail": "Test save failed"}), times=1)
                publish.click()
                page.get_by_text("Test save failed").wait_for()
                assert title.input_value() == await_title
                page.evaluate("sessionStorage.clear()")
                publish.click()
                page.get_by_role("button", name="Login as Admin").click()
                page.locator("input:visible").first.fill("admin@example.test")
                page.get_by_placeholder("Enter your password", exact=True).fill(password)
                page.get_by_role("button", name="Sign In to Admin Portal").click()
                courses.click()
                page.get_by_role("button", name="Create New Course").click()
                assert title.input_value() == await_title
                publish.click()
                page.get_by_text(await_title, exact=True).first.wait_for()
                page.reload()
                courses.click()
                page.get_by_text(await_title, exact=True).first.wait_for()
                print("PASS course failure, draft recovery, publish and reload", flush=True)
            page.context.close()
        browser.close()


if __name__ == "__main__":
    browser_check.run(check, prepare)
