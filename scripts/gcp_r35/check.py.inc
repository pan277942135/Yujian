    import sys
    out, media = sys.argv[1:3]
    p.set_default_timeout(9000)
    p.on('response',lambda r:print('status',r.status,r.url.split('/admin/')[-1]) if r.status>=400 else None)
    assert p.locator('.thumb').count()==120
    def snap(name):
        p.wait_for_timeout(600)
        p.screenshot(path=out+'/'+str(p.viewport_size['width'])+'-'+name+'.png')
    for width,height in [(1440,930),(1024,768),(390,844)]:
        p.set_viewport_size(dict(width=width,height=height))
        snap('matrix')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    p.set_viewport_size(dict(width=1440,height=930))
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
    p.get_by_text('成就徽章',exact=True).click()
    assert p.locator('.tile').count()==90
    snap('badges')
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
    if '--hold' in sys.argv:
        p.pause()
    browser.close()
