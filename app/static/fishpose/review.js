import {confirmation,eligible,actionLabel,queues} from './solo.js'
import {$,h,div,small,states,session,copy,reason,enc,ask,version,request,writable,error,httpError,notice,toast,button,select,root,refresh,title,admin} from './common.js'
import {confirmed,initial,orientation,flip,paint,preview,loadMedia,visible} from './paint.js'
import {issues,openEditor,discardEditor,edited} from './editor.js'

const filters=[['','全部'],['pending','待审'],['safe','可快审'],['attention','需细看'],['reviewed','已确认'],['hold','待定'],['excluded','排除'],['draft','草稿'],['failed','仅失败']]
const PAGE=24
const drafts=new Map(), selected=new Set(), rendered=new Map(), failures=new Map()
let localOnly=false
let rows=[], query, grid, samples, total, view, loading, undoId, offset, taskName, mode, quantity, taskOwner, openRow
const countEl=(tag,id,cls,...text)=>Object.assign(h(tag,cls,...text),{id})
const idOf=r=>r.assignment_id || r.id
const removed=new Set(), failedWrites=new Map()
function currentDraft(r) {
  const d=drafts.get(idOf(r))
  return d && d.stamp===JSON.stringify(version(r)) && !r.blind ? d : null
}
const getPoints=r=>currentDraft(r)?.points || initial(r)
function nextOffset() {
  return offset+rows.length-removed.size
}
const allowed=r=>['admin','reviewer'].includes(session.role) && r.safe && !r.blind && !r.stale && !drafts.has(idOf(r)) && r.prediction?.route==='TURN' && r.status==='pending'
const locked=r=>session.role==='judge' || r.case_state || (r.blind && !['pending','draft','hold'].includes(r.status))
const safeToSelect=r=>session.solo && (view.value==='clean' || failedWrites.has(idOf(r))) ? false : samples ? admin() && !r.blind && !r.revision : writable() && allowed(r) && rendered.get(idOf(r))?.media?.mask && !failures.has(idOf(r))
function label(r) {
  if (failures.has(idOf(r)) || failedWrites.has(idOf(r))) return '读取或提交失败'
  if (drafts.has(idOf(r))) return '未保存'
  if (r.solo_status==='preparing') return '后台准备中'
  if (r.solo_status==='failed' && r.status==='hold') return '已跳过 · 分离异常'
  if (r.solo_status==='failed') return '分离异常'
  if (r.complete) return '六点完整'
  if (r.status!=='pending') return states[r.status]||r.status
  if (r.blind) return '独立盲标'
  return allowed(r)?'可快审':'需细看'
}
function hints(r) {
  return [r.multi?'多鱼':'',r.edge?'触边':'',r.blind?'盲标':r.prediction?.why||'未计算',...(r.prediction?.risks||[]),r.reason].filter(Boolean).join(' · ')
}
function updateSelection() {
  for (const [id,entry] of rendered) entry.card.hidden=localOnly && !drafts.has(id)
  const eligible=rows.filter(r=>!localOnly && safeToSelect(r))
  const ids=new Set(eligible.map(idOf))
  for (const id of selected) if (!ids.has(id)) selected.delete(id)
  const n=selected.size, all=$('selectAll')
  all.checked=n>0 && n===eligible.length
  all.indeterminate=n>0 && n<eligible.length
  all.disabled=!eligible.length
  $('approveM').disabled=!n
  $('approveM').textContent=(samples?'创建私有批次':'通过选中三点')+(n?' · '+n:'')
  $('undoB').disabled=!undoId || !writable()
  for (const [id,entry] of rendered) {
    entry.card.classList.toggle('chosen',selected.has(id))
    entry.pick.checked=selected.has(id)
    entry.pick.disabled=!ids.has(id)
    entry.pick.title=ids.has(id)?'选择此项':hints(entry.r) || '不符合批量条件'
  }
  if (samples) $('gap').textContent='计划 '+quantity.value+' · 已选 '+n+' · 缺口 '+Math.max(0,Number(quantity.value)-n)
  else if (session.real || document.body.dataset.gateway) {
    const batchVisible=!!eligible.length || !!undoId
    $('selectAll').closest('.batch').hidden=!batchVisible
    $('skip').textContent=drafts.size?'未保存 '+drafts.size:''
    for (const [id,entry] of rendered) entry.pick.hidden=!ids.has(id)
  } else $('skip').textContent='本页可批审 '+eligible.length+' / '+rows.length+' · 未保存 '+drafts.size
}
function image(entry) {
  const r=entry.r,pts=getPoints(r)
  const message=failures.get(idOf(r))
  paint(entry.photo,r,entry.media,pts,{layer:view.value,message})
  preview(entry.preview,r,entry.media,pts)
  entry.caption.textContent=r.blind?'盲标':(orientation(r,pts).angle==null?'原姿':'转正')+(entry.media?.mask?'':' · 原图')
}
function redraw(entry) {
  const r=entry.r,pts=getPoints(r),id=idOf(r),draft=drafts.has(id),done=r.complete || ['six_reviewed','direction_reviewed'].includes(r.status)
  const stale=draft && !currentDraft(r)
  entry.card.classList.toggle('unsaved',draft)
  const canEdit=writable() && !locked(r) && !stale
  const ready=entry.media && !entry.media.warning
  entry.chip.textContent=label(r)
  entry.chip.className='chip '+(draft?'risk':done?'done':allowed(r)?'good':'risk')
  const info=entry.row
  info.replaceChildren()
  const line=div('subtle',hints(r))
  line.title=line.textContent
  const angle=r.blind?'仅看原图':orientation(r,pts).text
  if (r.solo) {
    const detail=h('details','',h('summary','','规则依据'),line,small(r.prediction?.route||'手标'))
    info.append(div('spread',h('b','',angle),detail))
    const risk=[r.edge?'触边':'',r.multi?'多鱼':'',...(r.prediction?.risks||[])].filter(Boolean)
    if (risk.length) info.append(div('inline-error',risk.join(' · ')))
  } else info.append(div('info',h('b','',angle),line,small([r.split,r.prediction?.route,r.blind?'':r.prediction?.retention!=null?'保留 '+(100*r.prediction.retention).toFixed(1)+'%':'','已核 '+pts.filter(confirmed).length+'/9'].filter(Boolean).join(' · '))))
  if (stale) info.append(div('inline-error','版本已变化，旧修正未应用，请先撤销修正'))
  if (entry.media?.warning) info.append(div('inline-error',entry.media.warning))
  if (failedWrites.has(id)) info.append(div('inline-error',failedWrites.get(id)),button('重新核对',()=>{failedWrites.delete(id);redraw(entry)},'soft'))
  if (failures.has(id)) info.append(div('inline-error',failures.get(id)),button('重试读取',()=>read(entry),'soft'))
  const edit=()=>enter(r)
  if (r.solo) soloActions(entry,info,canEdit,draft)
  else if (samples) {
    info.append(div('flex note',button('查看实例',edit,'soft'),small('来源 '+r.source+' · '+r.permission)))
  } else {
    const quick=allowed(r) && ready && !failures.has(id)
    info.append(
      div('actions',button('头尾反',()=>adjust(entry,true),'',!canEdit || !visible(pts[0]) || !visible(pts[1])),
        button('背腹反',()=>adjust(entry,false),'',!canEdit || (!visible(pts[2]) && !visible(pts[8]))),
        button('微调',edit,'soft')),
      div('approvals',button(quick?'正确 · 通过三点':done?'已确认 · 查看':'逐点核对',quick?()=>single(entry,'submit'):edit,'grow '+(done?'soft':'main'),quick && !canEdit),
        button('待定',()=>single(entry,'hold'),'',!canEdit),button('排除',()=>single(entry,'excluded'),'',!canEdit)))
    if (draft) info.append(div('ops note',button('撤销修正',()=>{drafts.delete(id);redraw(entry)},'bare'),button('存草稿',()=>single(entry,'save_draft'),'soft',!canEdit)))
  }
  image(entry)
  updateSelection()
}
function adjust(entry,head) {
  const points=copy(getPoints(entry.r))
  flip(points,head,entry.r.solo)
  entry.actions=(entry.actions||0)+1
  drafts.set(idOf(entry.r),{points,stamp:JSON.stringify(version(entry.r))})
  redraw(entry)
  if (entry.r.solo && !points[2]) {
    enter(entry.r)
    $('pt').children[2].click()
    $('message').textContent='请补充背侧位置'
  }
}
async function single(entry,action) {
  const r=entry.r
  const note=r.solo && action==='hold'?'暂跳过':action==='excluded' || action==='hold'?await reason(action==='hold'?'待定原因':'排除原因',issues):''
  if (note==null) return
  const points=getPoints(r).map((p,i)=>action==='submit' && i<3 ? {...p,reviewed:true} : confirmed(p)?p:null)
  try {
    const item=await request('/assignments/'+enc(r.assignment_id)+'/revisions',{...version(r),action,mode:'three',reason:note,points})
    if (!entry.card.isConnected || r!==entry.r) return
    updated(item,action)
    if (r.solo && action!=='save_draft') await advance(item)
    await refresh()
    progress()
    toast(states[item.status]||'已保存')
  } catch(err) {
    failedWrites.set(idOf(r),err.message)
    redraw(entry)
    throw err
  }
}
function updated(item,action) {
  if (item.solo && action && action!=='save_draft') saved(item)
  const id=idOf(item), entry=rendered.get(id)
  drafts.delete(id)
  selected.delete(id)
  failures.delete(id)
  failedWrites.delete(id)
  if (!entry) return
  const old=entry.r
  // Keep the cursor on the next unseen record when rows leave the current filter.
  const filter=query.get('status')
  if (item.solo && query.get('solo_status') && (item.solo_status==='done' || (query.get('solo_status')!=='todo' && item.solo_status!==query.get('solo_status')))) removed.add(id)
  if (!item.solo && query.get('sort')==='pending' && old.status==='pending' && item.status!=='pending') removed.add(id)
  if (filter && (['safe','attention','reviewed'].includes(filter)
    ? (filter==='safe'?!item.safe:filter==='attention'?item.safe:!['direction_reviewed','six_reviewed','adjudicated'].includes(item.status))
    : old.status===filter && item.status!==filter)) removed.add(id)
  rows[rows.indexOf(old)]=item
  entry.r=item
  redraw(entry)
  if (old.mask_version!==item.mask_version || (session.real && old.display_token!==item.display_token && item.solo_status!=='done')) read(entry)
}
async function read(entry) {
  entry.controller?.abort()
  entry.media?.close()
  entry.media=null
  const c=entry.controller=new AbortController()
  const timeout=setTimeout(()=>c.abort(),16000)
  try {
    const data=await loadMedia(entry.r,false,c.signal)
    if (entry.controller!==c || !entry.card.isConnected) {data.close();return}
    failures.delete(idOf(entry.r))
    entry.media=data
    entry.started=performance.now()
    if (entry.reselect && safeToSelect(entry.r)) selected.add(idOf(entry.r))
    entry.reselect=false
  } catch(err) {
    if (entry.controller!==c || !entry.card.isConnected) return
    failures.set(idOf(entry.r),c.signal.aborted?'图像超时':err.message)
  } finally { clearTimeout(timeout) }
  redraw(entry)
}
const resize=new ResizeObserver(changes=>{
  for (const {target} of changes) {
    const item=rendered.get(target.dataset.id)
    if (item) image(item)
  }
})
const lazy=new IntersectionObserver(changes=>{
  for (const {target,isIntersecting} of changes) {
    if (!isIntersecting) continue
    lazy.unobserve(target)
    const item=rendered.get(target.dataset.id)
    if (item) read(item)
  }
},{rootMargin:'450px'})
function card(r) {
  const pick=Object.assign(h('input','pick'),{type:'checkbox',disabled:true})
  pick.onchange=()=>{if (pick.checked) selected.add(idOf(r));else selected.delete(idOf(r));updateSelection()}
  const chip=h('span','chip')
  const photo=h('canvas','photo'),pv=h('canvas','preview'),caption=h('span','caption')
  const label=h('label','name',pick,r.species+' · '+r.scene)
  label.title=r.id
  const row=div('row')
  const box=h('article','card',div('spread ctop',label,chip),photo,div('band',pv,caption),row)
  const entry={card:box,photo,caption,preview:pv,pick,chip,row,r}
  if (r.solo) {
    entry.awaiting=r.solo_status==='preparing' && session.real
    box.addEventListener('pointerdown',()=>focusCard(entry,false))
    box.addEventListener('focusin',()=>focusCard(entry,false))
    label.prepend((offset+rows.indexOf(r)+1)+' · ')
  }
  box.dataset.id=idOf(r)
  photo.setAttribute('role','button')
  photo.setAttribute('aria-label','打开原图精调 · '+label.textContent)
  photo.tabIndex=0
  photo.onclick=pv.onclick=()=>enter(entry.r)
  photo.onkeydown=ev=>{if (ev.key==='Enter' || ev.key===' ') {ev.preventDefault();enter(entry.r)}}
  rendered.set(idOf(r),entry)
  grid.append(box)
  redraw(entry)
  resize.observe(box)
  lazy.observe(box)
}
function release() {
  focusCard(null)
  lazy.disconnect()
  resize.disconnect()
  for (const entry of rendered.values()) {
    entry.controller?.abort()
    entry.media?.close()
    entry.photo.width=entry.preview.width=1
  }
  rendered.clear()
  selected.clear()
}
function url(r) {
  const params=new URLSearchParams(query)
  if (r) params.set('assignment',idOf(r))
  return root+(samples?'/samples':'/review')+(r&&!samples?'/'+enc(r.id):'')+'?'+params
}
function enter(r,replace=false) {
  openRow=r
  const draft=currentDraft(r)
  const row={...r,locked:locked(r) || samples || r.solo_status==='done'}
  if (draft) {row.points=draft.points;row.revision=r.revision}
  if (!samples) {
    history[replace?'replaceState':'pushState']({editor:true},'',url(r))
  }
  openEditor(row,{
    dirty:!!draft,undoLast:r.solo?undoLast:null,advanceSolo:r.solo?advance:null,
    updated,
    exit,
    has:step=>{
      const i=rows.findIndex(x=>idOf(x)===idOf(r))
      return i>=0 && (step<0 ? offset+i>0 : offset+i+1<total)
    },
    navigate:async step=>{
      const i=rows.findIndex(x=>idOf(x)===idOf(r))
      let next=rows[i+step]
      if (!next) {
        const start=step>0?nextOffset():Math.max(0,offset-PAGE)
        await load(start,false)
        next=step>0?rows[0]:rows.at(-1)
      }
      if (next) enter(next,true)
      else exit(true)
    }
  })
}
function exit(complete=false) {
  discardEditor()
  const entry=openRow && rendered.get(idOf(openRow))
  openRow=null
  history.replaceState({},'',url())
  if (entry) entry.photo.focus({preventScroll:true})
  if (complete) toast('已保存，本页已到末尾')
  refresh().then(progress).catch(error)
}
function progress() {
  const counts=session.counts
  const n=session.solo?counts.confirmed:(counts.direction_reviewed||0)+(counts.six_reviewed||0)
  for (const b of document.querySelectorAll('.fp .filters button[data-status]')) {
    const key=b.dataset.status
    b.querySelector('b').textContent=key?counts[key]??'':counts.instances
  }
  $('progress').textContent='已确认 '+n+' / '+counts.instances+' 条鱼'
  $('fill').style.width=Math.min(100,100*n/(counts.instances||1))+'%'
}
async function load(start=0,changeURL=true) {
  loading?.abort()
  const control=loading=new AbortController()
  const q=new URLSearchParams(query)
  q.set('offset',start)
  q.set('limit',PAGE)
  const result=await request('/instances?'+q,undefined,control.signal)
  if (control!==loading || stopped) return
  offset=start
  query.set('offset',start)
  total=result.total
  if (localOnly) {
    localOnly=false
    $('unsaved').classList.remove('dark')
    notice('')
  }
  removed.clear()
  rows=result.items
  if (start && !rows.length && total) return load(Math.max(0,start-PAGE),changeURL)
  release()
  grid.replaceChildren()
  rows.forEach(card)
  if (session.solo && rows.length) focusCard(rendered.get(idOf(rows[0])),false)
  if (!rows.length) grid.append(div('empty pane',session.real && !session.counts.instances
    ? '暂无获准的开发样本。首张准备好后会自动显示。'
    : '当前筛选下没有样本'))
  $('page').hidden=session.real && !offset && total<=PAGE
  if (!rows.length && session.real && !session.counts.instances && document.body.dataset.gateway) {
    grid.firstChild.append(div('note',Object.assign(h('a','main','用合成鱼体验标注 →'),{href:'/practice/legacy/fishpose/review'})))
  }
  if (changeURL) history.replaceState({},'',url())
  $('page').replaceChildren(
    button('上一页',()=>load(Math.max(0,offset-PAGE)),'',!offset),
    small((total?offset+1:0)+' – '+(offset+rows.length)+' / '+total),
    button('下一页',()=>load(nextOffset()),'',offset+rows.length>=total))
  updateSelection()
  progress()
}
async function bulk(undo=false) {
  const items=rows.filter(r=>selected.has(idOf(r)) && safeToSelect(r)).map(r=>({assignment_id:r.assignment_id,page_token:r.page_token,display_token:r.display_token,visible:true,...version(r)}))
  if (!undo && (!items.length || !await ask('确认 '+items.length+' 条鱼的三个点？','仅确认方向，剩余点待补。请确认已逐张核对吻端、尾端与背侧。本页其余 '+(rows.length-items.length)+' 条不提交。'))) return
  const result=await request(undo?'/bulk/'+enc(undoId)+'/undo':'/bulk',undo?{}:{items})
  const bad=result.results.filter(v=>v.status!=='success')
  undoId=undo?null:result.id
  await refresh()
  await load(offset)
  for (const v of bad) {
    const row=rows.find(r=>r.assignment_id===v.id || r.id===v.id)
    if (!row) continue
    rendered.get(idOf(row)).reselect=true
    failedWrites.set(idOf(row),v.reason || v.status)
    redraw(rendered.get(idOf(row)))
  }
  notice((undo?'撤销':'批量提交')+'成功 '+(result.results.length-bad.length)+' 条'+(bad.length?'，未完成 '+bad.map(z=>z.id+' '+(z.reason||z.status)).join('、'):''))
}
async function createBatch() {
  const ids=rows.filter(r=>selected.has(idOf(r))).map(r=>r.id)
  const reviewers=taskOwner.value.split(/[,，]/).map(s=>s.trim()).filter(Boolean)
  if (reviewers.length || mode.value==='blind') {
    if (reviewers.length!==(mode.value==='blind'?2:1) || new Set(reviewers.map(s=>s.toLowerCase())).size!==reviewers.length || reviewers.some(s=>!/^[a-zA-Z0-9_-]{1,40}$/.test(s))) {
      taskOwner.focus()
      return notice('快审指定一人或留空。盲标需两个不同账号，以逗号分隔，仅限 1–40 位字母、数字、下划线和短横线。')
    }
  }
  if (!taskName.value.trim()) {taskName.focus();return notice('请填写批次名称')}
  if (!await ask('创建 '+ids.length+' 条私有任务？','计划 '+quantity.value+' 条，本次仅纳入选中的实例。')) return
  const result=await request('/batches',{name:taskName.value.trim(),ids,mode:mode.value})
  if (reviewers.length) {
    try {await request('/batches/'+enc(result.id)+'/assign',{reviewers})}
    catch (err) {return notice('批次已创建 '+result.id+'，分配未确认。'+err.message)}
  }
  await refresh()
  await load(offset)
  notice('已创建 '+taskName.value+' · 接受 '+result.accepted+' · 跳过 '+(Array.isArray(result.skipped)?result.skipped.length:result.skipped))
  $('notice').append(' ',Object.assign(h('a','','进入批次'),{href:root+'/review?batch='+enc(result.id)}))
}
export async function review(isSample,detail) {
  samples=isSample
  query=new URLSearchParams(location.search)
  const assignment=query.get('assignment')
  query.delete('assignment')
  const statusKey=session.solo?'solo_status':'status'
  if (session.solo && !query.has(statusKey) && !detail) query.set(statusKey,'todo')
  if (!query.has('sort')) query.set('sort','pending')
  title(samples?'样本选择':'鱼体姿态快审',samples?'按组选择已有鱼获，沿用来源及历史划分。':'先看原图上的头、尾、背，再看转正后的鱼。拖动错位的点即可修正。')
  const fields=div('flex fields')
  function filter(key,label,options) {
    const node=select(label,[['',label],...options],query.get(key)||'')
    node.onchange=()=>{if(node.value)query.set(key,node.value);else query.delete(key);load().catch(error)}
    fields.append(node)
  }
  fields.classList.add('scrollable')
  filter('batch','我的任务',session.batches.map(b=>[b.id,b.name+' · '+b.count]))
  filter('species','全部鱼种',Object.entries(session.species).map(([v,n])=>[v,v+' · '+n]))
  filter('scene','全部场景',session.scenes)
  filter('split','分组',[['train','开发'],['val','验证'],['test','测试']])
  if (samples) {
    filter('source','来源',[session.snapshot])
    filter('edge','触边',[['1','触边'],['0','未触边']])
    filter('multi','鱼数',[['1','多鱼'],['0','单鱼']])
    filter('permission','权限',[session.source_mode==='fixture'?'fixture':'approved'])
    filter('visibility','可见性',[['2','可见'],['1','遮挡可定位'],['0','缺失']])
  }
  const tabs=div('flex filters scrollable')
  for (const [key,txt] of session.solo?queues:filters) {
    const b=button(txt,async()=>{if (key || session.solo)query.set(statusKey,key);else query.delete(statusKey); await load();tabs.querySelectorAll('button').forEach(t=>t.className=t===b?'dark':'')},key===(query.get(statusKey)||'')?'dark':'')
    b.dataset.status=key
    b.append(h('b','',key?session.counts[key]:session.counts.instances))
    tabs.append(b)
  }
  if (!samples) {
    const unsaved=button('本页未保存',()=>{
      localOnly=!localOnly
      unsaved.classList.toggle('dark',localOnly)
      selected.clear()
      updateSelection()
      notice(localOnly && !rows.some(r=>drafts.has(idOf(r)))?'本页没有未保存修正':'')
    })
    unsaved.id='unsaved'
    tabs.append(unsaved)
  }
  const check=Object.assign(h('input'),{type:'checkbox',id:'selectAll'})
  check.onchange=()=>{
    selected.clear()
    const groups=new Set()
    for (const r of rows) if (check.checked && safeToSelect(r) && (!samples || (groups.size<Number(quantity.value) && !groups.has(r.group_key)))) {
      selected.add(idOf(r));groups.add(r.group_key)
    }
    updateSelection()
  }
  view=select('图片查看方式',[['photo','标记原图'],['cut','分离鱼体'],['clean','纯原图']],'photo')
  view.id='view'
  view.onchange=()=>rendered.forEach(session.solo?redraw:image)
  const doIt=Object.assign(button('',samples?createBatch:()=>bulk(),'soft'),{id:'approveM'})
  const undo=Object.assign(button('撤销上步',()=>bulk(true),'bare'),{id:'undoB',hidden:samples})
  const batch=div('spread batch',div('flex batch',h('label','',check,samples?'按组选取本页':'选择可快审项'),doIt,undo),view)
  const pane=div('pane',fields,div('spread',tabs,countEl('span','progress','stat')),div('meter',countEl('div','fill')),batch)
  if (samples) {
    taskName=Object.assign(h('input'),{placeholder:'批次名称',maxLength:64})
    taskOwner=Object.assign(h('input'),{placeholder:'审核人账号，逗号分隔'})
    mode=select('审核方式',[['review','快审'],['blind','双人盲标']],'review')
    quantity=Object.assign(h('input'),{type:'number',value:'20',min:1,max:24})
    quantity.setAttribute('aria-label','计划量')
    quantity.onchange=updateSelection
    pane.prepend(div('flex fields',taskName,mode,taskOwner,quantity,countEl('small','gap')),
      small('盲标仅验证隔离工作流。当前环境无真实审核身份，账号仅用于分配，无法切换身份或代签。'))
  } else pane.append(countEl('small','skip'))
  grid=countEl('div','cards','grid')
  const legend=div('flex legend')
  ;['吻端','尾端','背侧'].forEach((name,i)=>{
    const dot=h('i','dot')
    dot.style.background=['#42f8cc','#ffc460','#7ec3ff'][i]
    legend.append(h('span','',dot,name))
  })
  legend.append(small('虚线为待核建议'))
  $('main').append(pane,div('spread',legend,countEl('div','page','flex page')),grid,div('keys','点图进入微调　·　H 对调头尾　·　B 切换背侧　·　1–9 选点　·　方向键微移　·　Enter 确认并继续　·　Esc 关闭'))
  if (session.solo) bindSolo()
  await load(Number(query.get('offset'))||0,!detail)
  if (detail) {
    const r=rows.find(x=>x.id===detail && (!assignment || idOf(x)===assignment)) || await request('/instances/'+enc(detail)+(assignment?'?assignment='+enc(assignment):''))
    enter(r,true)
  }
  window.addEventListener('popstate',()=>{
    if (openRow) {
      if (edited()) {history.pushState({editor:true},'',url(openRow));$('closeE').click()}
      else exit()
    } else if (location.pathname.startsWith(root+'/review/')) location.reload()
  })
  window.addEventListener('beforeunload',ev=>{if (!stopped && drafts.size) {ev.preventDefault();ev.returnValue=''}})
  window.addEventListener('pagehide',release)
}

