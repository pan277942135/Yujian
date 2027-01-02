import {$,h,div,small,link,button,select,table,notice,toast,title,root,api,request,session,refresh,states,enc,ask,admin,writable,sheet,error} from './common.js'
import {names,confirmed,orientation,paint,loadMedia,preview} from './paint.js'

const batchList = batches=>batches.map(b=>[b.id,b.name+' · '+b.count])
const batchName = id=>session.batches.find(b=>b.id===id)?.name || '当前批次'
const editor = r=>link('/review/'+enc(r.id)+(r.assignment_id?'?assignment='+enc(r.assignment_id):''),'打开微调 ›')
export function prelabel() {
  title('预标任务','R3.1 · '+session.snapshot+' · 仅处理已授权的开发批次，复用同版本结果。')
  const available=session.batches.filter(b=>b.mode==='review' && b.count)
  const batch=select('开发批次',[['','选择开发批次'],...batchList(available)])
  const kind=select('任务类型',[['prelabel','姿态预标'],['prepare','样本准备']],'prelabel')
  const estimate=small('请选择批次查看数量')
  const list=div('')
  const jobs=new Map(session.jobs.map(j=>[j.id,j]))
  const launch=button('启动任务',async()=>{
    const j=await request('/jobs',{batch_id:batch.value,type:kind.value})
    jobs.set(j.id,j)
    render()
  },'main',true)
  batch.onchange=()=>{
    const b=available.find(b=>b.id===batch.value)
    estimate.textContent=b?'预计处理 '+b.count+' 条':'请选择批次查看数量'
    launch.disabled=!b || !admin()
  }
  $('main').append(div('pane flex',batch,kind,estimate,launch),list)
  let timer
  async function poll() {
    try {
      for (const j of jobs.values()) {
        if (j.status!=='running') continue
        const update=await request('/jobs/'+enc(j.id))
        if (jobs.get(j.id)===j) jobs.set(j.id,update)
      }
      render()
    } catch(e) {error(e)}
  }
  function render() {
    clearTimeout(timer)
    list.replaceChildren()
    if (!jobs.size) list.append(div('empty','暂无任务'))
    for (const j of Array.from(jobs.values()).reverse()) {
      const actions=div('flex')
      for (const [action,label,enabled] of [
        ['pause','暂停',j.status==='running'],['resume','续跑',j.status==='paused'||j.status==='running'],
        ['cancel','取消',['running','paused'].includes(j.status)],['retry','仅重试失败',j.status==='done' && j.failed]
      ]) {
        actions.append(button(label,async()=>{
          if (action==='cancel' && !await ask('取消后续处理？','已完成的预标记录将保留。')) return
          const update=await request('/jobs/'+enc(j.id)+'/control',{action})
          jobs.set(j.id,update)
          render()
        },'',!admin() || !enabled))
      }
      const bar=div('')
      bar.style.width=(100*(j.done+j.failed)/Math.max(1,j.total))+'%'
      list.append(div('pane note',div('spread',h('b','',batchName(j.batch_id)+' · '+(j.type==='prepare'?'样本准备':'预标')),
        h('span','chip',states[j.status]||j.status)),div('meter',bar),
        div('spread',small('完成 '+j.done+' / '+j.total+'　失败 '+j.failed+'　累计耗时 '+Number(j.elapsed||0).toFixed(2)+' 秒'),actions),
        ...(j.errors||[]).map(x=>div('reasons',(x.task?.instance||'')+' '+x.reason)),link('/review?batch='+enc(j.batch_id),'查看批次 ›')))
    }
    if (Array.from(jobs.values()).some(j=>j.status==='running')) timer=setTimeout(poll,900)
  }
  window.addEventListener('pagehide',()=>clearTimeout(timer))
  render()
}

