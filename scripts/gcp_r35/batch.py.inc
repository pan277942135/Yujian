    import base64
    p.set_default_timeout(14000)
    p.locator('.thumb').first.wait_for()
    upload=base64.b64decode(p.evaluate("document.createElement('canvas').toDataURL().split(',')[1]"))
    def inventory():
        return p.evaluate("""async()=>{
          const pending=new Set((await (await fetch('api/v1/r35/journal')).json()).items.filter(e=>e.pending).map(e=>e.key))
          return Object.fromEntries((await (await fetch('api/v1/slots')).json()).items.map(r=>[r.id+'/'+r.role,[r.ref,r.reference,r.generation,pending.has(r.id+'/'+r.role)]]))}""")
    before=inventory()
    p.get_by_text('批量选图').click()
    def choose():
        p.locator('input[title=平铺文件]').set_input_files([dict(name=n+'__HERO.png',mimeType='image/png',buffer=upload) for n in ['crucian_carp','bighead_carp']])
    choose()
    for i in range(2):
        p.locator('dialog input[type=checkbox]').nth(i).check()
    p.get_by_placeholder('批量操作原因').fill('隔离失败重试')
    def interrupt(request):
        p.get_by_text('取消余项',exact=True).click()
        request.fulfill(status=422,body='{}')
    p.route('**/admin/write/v1/upload',interrupt,times=1)
    p.get_by_text('保存选中草稿').click()
    p.get_by_text('失败 · HTTP 422').wait_for()
    p.get_by_text('取消 · 未上传').wait_for()
    assert inventory()==before
    p.get_by_text('仅重试失败项').click()
    p.get_by_text('成功 · 草稿已保存').wait_for()
    before['crucian_carp/HERO'][3]=True
    assert inventory()==before
    p.keyboard.press('Escape')
    p.locator('.thumb').first.wait_for()
    p.get_by_text('批量选图').click()
    choose()
    p.locator('dialog article').filter(has_text='已有草稿').wait_for()
    print('422, cancel remaining, retry failed only, one draft, no pointer change, duplicate prevention passed')
    browser.close()
