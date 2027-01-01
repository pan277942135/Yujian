    p.set_default_timeout(25000)
    p.add_init_script("""
    const nativeFetch=window.fetch
    window.metrics={urls:[],active:0,max:0,cancel:0}
    window.fetch=async (url,opts)=>{
      const m=window.metrics
      m.urls.push(String(url))
      if(!String(url).includes('media/asset/'))return nativeFetch(url,opts)
      m.max=Math.max(m.max,++m.active)
      try{
        await new Promise((ok,no)=>{
          const t=setTimeout(ok,350)
          opts.signal.addEventListener('abort',()=>{clearTimeout(t);m.cancel++;no(new DOMException('aborted','AbortError'))})
        })
        if(window.fault)return new Response('invalid',{status:window.fault})
        return await nativeFetch(url,opts)
      }finally{m.active--}
    }
    """)
    p.reload()
    p.locator('.thumb').first.wait_for()
    p.evaluate("""()=>{const box=document.querySelector('.matrix').parentNode; box.scrollTop=box.scrollHeight}""")
    p.wait_for_timeout(120)
    p.evaluate("document.querySelector('.matrix').parentNode.scrollTop=0")
    p.wait_for_timeout(650)
    m=p.evaluate("metrics")
    urls=[s for s in m['urls'] if 'media/asset/' in s]
    assert 0<len(urls)<81 and all('size=192' in s for s in urls)
    assert m['cancel']>0 and 0<m['max']<=4 and not any('asset-history' in s for s in m['urls']),m
    print('Scroll requested',len(urls),'small thumbnails, max',m['max'],'cancelled',m['cancel'],'no history',flush=True)
    p.locator('nav a[href="#assets"]').click()
    p.locator('.tile').first.wait_for()
    search=p.get_by_placeholder('名称 / ID')
    for category,key in [('标准鱼体','still/bighead_carp'),('动态鱼体','swim/bighead_carp'),('鱼鉴素材','bighead_carp/HERO'),('成就徽章','yj_badge_a01')]:
        p.get_by_text(category,exact=True).click()
        search.fill(key)
        assert p.locator('.tile').count()==1,key
        search.fill('')
    p.locator('select[title=关联鱼种]').select_option('bighead_carp')
    assert p.locator('.tile[title=yj_badge_a01]').count()==0
    assert p.locator('.tile[title=yj_badge_a02_bighead_carp]').count()==1
    print('Four asset searches, generic vs specific badge passed',flush=True)
    for code,expected in [(403,'无权限'),(404,'图片不可读'),(200,'decode')]:
        p.evaluate('code=>window.fault=code',code)
        p.locator('nav a[href="#species"]').click()
        p.locator('.thumb').filter(has_text=expected).first.wait_for()
        p.locator('nav a[href="#overview"]').click()
        p.locator('.todos').wait_for()
    print('Denied, missing and invalid image placeholders passed')
    browser.close()