// Keep the current page mounted while a reviewer is looking at it.
let lastSaved, active, busy=false, stopped=false
function focusCard(entry,scroll=true) {
  active?.card.classList.remove('current')
  active=entry
  if (!entry) return
  entry.card.classList.add('current')
  if (scroll) entry.card.scrollIntoView({block:'center',behavior:'instant'})
}
async function advance(item) {
  if (openRow) exit()
  const index=rows.findIndex(r=>idOf(r)===idOf(item))
  const ordered=rows.slice(index+1).concat(rows.slice(0,index))
  const available=ordered.filter(r=>r.solo_status!=='done' && r.status!=='hold' && !failures.has(idOf(r)))
  let next=available.find(r=>r.solo_status==='ready') || available[0]
  if (!next && offset+rows.length<total && !selected.size && !drafts.size) {
    await load(nextOffset())
    next=rows[0]
  }
  if (next) focusCard(rendered.get(idOf(next)))
  else {
    focusCard(null)
    toast('本页已处理，异常与暂跳过项可稍后继续')
  }
}
function saved(item) {
  lastSaved=item
  $('soloUndo').disabled=busy
  $('soloUndo').hidden=false
}
const undoLast={
  available:()=>!!lastSaved,
  async run() {
    const r=lastSaved
    if (!r || busy || edited()) return
    busy=true
    grid.inert=true
    try {
      const item=await request('/assignments/'+enc(r.assignment_id)+'/revisions',
        {...version(r),action:'undo_last',display_token:r.display_token})
      lastSaved=null
      $('soloUndo').hidden=true
      if (openRow) exit()
      updated(item)
      removed.delete(idOf(item))
      await refresh()
      progress()
      const entry=rendered.get(idOf(item))
      if (entry) focusCard(entry)
      else enter(item)
      toast('已撤销上次保存')
    } finally {grid.inert=false;busy=false}
  }
}
async function retry(entry) {
  if (busy) return
  busy=true
  try {
    await request('/instances/'+enc(entry.r.id)+'/retry',{})
    entry.awaiting=true
    toast('已请求重试，等待处理')
  } finally {busy=false}
}
async function approve(entry,six) {
  const r=entry.r, points=getPoints(r)
  if (busy || stopped || !entry.media?.mask || !eligible(r,points,six) || view.value==='clean' || entry.card.hidden || !entry.card.isConnected) return
  busy=true
  const body=entry.retryBody || confirmation(r,points,six,entry.started,entry.actions)
  entry.card.inert=true
  try {
    let item
    try {
      item=await request('/assignments/'+enc(r.assignment_id)+'/revisions',body)
    } catch(e) {
      if (!e.status || e.status>=500) entry.retryBody=body
      else entry.retryBody=null
      failedWrites.set(idOf(r),e.message)
      redraw(entry)
      throw e
    }
    entry.retryBody=null
    updated(item,'submit')
    await advance(item)
    await refresh()
    progress()
  } finally {
    entry.card.inert=false
    busy=false
    if ($('soloUndo')) $('soloUndo').disabled=false
  }
}
function soloActions(entry,info,canEdit,draft) {
  const r=entry.r,points=getPoints(r),edit=()=>enter(r)
  const ready=canEdit && entry.media?.mask && view.value!=='clean'
  const six=ready && eligible(r,points,true)
  const dir=ready && eligible(r,points,false)
  const failed=r.solo_status==='failed'
  if (r.confirmed_box_only) info.append(small('人工确认框 · 无检测评分 · 仅单张审核'))
  if (r.solo_status==='preparing') { info.append(small('正在取图及分离，请稍候')); return }
  if (entry.retryBody) {
    info.append(button('重试原确认',()=>approve(entry,entry.retryBody.mode==='six'),'main'))
    return
  }
  if (r.solo_status==='done') {
    info.append(button('查看已保存记录',edit,'soft'))
    return
  }
  if (failed) info.append(div('inline-error',r.failure_reason||'无自动预标，可手动标点'))
  const scope=six?'六点':dir?'仅方向':''
  if (scope) info.append(small('本次确认 · '+scope))
  const main=button(scope?actionLabel(six,draft):failed?'手动标点':'微调核对',scope?()=>approve(entry,six):edit,'main grow primary')
  const action=div('flex approvals',main)
  if (six && dir) action.append(button('仅确认方向',()=>approve(entry,false),'soft'))
  info.append(action)
  if (!failed) {
    const flipH=button('头尾反',()=>adjust(entry,true),'swapH',!canEdit || !entry.media || !visible(points[0]) || !visible(points[1]))
    const flipB=button('背腹反',()=>adjust(entry,false),'swapB',!canEdit || !entry.media || (!visible(points[2]) && !visible(points[8])))
    info.append(div('actions',flipH,flipB,button('微调',edit,'soft')))
  }
  const extra=div('ops note')
  if (failed && session.real) extra.append(button('重试',()=>retry(entry),'soft',!canEdit))
  extra.append(button('暂跳过',()=>single(entry,'hold'),'',!canEdit),button('排除',()=>single(entry,'excluded'),'',!canEdit))
  if (draft) extra.append(button('撤销修正',()=>{drafts.delete(idOf(r));entry.actions=0;redraw(entry)},'bare'),button('存草稿',()=>single(entry,'save_draft'),'soft',!canEdit))
  info.append(extra)
}
function currentCard() {
  const inView=entry=>{
    const box=entry.photo.getBoundingClientRect()
    return box.width>0 && box.top>=0 && box.bottom<=innerHeight && entry.preview.getBoundingClientRect().bottom<=innerHeight
  }
  if (active && inView(active)) return active
  return [...rendered.values()].find(e=>inView(e) && e.r.solo_status!=='done')
}
function bindSolo() {
  const undo=button('已保存 · 撤销',()=>undoLast.run(),'soft')
  undo.hidden=true
  undo.id='soloUndo'
  $('main').append(undo)
  window.addEventListener('keydown',event=>{
    if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey || document.querySelector('dialog[open]') ||
        event.target.matches('input,select,textarea,[contenteditable]')) return
    const target={Enter:'.primary',h:'.swapH',H:'.swapH',b:'.swapB',B:'.swapB'}[event.key]
    if (!target || event.defaultPrevented) return
    if (event.key==='Enter' && event.target.closest('button') && !event.target.closest('.primary')) return
    if (event.target.closest('button,a') && !event.target.closest('.card')) return
    event.preventDefault()
    if (busy || event.repeat) return
    const entry=currentCard()
    if (entry) entry.row.querySelector(target)?.click()
  })
  let polling=false
  const poll=async()=>{
    if (polling || stopped || (openRow && !session.real) || busy || document.hidden) return
    polling=true
    try {
      await refresh()
      if (stopped) return
      if (session.real) {
        const allowed=new Set(session.visible_assignments)
        if (rows.some(r=>!allowed.has(idOf(r))) || (openRow && !allowed.has(idOf(openRow)))) {
          throw httpError(403)
        }
      }
      progress()
      if (openRow) return
      if (!rows.length && query.get('solo_status')==='todo' && session.counts.todo) await load(offset)
      for (const entry of rendered.values()) {
        if (!entry.awaiting || selected.has(idOf(entry.r)) || drafts.has(idOf(entry.r))) continue
        const item=await request('/instances/'+enc(entry.r.id))
        if (item.solo_status!=='preparing' && entry.card.isConnected && !openRow && !busy) {
          entry.awaiting=false
          updated(item)
        }
      }
    } catch(e) {error(e)}
    finally {polling=false}
  }
  const timer=setInterval(poll,10000)
  if (session.real) document.addEventListener('visibilitychange',poll)
  window.addEventListener('pagehide',()=>{
    clearInterval(timer)
    document.removeEventListener('visibilitychange',poll)
  })
  window.addEventListener('fp-restricted',()=>{
    // Full revocation has already unmounted the controls via fp-signout.
    if (!session.real || !grid.isConnected) return
    stopped=true
    lazy.disconnect()
    for (const entry of rendered.values()) {
      entry.controller?.abort()
      entry.media?.close()
      entry.media=null
      entry.photo.width=entry.preview.width=1
    }
    selected.clear()
    updateSelection()
  })
  window.addEventListener('fp-restored',()=>{
    stopped=false
    for (const entry of rendered.values()) lazy.observe(entry.card)
  })
  window.addEventListener('fp-signout',()=>{
    stopped=true
    drafts.clear()
    if (openRow) discardEditor()
    release()
    $('main').replaceChildren()
  })
}