const family = {complete:'六点完整',partial:'部分标注'}
export function datasets() {
  title('独立姿态集合',session.solo?'本轮仅开放预检，冻结、导出和训练均关闭。':'仅冻结已确认且通过预检的姿态版本。三点方向与未决双标不进入完整集。')
  const name=Object.assign(h('input'),{maxLength:80,placeholder:'版本名称'})
  const kind=select('集合类型',Object.entries(family),'complete')
  const batch=select('审核批次',[['','全部可用批次'],...batchList(session.batches)])
  const result=div('meta note','请先完成分组和权限预检。')
  const history=div('pane')
  const args=()=>({name:name.value.trim(),kind:kind.value,batch_id:batch.value})
  let checked
  const check=button('预检',async()=>{
    const params=args()
    const data=await request('/datasets/preflight',params)
    if (JSON.stringify(params)!==JSON.stringify(args())) return
    checked=data
    result.replaceChildren(h('b','','符合条件 '+data.count+' 个实例'),data.digest?small('　摘要 '+data.digest.slice(0,12)):null,...data.issues.map(x=>div('reasons',String(x))))
    freeze.disabled=!admin() || !data.count || !!data.issues.length
  },'soft',session.solo?!writable():!admin())
  const freeze=button('冻结新版本',async()=>{
    if (!checked || !await ask('冻结 '+name.value+'？','确认冻结 '+checked.count+' 个实例。冻结后不可覆盖旧版本。')) return
    await request('/datasets/freeze',{...args(),confirm:true,digest:checked.digest})
    clear()
    await refresh()
    draw()
    toast('新版本已冻结')
  },'main',true)
  function clear() {checked=null;result.textContent='参数已变动，请重新预检。';freeze.disabled=true}
  name.oninput=kind.onchange=batch.onchange=clear
  $('main').append(div('pane',div('flex fields',name,kind,batch,check,freeze),result),history)
  if (session.solo) {freeze.remove();history.remove();return}
  function draw() {
    const rows=session.datasets.map(d=>{
      const buttons=div('ops')
      for (const format of ['jsonl','coco','csv']) {
        buttons.append(button(format.toUpperCase(),async()=>{
          const file=await request('/exports',{dataset_id:d.id,format})
          const download=Object.assign(h('a','',format.toUpperCase()+' · 下载'),{href:api+'/exports/'+enc(file.id),download:''})
          sheet(d.name,div('note',download),small('SHA-256 '+file.sha256))
        },'soft',!admin()))
      }
      return [d.name,family[d.kind],d.count,d.created,buttons]
    })
    history.replaceChildren(h('h2','','冻结历史'),rows.length?table(['版本','范围','实例','冻结时间','独立导出'],rows):small('尚未冻结版本'))
    if (rows.length<2) return
    const options=session.datasets.map(d=>[d.id,d.name])
    const a=select('原版本',options,options[1][0]),b=select('新版本',options,options[0][0]),delta=small('')
    function difference() {
      const from=session.datasets.find(x=>x.id===a.value),to=session.datasets.find(x=>x.id===b.value)
      const n=to.count-from.count
      delta.textContent=family[from.kind]+' → '+family[to.kind]+' · 实例数量变化 '+(n>=0?'+':'')+n
    }
    a.onchange=b.onchange=difference
    difference()
    history.append(div('flex note',a,b,delta))
  }
  draw()
}

