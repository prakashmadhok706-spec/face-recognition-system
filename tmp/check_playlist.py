import sys,json,sqlite3
sys.path.insert(0,'CoopSyncAI')
import browser_check
from playwright.sync_api import sync_playwright
db=sqlite3.connect("file:CoopSyncAI/backend/coopsync.db?mode=ro",uri=True)
url0,payload=db.execute("select youtube_url,payload from courses join course_syllabi on course_id=courses.id where title='DSA'").fetchone()
videos=json.loads(payload)
def prepare(root,work):
 with (work/'test_server.py').open('a') as f:
  f.write("""
from app.routers.lms_router import create_course,enroll_course
from app.schemas import CreateCourseRequest
with SessionLocal() as db:
 admin=db.query(User).filter_by(email='admin@example.test').one()
 student=db.query(User).filter_by(email='student@example.test').one()
 course=create_course(CreateCourseRequest(title='DSA',youtube_url=%r,trainer_name='QA',duration='1 year',category='Computer Engineering',description='DSA'),admin,db)
 assert course.modules_count==163
 enroll_course(course.id,student,db)
""" % url0)
def check(url,password):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='chrome',headless=True,chromium_sandbox=True)
  with browser_check.sync_student(browser,url,password) as p:
   p.set_default_timeout(15000)
   def show():
    p.locator('nav').get_by_text('My Courses',exact=True).click()
    p.get_by_text('Syllabus (163)',exact=True).click()
   try:
    show()
    p.get_by_text('0 of 163 completed').wait_for()
    assert p.locator('article a').all_text_contents() and [x.strip() for x in p.locator('article a').all_text_contents()]==[i['title'] for i in videos]
    assert p.locator('article a').evaluate_all('els=>els.map(e=>e.href)')==[i['url'] for i in videos]
    assert p.locator('article img').evaluate_all('els=>els.map(e=>e.src)')==[i['thumbnail'] for i in videos]
    assert '1:15:27' in p.locator('article').first.inner_text()
    p.get_by_text('Mark complete',exact=True).first.click()
    p.get_by_text('1 of 163 completed').wait_for()
    p.reload()
    show()
    p.get_by_text('1 of 163 completed').wait_for()
    p.get_by_text('Undo',exact=True).first.click()
    p.get_by_text('0 of 163 completed').wait_for()
    print('PASS 163 titles, links, thumbnails, first duration, completion, reload, undo')
   except Exception:
    print(p.locator('body').inner_text()[:600])
    raise
browser_check.run(check,prepare)
