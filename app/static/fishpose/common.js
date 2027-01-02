export const practice = globalThis.location?.pathname?.startsWith('/practice/') === true
const prefix = practice ? '/practice' : ''
export const root = prefix + '/legacy/fishpose', api = prefix + '/api/legacy/fishpose'
export const session = {}, $ = id => document.getElementById(id)
export const states = {
  pending:'待审',draft:'草稿',direction_reviewed:'方向已审',six_reviewed:'六点已审',
  complete:'六点完整',partial:'部分标注',hold:'待定',excluded:'已排除',disputed:'需裁决',
  adjudicated:'已裁决',stale:'需重审',failed:'失败',safe:'可快审',attention:'需细看',
  reviewed:'已确认',queued:'排队中',running:'进行中',paused:'已暂停',
  cancelled:'已取消',done:'已完成',completed:'已完成'
}
export const enc = encodeURIComponent
export const copy = value => structuredClone(value)
export const writable = () => !session.readonly && !['viewer','observer'].includes(session.role)
export const admin = () => writable() && session.role === 'admin'
export const version = r => ({
  base_revision:r.revision, instance_version:r.instance_version,
  mask_version:r.mask_version, prediction_id:r.prediction_id ?? null
})
export function h(tag, cls, ...children) {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  node.append(...children.filter(v => v != null && v !== false))
  return node
}
export const div = (...args) => h('div', ...args)
export const small = str => h('small','',str)
export const link = (path,txt,cls) => Object.assign(h('a',cls,txt), {href:root+path})
export function button(txt, fn, cls='', disabled=false) {
  const b = h('button',cls,txt)
  b.disabled = !!disabled
  b.onclick = async event => {
    if (b.dataset.busy) return
    b.dataset.busy = '1'
    try { await fn(event) } catch(err) { error(err) } finally { delete b.dataset.busy }
  }
  return b
}
export function select(label, entries, value='') {
  const node = h('select')
  node.setAttribute('aria-label',label)
  node.title = label
  for (const e of entries) {
    const [v,t] = Array.isArray(e) ? e : [e,e]
    node.add(new Option(t,v))
  }
  node.value = value
  return node
}
export function table(headers,rows) {
  const make = (row,tag) => h('tr','',...row.map(x => h(tag,'',x ?? '—')))
  return div('table',h('table','',h('thead','',make(headers,'th')),h('tbody','',...rows.map(row=>make(row,'td')))))
}
export function title(name,description,...tools) {
  $('main').replaceChildren(div('spread title',div('',h('h1','',name),h('p','',description)),div('flex',...tools)))
}
export function notice(str='') {
  $('notice').hidden = !str
  $('notice').textContent = str
}
let toastTimer
export function toast(str) {
  clearTimeout(toastTimer)
  $('toast').textContent = str
  $('toast').hidden = false
  toastTimer = setTimeout(() => $('toast').hidden = true,3200)
}
export function error(e) {
  if (e.name==='AbortError') return
  const msg = e.message || String(e)
  if ($('editor').open) $('message').textContent = msg
  else notice(msg)
}
export function sheet(label,...children) {
  $('sheetTitle').textContent = label
  $('sheetBody').replaceChildren(...children)
  $('sheet').showModal()
}
export function ask(title,message) {
  return new Promise(resolve => {
    const d = $('batchDialog')
    $('btitle').textContent=title
    $('btext').textContent=message
    d.returnValue=''
    d.onclose=()=>resolve(d.returnValue==='yes')
    $('bcancel').onclick=()=>d.close('no')
    $('bok').onclick=()=>d.close('yes')
    d.showModal()
  })
}
export function reason(label,choices) {
  return new Promise(resolve => {
    const d=$('sheet')
    const choose = text => { d.close(); resolve(text) }
    const custom = Object.assign(h('input'),{placeholder:'其他原因',maxLength:100})
    sheet(label,div('flex',...choices.map(v=>button(v,()=>choose(v),'soft'))),
          div('flex note',custom,button('确定',()=>{if (custom.value.trim()) choose(custom.value.trim())})))
    d.onclose=()=>{ d.onclose=null; resolve(null) }
  })
}
export function httpError(status, detail) {
  if (session.solo && [401,403,404].includes(status)) window.dispatchEvent(new CustomEvent('fp-restricted',{detail:status}))
  const messages={401:'登录已过期，请在新标签页登录后再重试',403:'当前身份没有此操作权限',404:'任务不存在或已撤回',409:'版本已变化，请保留当前修改并重新核对',422:'数据无法通过校验，请检查点位和版本'}
  const fallback = messages[status] || '请求失败，稍后重试'
  const msg = typeof detail==='string' && detail!==fallback ? fallback+' · '+detail : fallback
  return Object.assign(new Error(msg),{status})
}
const pending = new Map()
export async function request(path,body,signal) {
  const headers={'Accept':'application/json'}
  const opts={cache:'no-store',headers,signal,redirect:'error'}
  let key
  if (body!==undefined) {
    if (!writable() && path!=='/logout') throw new Error('当前只读，无法修改')
    opts.method='POST'
    opts.body=JSON.stringify(body)
    key=path+'\n'+opts.body
    if (!pending.has(key)) pending.set(key,crypto.randomUUID())
    Object.assign(headers,{'Content-Type':'application/json','X-CSRF-Token':session.csrf,'Idempotency-Key':pending.get(key)})
  }
  let res,data
  try {
    res=await fetch(api+path,opts)
    data=res.status===204?{}:await res.json()
  } catch(e) {
    if (e.name==='AbortError') throw e
    throw new Error('请求未确认，请检查登录和网络，再重试原操作')
  }
  if (res.ok || (res.status<500 && res.status!==401)) pending.delete(key)
  if (!res.ok) throw httpError(res.status,data.detail)
  return data
}
export async function refresh() {
  const s=await request('/summary')
  if (session.actor && (s.actor!==session.actor || s.real!==session.real || s.role!==session.role)) {
    window.dispatchEvent(new Event('fp-signout'))
    throw new Error('身份已变化，请重新载入页面')
  }
  Object.assign(session,s)
  $('identity').textContent=[s.real?'真实开发图 · 本人快审':s.source_mode==='fixture'?'合成练习 · 隔离环境':'只读来源',s.actor,s.solo?s.role:'',s.readonly?'只读':''].filter(Boolean).join(' · ')
}
