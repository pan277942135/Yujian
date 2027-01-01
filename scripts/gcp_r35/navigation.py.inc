    p.set_default_timeout(25000)
    def check_focus():
        p.wait_for_selector('.thumb:focus')
        assert p.locator('.thumb:focus').get_attribute('title')==title
    cell=p.locator('.thumb').nth(1)
    title=cell.get_attribute('title')
    cell.click()
    p.locator('.stage img').click()
    for key,n,expected in [('＋',7,'400%'),('－',8,'50%')]:
        for _ in range(n):
            p.get_by_text(key,exact=True).click()
        p.get_by_text(expected,exact=True).wait_for()
    p.keyboard.press('Escape')
    p.get_by_label('操作原因',exact=True).fill('未保存')
    prompts=[]
    def decline(d):
        prompts.append(d.message)
        d.dismiss()
    p.once('dialog',decline)
    p.keyboard.press('Escape')
    assert prompts and p.locator('dialog.guideEditor[open]').is_visible()
    p.get_by_label('操作原因',exact=True).fill('')
    names=[]
    for i in range(6):
        p.locator('.guideEditor[open] a').first.wait_for()
        names.append(p.locator('.guideEditor[open] h2').inner_text())
        p.locator('.guideEditor[open]').get_by_text('下一张',exact=True).click()
    assert len(set(names))==6 and p.locator('.guideEditor[open] h2').inner_text()==names[0]
    p.locator('.guideEditor[open]').get_by_text('上一张',exact=True).click()
    assert p.locator('.guideEditor[open] h2').inner_text()==names[-1]
    p.keyboard.press('Escape')
    check_focus()
    cell.click()
    p.locator('.guideEditor[open]').get_by_text('关联资产 ›').click()
    p.locator('.tile').first.wait_for()
    assert p.locator('.tile').count()==6
    p.go_back()
    check_focus()
    p.go_forward()
    p.locator('.tile').first.wait_for()
    print('Zoom limits, unsaved prompt, six slots, asset link, focus and history passed',flush=True)
    def query(path):
        return p.evaluate("""async path=>{
          const r=await fetch('/admin/api/v1/'+path)
          if(!r.ok) throw Error(String(r.status))
          return r.json()
        }""",path)
    users=query('users?status=enabled')['items']+query('users?status=enabled&cursor=20')['items']
    assert len(set(x['id'] for x in users))==24 and not query('users?status=disabled')['items']
    assert [x['id'] for x in query('users?sort=asc&limit=100')['items']]==[x['id'] for x in reversed(users)]
    assert sum(x['catches'] for x in users)==29 and users[-1]['catches']==0
    assert all(x['nickname'].endswith('••') for x in users)
    print('Two user pages, status, order, masking, zero and deleted catch counts passed',flush=True)
    from datetime import datetime
    from zoneinfo import ZoneInfo
    catches=query('catches?limit=100')['items']
    assert len(catches)==29
    for row in [catches[0],catches[-1]]:
        day=datetime.fromisoformat(row['captured_at']).astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat()
        assert query('catches?from='+day+'&to='+day)['items']==[row]
    p.goto(origin+'/admin/#catches')
    p.locator('table td').first.wait_for()
    assert '缺图' in p.locator('tr').nth(1).inner_text()
    assert 'cm' in p.locator('tr').nth(1).inner_text() and 'kg' in p.locator('tr').nth(1).inner_text()
    p.locator('table a').first.click()
    p.get_by_text('无获准地点数据',exact=True).wait_for()
    assert 'B 面 PENDING' in p.locator('dialog.profile').inner_text()
    print('Shanghai date range, missing photo, units and hidden location passed',flush=True)
    q=p.context.new_page()
    q.goto(origin+'/admin/#species')
    q.locator('.thumb').first.wait_for()
    q.locator('#logout').click()
    for tab in (p,q):
        tab.wait_for_url(origin+'/')
        assert tab.locator('.thumb,dialog.profile').count()==0
        assert tab.evaluate("async()=> (await fetch('/admin/api/v1/users')).status")==401
    print('Two-tab logout, private views removed, both sessions refused',flush=True)
    browser.close()
