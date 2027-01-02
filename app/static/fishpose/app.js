import {$,h,div,small,link,button,error,notice,title,root,request,session,refresh,states,enc,practice} from './common.js'

const pages={
  '':'总览',samples:'样本选择',prelabel:'预标任务',review:'姿态快审',
  compare:'规则对比',cases:'问题与裁决',datasets:'姿态集合',training:'训练'
}
const [page,detail]=location.pathname.slice(root.length+1).split('/')
document.title=pages[page]+' · 鱼体姿态实验室'
for (const [key,label] of Object.entries(pages)) {
  const a=link(key?'/'+key:'',label)
  if (page===key) a.setAttribute('aria-current','page')
  $('tabs').append(a)
}
function revealActive() {
  for (const a of document.querySelectorAll('[aria-current="page"]')) {
    const bar=a.parentElement
    const left=a.getBoundingClientRect().left-bar.getBoundingClientRect().left
    bar.scrollLeft+=left-(bar.clientWidth-a.clientWidth)/2
  }
}
revealActive()
window.addEventListener('resize',revealActive)
$('how').onclick=()=>$('help').showModal()
$('hc').onclick=()=>$('help').close()
$('closeSheet').onclick=()=>$('sheet').close()

function home() {
  title('姿态审核进度','来源快照 '+session.snapshot+' · 当前账号可见范围',
    link('/samples','选择样本'),button('进入快审',()=>location.assign(root+'/review'),'main'))
  const metrics=div('metrics')
  for (const [key,name] of Object.entries({
    sources:'可用原图',instances:'鱼体实例',groups:'来源组',predictions:'预标成功',failed:'预标失败',
    pending:'待审',draft:'草稿',direction_reviewed:'方向已审',six_reviewed:'六点已审',complete:'六点完整',
    partial:'部分标注',hold:'待定',disputed:'需裁决',excluded:'已排除',frozen:'已冻结'
  })) {
    const path=({sources:'/samples',groups:'/samples',instances:'/review',predictions:'/compare',disputed:'/cases',frozen:'/datasets'})[key] || '/review?status='+key
    const a=link(path,name,'pane')
    a.append(h('b','',session.counts[key]??0))
    metrics.append(a)
  }
  const pane=div('pane',h('h2','','我的批次'))
  for (const b of session.batches) {
    const info=small((b.mode==='blind'?'独立盲标':'快审')+' · '+b.count+' 项')
    pane.append(div('spread note',div('flex',h('b','',b.name),info),link('/review?batch='+enc(b.id),'继续审核 ›')))
  }
  if (!session.batches.length) pane.append(small('尚无已分配批次'))
  $('main').append(metrics,pane,div('pane',small('成功预标只代表有候选。方向、六点与裁决分别统计。审核仅写入独立姿态库，不改原图或审核框。')))
}

const channel=window.BroadcastChannel?new BroadcastChannel('fishpose-session'):null
if (channel) channel.onmessage=event=>{
  if (event.data==='logout' && (session.real || practice)) {
    window.dispatchEvent(new Event('fp-signout'))
    location.replace(document.body.dataset.gateway?'/fishpose/':'/login')
  }
}
const lock=h('dialog','')
document.querySelector('.fp').append(lock)
lock.oncancel=e=>e.preventDefault()
window.addEventListener('fp-restricted',event=>{
  if (!session.real || lock.open) return
  if (event.detail!==401) window.dispatchEvent(new Event('fp-signout'))
  const login=Object.assign(h('a','','重新登录'),{href:document.body.dataset.gateway?'/fishpose/':'/login',target:'_blank',rel:'noopener'})
  const retry=button('恢复本页',async()=>{
    try {
      await refresh()
      window.dispatchEvent(new Event('fp-restored'))
      lock.close()
    } catch(err) { lock.querySelector('p').textContent=err.message }
  },'main')
  lock.replaceChildren(h('h2','','预览已锁定'),h('p','',event.detail===401?
    '会话已过期，请在新标签页使用原账号登录后恢复。':'权限或任务发生变化，已清空预览，请重新载入。'),
    div('flex',login,event.detail===401?retry:button('重新载入',()=>location.reload())))
  lock.showModal()
})
async function start() {
  await refresh()
  if (session.solo) {
    if (document.body.dataset.gateway) {
      const practiceLink=Object.assign(h('a','soft',practice?'返回正式审核':'合成练习'),{
        href:(practice?'':'/practice')+'/legacy/fishpose/review'})
      $('how').before(practiceLink)
      const badge=document.querySelector('.brand')
      badge.firstChild.after(h('strong','',practice?'练习 · 不计入标注':'正式审核'))
      document.querySelector('body>header')?.remove()
    }
    document.querySelector('.fp').classList.add('solo')
    if ((session.real || practice) && page==='review') {
      document.body.classList.add('quick-review')
      const nav=button('导航',()=>{
        const expanded=document.body.classList.toggle('show-nav')
        nav.setAttribute('aria-expanded',String(expanded))
        if (expanded) revealActive()
      },'bare mobile-nav')
      nav.setAttribute('aria-expanded','false')
      $('how').before(nav)
    }
    for (const a of Array.from($('tabs').children)) {
      if (['samples','prelabel','cases','training'].includes(a.pathname.split('/').pop())) a.remove()
    }
    $('help').querySelector('p:last-of-type').textContent='本人快审只针对获准开发样本，建议正确可直接确认。暂跳过不会计为完成，分离异常可手标。'
    $('issue').querySelector('option:last-child').remove()
    if (session.real || practice) $('how').after(button('注销',async()=>{
      if (document.querySelector('.fp .card.unsaved') && !confirm('注销将清空本页未保存的调整，确定退出？')) return
      if (practice) {
        const result=await fetch('/api/legacy/fishpose/summary',{cache:'no-store'})
        if (result.ok) {
          const {csrf}=await result.json()
          const response=await fetch('/api/legacy/fishpose/logout',{method:'POST',
            headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':crypto.randomUUID()},body:'{}'})
          if (!response.ok) throw new Error('未能注销，请重试。')
        } else if (result.status!==401) throw new Error('未能注销，请重试。')
      } else await request('/logout',{})
      channel?.postMessage('logout')
      window.dispatchEvent(new Event('fp-signout'))
      location.replace(document.body.dataset.gateway?'/fishpose/':'/login')
    },'bare'))
    revealActive()
    if (!page || ['overview','samples','prelabel','cases'].includes(page)) {
      const {metrics}=await import('./solo.js')
      $('main').replaceChildren(metrics())
      return
    }
  }
  if (page==='training') return title('本阶段未开放训练','当前仅支持姿态审核、规则比对与独立数据集管理。')
  if (session.readonly) notice('当前为只读模式，无法修改标注或启动任务。')
  if (!page || page==='overview') return home()
  if (page==='review' || page==='samples') {
    const {review}=await import('./review.js')
    await review(page==='samples',detail?decodeURIComponent(detail):'')
  } else {
    const views=await import('./pages.js')
    await views[page]()
  }
}
start().catch(e=>{
  error(e)
  $('main').replaceChildren(button('重新加载',()=>location.reload(),'soft'))
})
window.addEventListener('pageshow',event=>{if(event.persisted) location.reload()})
