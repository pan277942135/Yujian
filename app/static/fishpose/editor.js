import {eligible,confirmation,actionLabel} from './solo.js'
import {$,h,div,small,states,session,copy,reason,enc,ask,version,request,writable,error} from './common.js'
import {names,core,suggested,visible,confirmed,initial,orientation,flip,clamp,paint,preview,loadMedia} from './paint.js'

const tips=[
  '吻部最前端，避开钩、夹具和手','尾鳍末缘中央；叉尾取两叶末端连线中点',
  '躯干中段背侧轮廓，避开背鳍','本侧可见瞳孔中心，避开眼斑','鳃盖后缘中点',
  '背鳍基部中点','尾柄最窄截面中心','胸鳍根部','与背侧相对的躯干腹侧中段，避开腹鳍'
]
export const issues=['夹具或手干扰','尾部截断','分离错误','多鱼混入','不是鱼','看不清','需复核']
const editor=$('editor'),canvas=$('editCanvas')
const labels=['缺失','遮挡','可见']
let current
export const edited = () => current && (current.dirty || current.strokes.length || current.pending)
const message = str => $('message').textContent=str
const slots = e => e.mode==='six' ? core : core.slice(0,3)
const editable = e => writable() && !!e.r.assignment_id && !e.r.locked
function quick(e) {
  return e.media?.mask && !e.candidate && !e.hidden && e.zoom===1 && eligible(e.r,e.points,e.mode==='six')
}
function controls(e) {
  const {r,points,slot,dirty,strokes,pending}=e
  const readonly=!editable(e)
  const p=points[slot]
  const count=slots(e).filter(i=>confirmed(points[i])).length
  const geom=orientation(r,points)
  $('result').textContent=r.blind?'独立盲标':geom.text
  $('count').textContent='已核 '+count+' / '+slots(e).length
  $('fileLabel').textContent=r.species+' · '+r.scene
  $('resolution').textContent=r.width+' × '+r.height+' · '+(r.mask_version?'蒙版 v'+r.mask_version:'无蒙版')
  $('editState').textContent=pending?'提交中':dirty || strokes.length?'未保存':(states[r.status]||r.status)+' · v'+r.revision
  $('advice').textContent=(slot+1)+' '+names[slot]+' · '+tips[slot]+'　'+(p?.reason || (confirmed(p)?labels[p.v]:p?'候选待核':'未审'))
  $('edView').textContent=e.layer==='cut'?'看原图':'看蒙版'
  $('hide').textContent=e.hidden?'显示标记':'隐藏标记'
  $('zoom').textContent=({1:'放大 2×',2:'放大 4×',4:'适应窗口'})[e.zoom]
  $('candidate').textContent=e.candidate?'看修正':'看候选'
  $('three').className=e.mode==='three'?'dark':''
  $('six').className=e.mode==='six'?'dark':''
  $('approveE').textContent=e.mode==='six'?'确认六点并继续':'确认三点并继续'
  if (quick(e)) $('approveE').textContent=actionLabel(e.mode==='six',dirty)
  $('maskTools').hidden=(r.solo && !r.mask) || r.batch_mode==='blind' || r.blind || readonly
  $('candidate').hidden=$('reset').hidden=r.blind || !r.prediction
  $('edView').hidden=r.blind || (r.solo && !r.mask)
  $('edView').disabled=!e.media?.mask
  $('pan').disabled=e.zoom===1
  for (const id of ['pan','brush','rubber']) $(id).className=e.tool===id?'dark':''
  $('history').hidden=r.blind
  for (const id of ['last','next','closeE','three','six','candidate','brush','rubber','discardMask','saveMask','flipH','flipB','undoE','reset','issue','vis','occ','missing','erase','draft','approveE','defer','reject','partial']) {
    $(id).disabled=!!pending || (readonly && !['last','next','closeE','three','six','candidate'].includes(id))
  }
  $('last').disabled ||= !e.has(-1)
  $('next').disabled ||= !e.has(1)
  $('discardMask').disabled ||= !strokes.length
  $('saveMask').disabled ||= !strokes.length || dirty
  for (const id of ['brush','rubber']) $(id).disabled ||= dirty
  if (strokes.length) {
    for (const id of ['flipH','flipB','vis','occ','missing','erase','issue','reset','candidate','pan','draft','approveE','partial','zoom','defer','reject']) $(id).disabled=true
  }
  $('vis').disabled ||= !visible(p)
  $('occ').disabled ||= !visible(p)
  $('undoE').disabled ||= e.undo.length===0 && strokes.length===0
  $('flipH').disabled ||= !visible(points[0]) || !visible(points[1])
  $('flipB').disabled ||= !visible(points[2]) && !visible(points[8])
  $('approveE').disabled ||= !e.media || !!e.candidate
  $('partial').disabled ||= !e.media || !!e.candidate
  $('returnUndo').hidden=!r.solo || !e.undoLast?.available()
  $('returnUndo').disabled=!!pending || dirty || !!strokes.length
  if (e.retryBody) {
    $('approveE').textContent='重试原确认'
    for (const id of ['last','next','three','six','candidate','brush','rubber','flipH','flipB','undoE','reset','issue','vis','occ','missing','erase','draft','defer','reject','partial']) $(id).disabled=true
  }
  $('issue').value=e.issue
  Array.from($('pt').children).forEach((b,i)=>{
    const q=points[i]
    b.className=[slot===i?'dark':'',confirmed(q)?'verified':q?'suggested':''].join(' ')
    b.setAttribute('aria-pressed',String(slot===i))
    b.replaceChildren((i+1)+' '+names[i], h('i','',confirmed(q)?['缺','遮','✓'][q.v]:q?'?':''))
  })
}
function draw(e) {
  if (e!==current) return
  const view=e.candidate?suggested(e.r):e.points
  e.map=paint(canvas,e.r,e.media,view,e)
  preview($('zoomPreview'),e.r,e.media,view)
}
function render(e) {
  if (e!==current) return
  controls(e)
  draw(e)
}
function focusSlot(e,i) {
  e.slot=i
  if (!e.strokes.length) e.tool=''
  e.candidate=false
  e.hidden=false
  if (e.zoom>1 && visible(e.points[i])) e.anchor=[e.points[i].x,e.points[i].y]
  canvas.focus({preventScroll:true})
  render(e)
}
function advance(e) {
  const order=slots(e)
  const index=order.indexOf(e.slot)
  const next=[...order.slice(index+1),...order.slice(0,index+1)].find(i=>!confirmed(e.points[i]))
  focusSlot(e,next ?? e.slot)
}
function remember(e) {
  e.operations++
  e.undo.push(copy({points:e.points,issue:e.issue,slot:e.slot,dirty:e.dirty}))
  if (e.undo.length>60) e.undo.shift()
  e.dirty=true
  e.candidate=false
  e.hidden=false
  message('')
}
function undo(e) {
  if (e.pending) return
  if (e.strokes.length) e.strokes.splice(e.strokeStarts.pop() ?? 0)
  else if (e.undo.length) Object.assign(e,e.undo.pop())
  e.candidate=false
  render(e)
  canvas.focus({preventScroll:true})
}
function swap(e,head) {
  remember(e)
  flip(e.points,head,e.r.solo)
  if (!head && !e.points[2]) {
    focusSlot(e,2)
    message('另一侧缺少已核坐标，请重新指定背侧')
  } else render(e)
}
function mark(e,i,x,y,v=2,reason='') {
  e.points[i]={x:clamp(x),y:clamp(y),v,reviewed:true,reason}
}
function setVisibility(e,v) {
  const p=e.points[e.slot]
  if (!visible(p)) return message('请先点击图片定位')
  remember(e)
  mark(e,e.slot,p.x,p.y,v)
  advance(e)
}
function pointer(e,event) {
  const rect=e.drag?.rect || canvas.getBoundingClientRect()
  const a=event.clientX-rect.left, b=event.clientY-rect.top
  const {x,y,w,h}=e.map
  return {x:(a-x)/w,y:(b-y)/h,a,b}
}
function move(e,event) {
  if (!e.drag || e.drag.id!==event.pointerId) return
  const {x,y,a,b}=pointer(e,event), d=e.drag
  if (e.tool==='pan') {
    e.anchor=[clamp(d.ax-(a-d.a)/e.map.w),clamp(d.ay-(b-d.b)/e.map.h)]
  } else if (e.tool) {
    const radius=Number($('radius').value)/1000
    const prev=e.strokes.at(-1)
    if (prev && e.strokes.length>e.strokeStarts.at(-1) && Math.hypot(prev.x-x,prev.y-y)<radius*.2) return
    if (e.strokes.length>=500) {message('本次笔迹已满，请先保存蒙版');return}
    e.strokes.push({x:clamp(x),y:clamp(y),radius,erase:e.tool==='rubber'})
  } else mark(e,e.slot,x,y,e.points[e.slot]?.v||2)
  draw(e)
}
canvas.onpointerdown=event=>{
  const e=current
  if (!e || !e.map || e.retryBody || e.pending || e.drag || !event.isPrimary || event.button!==0 || (!editable(e) && e.tool!=='pan')) return
  const {x,y,a,b}=pointer(e,event)
  if (e.tool!=='pan' && (x<0 || y<0 || x>1 || y>1)) return
  canvas.setPointerCapture(event.pointerId)
  e.drag={id:event.pointerId,rect:canvas.getBoundingClientRect(),a,b,ax:e.anchor[0],ay:e.anchor[1]}
  if (e.tool==='brush' || e.tool==='rubber') e.strokeStarts.push(e.strokes.length)
  if (!e.tool) {
    let min=event.pointerType==='touch'?19:12
    e.points.forEach((p,i)=>{
      if (!visible(p)) return
      const dist=Math.hypot((p.x-x)*e.map.w,(p.y-y)*e.map.h)
      if (dist<min) {min=dist;e.slot=i}
    })
    remember(e)
  }
  move(e,event)
}
canvas.onpointermove=event=>{if(current) move(current,event)}
canvas.onpointerup=canvas.onpointercancel=event=>{
  const e=current
  if (e?.drag?.id!==event.pointerId) return
  e.drag=null
  if (e.tool) render(e)
  else advance(e)
}
async function fetchMedia(e) {
  const c=e.controller
  const timeout=setTimeout(()=>c.abort(),18000)
  try {
    const media=await loadMedia(e.r,true,c.signal)
    if (current!==e || e.controller!==c) {media.close();return}
    e.media=media
    e.started=performance.now()
    message(media.warning||'')
    render(e)
  } catch(err) {
    if (current!==e || e.controller!==c) return
    message('图片读取失败，'+(c.signal.aborted?'读取超时':err.message))
    const retry=h('button','soft','重试')
    retry.onclick=()=>{e.controller=new AbortController();fetchMedia(e)}
    $('message').append(retry)
  } finally {clearTimeout(timeout)}
}
export function openEditor(row,handlers) {
  current?.media?.close()
  current?.controller.abort()
  const e=current={r:row,operations:0,...handlers,edit:true,points:handlers.dirty ? copy(row.points) : initial(row),slot:0,issue:row.reason||'',mode:row.blind || (row.solo && row.can_six && !handlers.dirty)?'six':(row.mode || 'three'),
    controller:new AbortController(),strokes:[],strokeStarts:[],undo:[],tool:'',layer:'photo',zoom:1,anchor:[.5,.5],hidden:false,dirty:!!handlers.dirty}
  if (e.issue && !Array.from($('issue').options).some(o=>o.value===e.issue)) $('issue').add(new Option(e.issue,e.issue))
  $('maskTools').open=$('history').open=false
  $('log').replaceChildren()
  if (!editor.open) editor.showModal()
  editor.scrollTop=0
  message('')
  focusSlot(e,slots(e).find(i=>!confirmed(e.points[i]))??0)
  fetchMedia(e)
}
export function discardEditor() {
  current?.controller.abort()
  current?.media?.close()
  current=null
  editor.close()
  canvas.width=$('zoomPreview').width=1
  $('log').replaceChildren()
}
async function leave(e,step) {
  if (e.pending || e.drag) return
  if (edited() && !await ask('放弃未保存的调整？','选择取消返回编辑器，可先存草稿或保存蒙版。')) return
  if (step) await e.navigate(step)
  else e.exit()
}
async function save(e,action) {
  if (e.pending || e.drag || !editable(e)) return
  if (e.retryBody && action!=='submit') return message('上次请求未确认，请先重试原确认')
  if (e.strokes.length) return message('请先保存或取消蒙版笔迹')
  let note=e.issue
  if (action==='excluded' || action==='hold') {
    note=await reason(action==='excluded'?'排除原因':'待定原因',issues)
    if (!note) return
  }
  const assisted=action==='submit' && quick(e)
  if (action==='submit' && e.r.solo && (e.hidden || e.zoom!==1)) {
    e.hidden=false;e.zoom=1;e.anchor=[.5,.5];render(e)
    return message('已显示全部点位，请核对后再确认')
  }
  if ((action==='submit' && !assisted) || action==='partial') {
    const missing=slots(e).find(i=>!confirmed(e.points[i]))
    if (missing!==undefined) {
      focusSlot(e,missing)
      return message('请先核实'+names[missing]+'，可点选、确认可见或注明缺失')
    }
    if (action==='submit') {
      if (slots(e).some(i=>e.points[i].v<2)) return message('存在遮挡或缺失点，请选择「保存部分」')
      const g=orientation(e.r,e.points)
      if (g.angle==null) return message(g.text+'，可保存部分')
    }
  }
  const payload=e.retryBody || (assisted?confirmation(e.r,e.points,e.mode==='six',e.started,e.operations):{...version(e.r),action,mode:e.mode,points:e.points.map(p=>confirmed(p)?p:null),reason:note})
  if (e.r.solo && action!=='save_draft' && !assisted && !e.retryBody) {
    payload.elapsed_ms=Math.min(86400000,Math.round(performance.now()-(e.started||performance.now())))
    payload.operations=e.operations+1
  }
  e.pending=true
  controls(e)
  try {
    const item=await request('/assignments/'+enc(e.r.assignment_id)+'/revisions',payload)
    if (current!==e) return
    e.retryBody=null
    e.r=item
    e.issue=note
    e.undo=[]
    e.dirty=false
    e.updated(item,action)
    if (action==='save_draft') canvas.focus({preventScroll:true})
    message('已保存 · '+(states[item.status]||item.status)+' · v'+item.revision)
    if (action!=='save_draft') {
      if (item.solo && e.advanceSolo) return await e.advanceSolo(item)
      if (e.has(1)) await e.navigate(1)
      else e.exit(true)
    }
  } catch(err) {
    if (assisted && (!err.status || err.status>=500) && payload.base_revision===e.r.revision) e.retryBody=payload
    error(err)
  }
  finally {e.pending=false;render(e)}
}
async function saveMask(e) {
  if (e.pending || e.dirty || !e.strokes.length) return
  if (!await ask('保存蒙版新版本？','已有标注保留在历史中，当前结果需要重新审核。')) return
  e.pending=true
  controls(e)
  try {
    const item=await request('/instances/'+enc(e.r.id)+'/masks',{mask_version:e.r.mask_version,strokes:e.strokes})
    e.updated(item)
    openEditor(item,{advanceSolo:e.advanceSolo,undoLast:e.undoLast,has:e.has,navigate:e.navigate,exit:e.exit,updated:e.updated})
  } finally {e.pending=false;render(e)}
}
const events={
  returnUndo:e=>e.undoLast.run(),
  closeE:e=>leave(e,0),last:e=>leave(e,-1),next:e=>leave(e,1),
  three:e=>{e.mode='three';focusSlot(e,0)},six:e=>{e.mode='six';focusSlot(e,0)},
  hide:e=>{e.hidden=!e.hidden;render(e)},
  candidate:e=>{e.candidate=!e.candidate;render(e)},
  edView:e=>{e.layer=e.layer==='cut'?'photo':'cut';render(e)},
  zoom:e=>{
    e.zoom=e.zoom===4?1:e.zoom*2
    const p=e.points[e.slot]
    e.anchor=e.zoom===1 || !visible(p)?[.5,.5]:[p.x,p.y]
    e.tool=''
    render(e)
  },
  pan:e=>{e.tool=e.tool==='pan'?'':'pan';render(e)},
  brush:e=>{e.tool='brush';e.hidden=false;render(e)},
  rubber:e=>{e.tool='rubber';e.hidden=false;render(e)},
  discardMask:e=>{e.strokes=[];e.strokeStarts=[];e.tool='';render(e)},
  saveMask,flipH:e=>swap(e,true),flipB:e=>swap(e,false),
  reset:e=>{remember(e);e.points=suggested(e.r);focusSlot(e,0)},
  undoE:undo,vis:e=>setVisibility(e,2),occ:e=>setVisibility(e,1),
  erase:e=>{remember(e);e.points[e.slot]=null;render(e)},
  missing:async e=>{
    const why=await reason('缺失原因 · '+names[e.slot],['出框','遮挡不可定位','不适用','无法辨认'])
    if (why) {remember(e);mark(e,e.slot,0,0,0,why);advance(e)}
  },
  draft:e=>save(e,'save_draft'),approveE:e=>save(e,'submit'),partial:e=>save(e,'partial'),
  defer:e=>save(e,'hold'),reject:e=>save(e,'excluded')
}
for (const [id,fn] of Object.entries(events)) $(id).onclick=async()=>{
  if (!current || current.pending || current.drag) return
  try {await fn(current)} catch(err) {error(err)}
}
$('issue').onchange=()=>{remember(current);current.issue=$('issue').value;render(current)}
$('history').ontoggle=async()=>{
  const e=current
  if (!e || !$('history').open || e.r.blind) return
  $('log').replaceChildren(small('正在读取修订…'))
  try {
    const {items}=await request('/history/'+enc(e.r.id))
    if (e!==current) return
    $('log').replaceChildren(small(e.r.prediction ? 'R3.1 · '+e.r.prediction.route+' · '+e.r.prediction.why : '暂无预标'),
      ...items.map(z=>div('meta','v'+z.revision+' · '+z.actor+' · '+(states[z.status]||z.status)+' '+(z.reason||''))))
    if (e.r.mask_thumb?.startsWith('/api/legacy/fishpose/media/') && e.r.mask_version>1) {
      for (const version of [e.r.mask_version,e.r.mask_version-1]) {
        const img=Object.assign(h('img'),{width:128,alt:'蒙版 v'+version,src:e.r.mask_thumb+'&version='+enc(version)})
        $('log').append(div('flex note',small('蒙版 v'+version),img))
      }
    }
  } catch(err) {error(err)}
}
names.forEach((name,i)=>{
  const b=h('button','',name)
  b.onclick=()=>{if (current && !current.pending) focusSlot(current,i)}
  $('pt').append(b)
})
canvas.tabIndex=0
canvas.setAttribute('aria-label','原图点位编辑')
editor.oncancel=ev=>{ev.preventDefault();$('closeE').click()}
editor.onkeydown=ev=>{
  const e=current
  if (!e || e.pending || e.drag || (e.retryBody && ev.key!=='Enter') || ev.isComposing || ev.keyCode===229 || ev.target.matches('input,select,textarea,[contenteditable]') || $('sheet').open || $('batchDialog').open) return
  if (ev.key==='Enter' && ev.repeat) {ev.preventDefault();return}
  if (ev.repeat && !ev.key.startsWith('Arrow')) return
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase()==='z') {ev.preventDefault();$('undoE').click();return}
  if (ev.metaKey || ev.ctrlKey || ev.altKey) return
  if (/^[1-9]$/.test(ev.key)) {ev.preventDefault();focusSlot(e,Number(ev.key)-1);return}
  if (ev.key==='Enter') {ev.preventDefault();$('approveE').click();return}
  if (!editable(e) || e.strokes.length) return
  if (ev.key.toLowerCase()==='h') $('flipH').click()
  if (ev.key.toLowerCase()==='b') $('flipB').click()
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[ev.key]
  if (dir && visible(e.points[e.slot])) {
    ev.preventDefault()
    const p=e.points[e.slot],n=ev.shiftKey?5:1
    remember(e)
    mark(e,e.slot,p.x+n*dir[0]/(e.r.work_width||e.r.width),p.y+n*dir[1]/(e.r.work_height||e.r.height),p.v)
    render(e)
  }
}
new ResizeObserver(()=>{if(current) draw(current)}).observe(canvas)
window.addEventListener('fp-restricted',()=>{
  if (!current || !session.real) return
  current.controller.abort()
  current.media?.close()
  current.media=null
  canvas.width=$('zoomPreview').width=1
  $('log').replaceChildren()
})
window.addEventListener('fp-restored',()=>{
  if (!current) return
  current.controller=new AbortController()
  fetchMedia(current)
})
window.addEventListener('beforeunload',event=>{if (edited()) {event.preventDefault();event.returnValue=''}})
