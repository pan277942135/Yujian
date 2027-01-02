import {$,h,div,small,link,button,session,version} from './common.js'
import {core,orientation} from './paint.js'

export const queues=[['todo','待我确认'],['ready','可直接确认'],['repair','需修正'],['failed','分离异常'],['done','已完成'],['','全部']]
export const scope=six=>six?core:core.slice(0,3)
export function eligible(r,points,six) {
  return r.solo && !r.manual_only && !r.blind && !r.stale && r.display_token &&
    (six?r.can_six:r.can_direction) && orientation(r,points).angle!=null &&
    scope(six).every(i=>points[i]?.v===2 && [points[i].x,points[i].y].every(v=>Number.isFinite(v) && v>=0 && v<=1))
}
export function confirmation(r,points,six,started,actions=0) {
  const indices=scope(six)
  const displayed=indices.map(i=>i+1)
  return {...version(r),mode:six?'six':'three',action:six?'confirm_six':'confirm_direction',
    display_token:r.display_token,displayed,reason:'',
    points:points.map((p,i)=>indices.includes(i)?{x:p.x,y:p.y,v:p.v}:null),
    elapsed_ms:Math.max(0,Math.round(performance.now()-started)),operations:actions+1}
}
export function actionLabel(six,changed) {
  return changed?'确认修正，下一张':six?'六点正确，下一张':'方向正确，下一张'
}
export function metrics() {
  const panel=div('metrics')
  const counts=session.counts
  for (const [key,label] of [...queues.slice(0,5),...Object.entries({
    predictions:'已预标',unchanged:'未改通过',corrected:'修正通过',direction_reviewed:'仅方向',
    complete:'六点齐全',partial:'部分',excluded:'排除',median_ms:'中位耗时',p90_ms:'P90 耗时',
    operations:'操作次数',undos:'撤销次数'
  })]) {
    const card=queues.some(([v])=>key===v)?link('/review?solo_status='+key,label,'pane'):div('pane',label)
    const value=counts[key]
    card.append(h('b','',value==null?'—':key.endsWith('_ms')?(value/1000).toFixed(1)+' 秒':value))
    panel.append(card)
  }
  const total=counts.instances
  return div('',div('spread',h('h2','','本人开发审核 · '+total+'/20'),
    link('/review','继续快审 ›')),small('预标覆盖 '+(total?Math.round(counts.predictions*100/total)+'%':'—')+
    ' · 首批缺口 '+Math.max(0,20-total)+' 张 · 同一鱼仅计一次，辅助审核通过率不代表准确率。'),panel)
}
