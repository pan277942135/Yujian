    import sys
    sys.path.insert(0,"scripts/gcp_r35")
    from geometry import capture
    out, media = sys.argv[1:3]
    p.set_default_timeout(30000)
    p.on('response',lambda r:print('status',r.status,r.url.split('/admin/')[-1]) if r.status>=400 else None)
    assert p.locator('.thumb').count()==120
    def snap(name):
        start = p.viewport_size
        for w,h in ([(start['width'],start['height'])] if name=='matrix' else [(1440,930),(1024,768),(390,844)]):
            p.set_viewport_size(dict(width=w,height=h))
            p.wait_for_timeout(300)
            capture(p,f"{out}/{w}-{name}.png")
            p.screenshot(path=f'{out}/{w}-{name}.png')
        p.set_viewport_size(start)
    for width,height in [(1440,930),(1024,768),(390,844)]:
        p.set_viewport_size(dict(width=width,height=height))
        snap('matrix')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    p.set_viewport_size(dict(width=1440,height=930))
    search=p.get_by_placeholder('鱼种 / 拼音')
    for token in ['鳙鱼','胖头鱼','pang tou yu','bighead_carp']:
        search.fill(token)
        assert p.locator('.thumb:not(.dim)').count()==6
    p.locator('[title=位置]').select_option('ECO')
    assert p.locator('.thumb:not(.dim)').count()==1
    p.locator('[title=位置]').select_option('')
    search.fill('no-such-fish')
    assert p.locator('.thumb').count()==0
    search.fill('')
    assert p.locator('.thumb').count()==120
    p.get_by_text('缺原图',exact=True).click()
    assert p.locator('.matrix tr').count()==18
    p.get_by_text('全部',exact=True).click()
    p.locator('.thumb').nth(1).click()
    p.locator('.stage img').wait_for()
    snap('editor')
    assert p.locator('.stage img').evaluate('i=>i.naturalWidth>0')
    p.locator('.stage img').click()
    p.get_by_text('＋',exact=True).click()
    snap('zoom')
    p.keyboard.press('Escape')
    p.keyboard.press('Escape')
    p.locator('nav a[href="#assets"]').click()
    p.locator('.tile').first.wait_for()
    snap('still')
    assert p.locator('.tile').count()==20
    p.get_by_text('鱼鉴素材',exact=True).click()
    assert p.locator('.tile').count()==120
    snap('guide')
    p.get_by_text('成就徽章',exact=True).click()
    assert p.locator('.tile').count()==90
    snap('badges')
    counts=[]
    for group in 'ABTCDE':
        p.locator('select[title=系列]').select_option(group)
        counts.append(p.locator('.tile').count())
    assert min(counts)>0 and sum(counts)==90, counts
    p.locator('select[title=系列]').select_option('')
    p.get_by_text('动态鱼体',exact=True).click()
    p.locator('.tile').first.click()
    p.get_by_text('暂停',exact=True).click()
    p.locator('input[type=range]').first.fill('1.7')
    p.get_by_placeholder('操作原因').fill('隔离调整')
    snap('swim')
    p.get_by_text('保存参数').click()
    p.locator('dialog.editor').wait_for(state='detached')
    p.reload()
    p.get_by_text('动态鱼体',exact=True).click()
    p.locator('.tile').first.click()
    assert p.locator('input[type=range]').first.input_value()=='1.7'
    p.keyboard.press('Escape')
    print('Matrix, media, zoom, inventory and config passed',flush=True)
    import base64
    upload=base64.b64decode(p.evaluate("document.createElement('canvas').toDataURL().split(',')[1]"))
    def asset_change(category,action):
        p.get_by_text(category,exact=True).click()
        p.locator('.tile').first.click()
        p.get_by_placeholder('操作原因').fill('透明图隔离复核')
        if action=='保存草稿':
            p.locator('dialog input[type=file]').set_input_files(dict(name='test.png',mimeType='image/png',buffer=upload))
            p.locator('dialog.editor canvas').wait_for()
        p.get_by_text(action,exact=True).first.click()
        p.locator('dialog.editor').wait_for(state='detached')
        p.reload()
    for category in ['标准鱼体','成就徽章']:
        for action in ['保存草稿','核对并发布']*2+['回退至此版本']:
            asset_change(category,action)
    print('Both asset kinds upload, reload, publish, restore passed',flush=True)
    def nav(route):
        p.locator('nav a[href="#'+route+'"]').click()
        p.locator('#content').get_by_text('加载中…',exact=True).wait_for(state='hidden')
    nav('users')
    p.locator('table tr').nth(1).wait_for()
    snap('users')
    assert p.locator('table tr').count()==21
    with p.expect_download() as download:
        p.get_by_text('导出当前页 CSV',exact=False).click()
    import csv
    exported=list(csv.reader(open(download.value.path(),encoding='utf-8-sig')))
    assert len(exported)==21 and exported[2][0]=="'=••"
    p.get_by_text('下一页',exact=True).click()
    p.get_by_text('上一页',exact=True).wait_for()
    assert p.locator('table tr').count()==5
    p.get_by_text('上一页',exact=True).click()
    p.get_by_text('下一页',exact=True).wait_for()
    p.locator('table a').first.click()
    p.get_by_placeholder('内部备注').fill('合成用户备注')
    p.get_by_placeholder('操作原因').fill('测试')
    p.get_by_text('保存备注').click()
    p.locator("article[inert]").wait_for(state="detached")
    p.get_by_placeholder("操作原因").wait_for()
    p.reload()
    assert p.get_by_placeholder('内部备注').input_value()=='合成用户备注'
    snap('profile')
    for label,expected in [('停用账号','恢复账号'),('恢复账号','停用账号')]:
        p.get_by_placeholder('操作原因').fill('测试')
        p.get_by_text(label,exact=True).click()
        p.get_by_text(expected,exact=True).wait_for()
    p.get_by_role('link',name='关联鱼获',exact=True).click()
    p.locator('table tr').nth(1).wait_for()
    snap('catches')
    with p.expect_download() as download:
        p.get_by_text('导出当前页 CSV',exact=False).click()
    exported=list(csv.reader(open(download.value.path(),encoding='utf-8-sig')))
    assert len(exported)==5 and exported[1][0]=="'=合成,\"甲\"\n第二行" and all(len(x)==7 for x in exported)
    p.locator('table a').first.click()
    p.locator('input[type=checkbox]').check()
    p.get_by_placeholder('操作原因').fill('合成复核')
    p.get_by_text('保存备注').click()
    p.locator("article[inert]").wait_for(state="detached")
    p.get_by_placeholder("操作原因").wait_for()
    p.reload()
    p.locator('input[type=checkbox]').wait_for()
    assert p.locator('input[type=checkbox]').is_checked()
    snap('catch')
    p.locator('input[type=checkbox]').uncheck()
    p.get_by_placeholder('操作原因').fill('合成解除')
    p.get_by_text('保存备注').click()
    p.locator("article[inert]").wait_for(state="detached")
    p.get_by_placeholder("操作原因").wait_for()
    p.reload()
    p.locator('input[type=checkbox]').wait_for()
    assert not p.locator('input[type=checkbox]').is_checked()
    p.keyboard.press('Escape')
    p.locator('dialog.profile').wait_for(state='detached')
    nav('overview')
    p.get_by_text('待办事项').wait_for()
    snap('overview')
    nav('species')
    def pointers():
        return p.evaluate("""async()=>Object.fromEntries((await (await fetch('api/v1/slots')).json()).items.map(r=>[r.id+'/'+r.role,[r.ref,r.reference,r.generation]]))""")
    before=pointers()
    # A visible synthetic target distinguishes missing previews from transparency.
    upload=base64.b64decode(p.evaluate("""() => {
        const canvas=document.createElement('canvas')
        canvas.width=canvas.height=500
        const ctx=canvas.getContext('2d')
        ctx.fillStyle='#126f72'
        ctx.fillRect(0,0,500,500)
        ctx.fillStyle='white'
        ctx.font='32px sans-serif'
        ctx.fillText('隔离测试 · HERO',100,250)
        return canvas.toDataURL().split(',')[1]
    }"""))
    p.get_by_text('批量选图').click()
    snap('batch')
    from pathlib import Path
    folder=Path(out)/'testdir'/'bighead_carp'
    folder.mkdir(parents=True)
    (folder/'03_ecology.png').write_bytes(upload)
    p.locator('input[title=素材根目录]').set_input_files(folder.parent)
    p.locator('dialog input[type=checkbox]:enabled').wait_for()
    assert pointers()==before
    picker=p.locator('input[title=平铺文件]')
    def batch_files(names):
        picker.set_input_files([dict(name=n,mimeType='image/png',buffer=upload) for n in names])
    batch_files(['bighead_carp__ECO.png','bighead_carp__03_ecology.png'])
    assert p.locator('dialog article').filter(has_text='重复目标').count()==2
    batch_files(['bad.png']*121)
    assert p.locator('dialog article').filter(has_text='超过 120').count()==121

    p.locator('input[title=平铺文件]').set_input_files([dict(name=n,mimeType='image/png',buffer=upload) for n in ('crucian_carp__HERO.png','bad.png')])
    p.get_by_text('跳过',exact=False).first.wait_for()
    p.locator('dialog input[type=checkbox]').first.check()
    p.get_by_placeholder('批量操作原因').fill('合成批量')
    p.get_by_text('保存选中草稿').click()
    p.get_by_text('成功 · 草稿已保存').wait_for()
    p.keyboard.press('Escape')
    p.reload()
    assert pointers()==before
    p.get_by_text('有草稿',exact=True).click()
    p.locator('.thumb:not(.dim)').first.click()
    p.get_by_text('核对图片',exact=True).first.click()
    p.locator('.editor article canvas').first.wait_for()
    snap('compare')
    p.get_by_label('操作原因',exact=True).fill('隔离发布')
    p.get_by_text('确认发布',exact=True).first.click()
    p.get_by_text('已生效',exact=False).wait_for()
    p.keyboard.press('Escape')
    p.locator('dialog.guideEditor').wait_for(state='detached')
    p.locator('.matrix').first.wait_for()
    assert p.locator('.thumb').count()==0
    p.goto(origin+'/admin/#assets?kind=guide&species=crucian_carp')
    p.locator('.tile').filter(has_text='鱼种名片').first.click()
    p.get_by_label('操作原因',exact=True).fill('隔离回退')
    p.get_by_text('核对图片',exact=True).first.click()
    p.get_by_text('回退至此版本',exact=True).first.click()
    p.get_by_text('已生效',exact=False).wait_for()
    p.keyboard.press('Escape')
    p.goto(origin+'/admin/#species')
    p.locator('.thumb').first.wait_for()
    assert pointers()==before
    print('Same slot matrix -> batch -> publish -> library -> restore, all six roles and other species unchanged',flush=True)

    nav('events')
    p.locator('table tr').nth(1).wait_for()
    snap('events')
    p.get_by_placeholder('搜索对象 / 原因').fill('隔离回退')
    assert p.locator('table tr').count()==2
    p.locator('input[type=checkbox]').check()
    assert p.locator('table tr').count()==1
    print('Reviews, account, CSV, batch and journal passed',flush=True)
    if '--hold' in sys.argv:
        p.pause()
    browser.close()
