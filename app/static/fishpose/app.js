import {$,h,div,small,link,button,error,notice,title,root,request,session,refresh,states,enc} from './common.js'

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

async function start() {
  if (page==='training') return title('本阶段未开放训练','当前仅支持姿态审核、规则比对与独立数据集管理。')
  await refresh()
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
