"""Reference-only interaction check. Never opens a remote site."""
from prepare import prepare
from playwright.sync_api import sync_playwright
import os
path=prepare()
print(path)
with sync_playwright() as w:
    b=w.chromium.launch(executable_path=os.getenv('R35_CHROME') or None)
    for width,height in [(1440,930),(1024,768),(390,844)]:
        p=b.new_page(viewport=dict(width=width,height=height),offline=True)
        p.set_default_timeout(8000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(path.as_uri())
        def snap(n):
            p.wait_for_timeout(220)
            p.screenshot(path=path.parent/f'{width}-{n}.png')
        assert p.locator('.thumb').count()==120
        snap('matrix')
        p.locator('.thumb').first.click()
        snap('editor')
        p.locator('#stagepic img').click()
        p.click('#overlay button:has-text("＋")')
        snap('zoom')
        p.evaluate('overlay.close();dlg.close();go(1,4)')
        assert p.locator('tbody tr').count()==17
        p.evaluate('go(1);batch()')
        snap('batch')
        p.evaluate("dlg.close();edit('p0_1')")
        p.locator('#filepick').set_input_files(str(path.parent/f'{width}-matrix.png'))
        p.wait_for_function('temp!=null')
        p.fill('#reason','离线模拟')
        p.click('text=保存草稿')
        p.click('text=核对并发布')
        snap('compare')
        p.click('text=确认模拟发布')
        assert p.evaluate('cur.live.src!==cur.original')
        p.fill('#reason','恢复原图')
        p.click('text=回退至此版')
        p.click('text=确认模拟回退')
        assert p.evaluate('cur.live.src===cur.original')
        for action,name in [('dlg.close();go(0)','overview'),('go(2)','still'),('go(2,0,1);swim(6)','swim'),('dlg.close();go(2,0,2)','guide'),('go(2,0,3)','badges'),('go(3)','events'),('go(4)','users'),('user(1)','profile'),('dlg.close();go(5)','catches'),('caught(2)','catch')]:
            p.evaluate(action)
            if name=='badges':assert p.locator('.tile').count()==90
            if name=='swim':p.click('.pause');p.click('.set')
            snap(name)
        assert not errors,errors
        p.close()
        print(width,'reference PASS')
    b.close()