const angle=value=>Number.isFinite(value)?value.toFixed(1)+'°':'—'
const formats={r036:'R036',r2:'R2',r3:'R3',r31:'R3.1'}
function comparison(row) {
  const versions=row.prediction?.versions||{}
  const rows=Object.entries(formats).map(([key,label])=>{
    const p=versions[key]
    return p?[label,p.route,angle(p.turn),p.h??'—',p.d??'—',p.why||'—']:[label,'未计算']
  })
  const geom=orientation(row,row.points)
  rows.push(['人工',row.points.some(confirmed)?states[row.status]:'未审核',geom.angle!=null?angle(geom.angle*180/Math.PI):'—','—','—',row.reason||'—'],['K1','未训练'])
  return table(['版本','路线','转角','头向 h','背向 d','依据'],rows)
}
export async function compare() {
  title('规则对比','同一实例、同一蒙版。分数表示证据强度。K1 未训练，暂无人工误差统计。')
  const panel=div('pane'),result=div('pane'),pager=div('flex')
  const batch=select('批次',[['','全部批次'],...batchList(session.batches.filter(b=>b.mode!=='blind'))])
  $('main').append(panel,result)
  let offset=0,controller,loaded
  async function list() {
    const data=await request('/instances?offset='+offset+'&limit=24&batch='+enc(batch.value))
    const rows=data.items.filter(x=>!x.blind)
    const item=select('目标实例',rows.map(r=>[r.assignment_id,r.species+' · '+r.scene+' · '+r.id]),rows[0]?.assignment_id)
    pager.replaceChildren(button('上一页',()=>{offset-=24;return list()},'',offset<24),button('下一页',()=>{offset+=24;return list()},'',offset+24>=data.total))
    panel.replaceChildren(div('flex',batch,item,pager))
    async function render() {
      controller?.abort()
      loaded?.close()
      const c=controller=new AbortController()
      const r=rows.find(x=>x.assignment_id===item.value)
      if (!r) return result.replaceChildren(small('当前页无已解盲实例'))
      const photo=h('canvas','photo'),pv=h('canvas','preview')
      const metrics=div('',comparison(r),h('p','meta note',r.prediction?'蒙版 v'+r.mask_version+' · '+r.prediction.why+' · '+(r.prediction.risks||[]).join('、'):'未计算'),editor(r))
      const cause=h('details','',h('summary','','规则证据'),h('pre','',JSON.stringify(r.prediction?.versions||{},null,2)))
      metrics.append(cause)
      result.replaceChildren(div('compare',div('card',photo,pv),metrics))
      const media=await loadMedia(r,false,c.signal)
      if (controller!==c) return media.close()
      loaded=media
      paint(photo,r,loaded,r.prediction?.points||[])
      preview(pv,r,loaded,r.prediction?.points||[])
    }
    item.onchange=()=>render().catch(error)
    await render()
  }
  batch.onchange=()=>{offset=0;list().catch(error)}
  window.addEventListener('pagehide',()=>{controller?.abort();loaded?.close()})
  await list()
}
async function inspect(r) {
  const data=await request('/history/'+enc(r.id))
  const body=div('')
  sheet('修订与裁决 · '+r.species,body)
  body.append(div('reasons',(r.diffs||[]).join('、')))
  const reason=Object.assign(h('input'),{placeholder:'裁决理由',maxLength:200})
  if (r.status==='disputed') body.append(reason)
  const seen=new Set()
  for (const z of data.items) {
    const latest=!seen.has(z.assignment_id)
    seen.add(z.assignment_id)
    const points=z.points || z.data?.points || []
    const card=div('pane note',h('b','',z.actor+' · v'+z.revision+' · '+(states[z.status]||z.status)),div('meta',z.reason))
    if (points.length) card.append(table(['点位','位置','可见性'],points.map((p,i)=>[names[i],p?.v?Number(p.x).toFixed(4)+' / '+Number(p.y).toFixed(4):'—',p?['缺失','遮挡','可见'][p.v]:'未审'])))
    if (latest && points.length && r.thumb?.startsWith('/api/legacy/fishpose/media/')) {
      const c=h('canvas','photo')
      card.append(c)
      const control=new AbortController()
      $('sheet').addEventListener('close',()=>control.abort(),{once:true})
      loadMedia({...r,blind:true},false,control.signal).then(media=>{
        try { if (c.isConnected) paint(c,r,media,points) } finally {media.close()}
      }).catch(e=>{if (!control.signal.aborted) card.append(div('inline-error',e.message))})
    }
    if (latest && r.status==='disputed' && z.assignment_id && ['admin','judge','adjudicator'].includes(session.role)) {
      card.append(button('采用此版本',async()=>{
        if (!reason.value.trim()) return reason.focus()
        if (!await ask('签署裁决？','确认已逐点核对两份原始记录和差异，采用当前版本。')) return
        try {
          await request('/cases/'+enc(r.id)+'/resolve',{assignment_id:z.assignment_id,revision:z.revision,reason:reason.value.trim()})
          $('sheet').close()
          await cases()
        } catch(e) {card.append(div('inline-error',e.message))}
      },'main',!writable()))
    }
    body.append(card)
  }
  if (!data.items.length) body.append(small('暂无可见修订'))
}
export async function cases(offset=0,selected='') {
  title('问题与裁决','逐项核查风险与独立双标差异。历史失败样本仅用于开发回归。')
  const result=await request('/cases?limit=60&offset='+offset)
  const filter=select('问题类型',[['','全部问题'],['disputed','需裁决'],['EDGE','触边或截尾'],['multi','多鱼'],['hold','待定'],['excluded','排除'],['stale','需重审'],...['头尾反','背腹反','分离错','眼斑','横漂','夹具','点位偏差']])
  filter.value=selected
  const box=div('pane')
  $('main').append(box)
  function draw() {
    const rows=result.items.filter(r=>{
      const key=filter.value
      return !key || key===r.status || (key==='EDGE' && r.edge) || (key==='multi' && r.multi) || [r.reason,r.scene,r.prediction?.why,...(r.prediction?.risks||[])].join(' ').includes(key)
    })
    box.replaceChildren(div('flex fields',filter,small('本页匹配 '+rows.length+' 条 · 问题总数 '+result.total),
      button('上一页',()=>cases(Math.max(0,offset-60),filter.value),'',!offset),
      button('下一页',()=>cases(offset+60,filter.value),'',offset+60>=result.total)),rows.length?
      table(['鱼种','场景','状态','原因','操作'],rows.map(r=>[
        r.species,r.scene,states[r.status]||r.status,r.reason||r.diffs?.join('、')||r.prediction?.why||'需细看',
        div('flex',editor(r),button('查看记录',()=>inspect(r),'soft'))])):small('暂无匹配问题'))
  }
  filter.onchange=draw
  draw()
}
