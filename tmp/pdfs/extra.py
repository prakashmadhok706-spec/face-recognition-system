import sys
from pathlib import Path
sys.path.insert(0,'CoopSyncAI')
import browser_check as bc
bc.SEED=bc.SEED.replace(' db.commit()',""" db.query(Course).update({Course.trainer_name:'Course faculty'})
 db.commit()""")
def check(url,password):
 with bc.sync_playwright() as pw:
  b=pw.chromium.launch(channel='chrome',headless=True,chromium_sandbox=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
  ctx=b.new_context(viewport={'width':1440,'height':1080})
  ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
  p=ctx.new_page()
  p.goto(url)
  def click(t):p.get_by_role('button',name=t,exact=True).first.click(timeout=10000)
  click('Login as Admin')
  p.locator('input:visible').first.fill('admin@example.test')
  p.get_by_placeholder('Enter your password',exact=True).fill(password)
  click('Sign In to Admin Portal')
  def snap(t):
   p.wait_for_timeout(1000)
   f=Path('tmp/pdfs/screens')/t
   f.with_suffix('.txt').write_text(p.locator('body').inner_text(),encoding='utf8')
   p.screenshot(path=str(f.with_suffix('.png')),animations='disabled')
  for tab in ['Courses','Face AI']:
   p.locator('nav').get_by_text(tab,exact=True).click()
   snap('Anon'+tab)
  click('Start continuous attendance')
  snap('Loop')
  click('Stop continuous attendance')
  b.close()
bc.run(check)
