from pathlib import Path
f=Path('CoopSyncAI/browser_check.py').resolve()
folder=Path('tmp/pdfs/screens').resolve()
folder.mkdir(exist_ok=True)
s=f.read_text(encoding='utf8').replace('    button("Login as " + role).click()', '''    def shot(label):
        p.wait_for_timeout(400)
        p.screenshot(path=str(folder/(label+'.png')),animations="disabled")
        (folder/(label+'.txt')).write_text(p.locator("body").inner_text(),encoding="utf8")
    shot("Home")
    button("Login as " + role).click()
    shot(role+"Login")''').replace('        visit(tab)\n        settle()', '        visit(tab)\n        settle()\n        shot(role+tab)')
exec(compile(s,str(f),'exec'),dict(__file__=str(f),__name__='__main__',folder=folder))
