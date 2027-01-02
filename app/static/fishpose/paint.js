// R3.1 marker vocabulary. Coordinates always refer to the upright frame.
import {copy,httpError,practice} from './common.js'

export const names=['吻端','尾端','背侧','鱼眼','鳃盖','背鳍','尾柄','胸鳍','腹侧']
export const core=[0,1,2,3,6,8]
const colors=['#42f8cc','#ffc460','#7ec3ff','#fee8f5','#fab6be','#b0c9ff','#f6a3ec','#eee488','#9fd9da']
export const visible = p => p && p.v>0
export const confirmed = p => p?.reviewed===true
export const clamp = x => Math.min(1,Math.max(0,x))
export const empty = () => Array(9).fill(null)
export function suggested(r) {
  return empty().map((_,i)=>{
    const p = !r.blind && r.prediction?.points?.[i]
    return p ? {...p,reviewed:false} : null
  })
}
export function initial(r) {
  return suggested(r).map((p,i)=>copy(r.points?.[i] ?? (r.revision && r.status!=='pending' ? null : p)))
}
export function flip(points,head,solo=false) {
  if (head) {
    if (!visible(points[0]) || !visible(points[1])) throw new Error('请先定位吻端和尾端')
    ;[points[0],points[1]]=[points[1],points[0]]
    for (const i of [3,4,5,6,7]) points[i]=null
    points[0].reviewed=points[1].reviewed=true
  } else {
    const back=points[2],belly=points[8]
    points[2]=belly?.v===2 && (solo || confirmed(belly)) ? belly : null
    points[8]=back?.v===2 && (solo || confirmed(back)) ? back : null
    if (solo) for (const i of [2,8]) if (points[i]) points[i].reviewed=true
    points[5]=points[7]=null
  }
}
export function orientation(r,points) {
  const [h,t,b]=points
  if (![h,t,b].every(p=>p?.v===2)) return {text:'请确认吻、尾、背均清晰可见'}
  const dx=(h.x-t.x)*r.width, dy=(h.y-t.y)*r.height
  const l=Math.hypot(dx,dy)
  const box=r.bbox || [0,0,1,1]
  if (!l || l < .34*Math.max(box[2]*r.width,box[3]*r.height)) return {text:'头尾间距过短'}
  const cross=dx*(b.y-t.y)*r.height-dy*(b.x-t.x)*r.width
  if (Math.abs(cross)<.026*l*l) return {text:'背侧过于接近中轴'}
  const d=Math.sign(cross), angle=Math.atan2(dy*d,-dx*d)
  return {angle,text:(d>0?'朝左':'朝右')+' · '+(Math.abs(angle)<.008?'已水平':(angle<0?'逆':'顺')+'时针 '+(Math.abs(angle)*180/Math.PI).toFixed(1)+'°')}
}
export async function loadMedia(r,full,signal) {
  async function load(path) {
    const url=new URL(path,location.origin)
    if (url.origin!==location.origin || !url.pathname.startsWith('/api/legacy/fishpose/media/')) throw new Error('无效媒体路径')
    if (practice) url.pathname='/practice'+url.pathname
    const response=await fetch(url,{cache:'no-store',signal,redirect:'error'})
    if (!response.ok) throw httpError(response.status)
    const bitmap=await createImageBitmap(await response.blob())
    if (signal.aborted) { bitmap.close(); throw signal.reason }
    return bitmap
  }
  const photo=await load(full?r.media:r.thumb)
  const maskURL=full?r.mask:r.mask_thumb
  let mask,warning
  if (maskURL && !r.blind) {
    try { mask=await load(maskURL) }
    catch(e) {
      if (signal.aborted || [401,403].includes(e.status)) { photo.close(); throw e }
      warning='蒙版不可读，可手工定位'
    }
  }
  let tint
  if (mask) {
    tint=document.createElement('canvas')
    tint.width=mask.width
    tint.height=mask.height
    const ink=tint.getContext('2d')
    ink.drawImage(mask,0,0)
    ink.globalCompositeOperation='source-in'
    ink.fillStyle='#19e4cd'
    ink.fillRect(0,0,tint.width,tint.height)
  }
  return {photo,mask,tint,warning,close(){photo.close(); mask?.close(); if (tint) tint.width=1}}
}
function surface(c,preview=false) {
  const W=c.clientWidth,H=c.clientHeight,d=Math.min(2,window.devicePixelRatio||1)
  if (!W || !H) return
  if (c.width!==Math.round(W*d)) c.width=Math.round(W*d)
  if (c.height!==Math.round(H*d)) c.height=Math.round(H*d)
  const g=c.getContext('2d')
  g.setTransform(d,0,0,d,0,0)
  const bg=g.createLinearGradient(0,0,W,H)
  bg.addColorStop(0,preview?'#10333d':'#233e47')
  bg.addColorStop(.55,preview?'#115452':'#31505a')
  bg.addColorStop(1,'#17343f')
  g.fillStyle=bg
  g.fillRect(0,0,W,H)
  return {g,W,H}
}
function text({g,W,H},msg) {
  g.save()
  g.fillStyle='#d9f0ed'
  g.textAlign='center'
  g.font='13px system-ui'
  g.fillText(msg,W/2,H/2+4,W-16)
  g.restore()
}
export function preview(canvas,r,media,points) {
  const base=surface(canvas,true)
  if (!base) return
  if (r.blind) return text(base,'独立盲标 · 不提供方向提示')
  if (!media) return text(base,'等待图像')
  const {g,W,H}=base
  const a=orientation(r,points).angle ?? 0
  const [x,y,w,h]=media.mask && r.bbox ? r.bbox : [0,0,1,1]
  const sw=w*r.width, sh=h*r.height
  const co=Math.abs(Math.cos(a)),si=Math.abs(Math.sin(a))
  const scale=Math.min((W-20)/(sw*co+sh*si),(H-20)/(sh*co+sw*si))
  g.save()
  g.setLineDash([5,6])
  g.strokeStyle='#ffffff40'
  g.beginPath();g.moveTo(0,H/2);g.lineTo(W,H/2);g.stroke()
  g.translate(W/2,H/2)
  g.rotate(a)
  g.scale(scale,scale)
  g.drawImage(media.mask||media.photo,-(x+w/2)*r.width,-(y+h/2)*r.height,r.width,r.height)
  g.restore()
}
export function paint(canvas,r,media,points,options={}) {
  const base=surface(canvas)
  if (!base) return
  if (!media) return text(base,options.message || '正在读取图像…')
  const {g,W,H}=base
  const scale=Math.min(W/r.width,H/r.height)*(options.zoom||1)
  const w=scale*r.width,h=scale*r.height
  const [ax,ay]=options.anchor||[.5,.5]
  const x=W/2-w*ax,y=H/2-h*ay
  const map={x,y,w,h,pos:p=>[x+p.x*w,y+p.y*h]}
  g.save()
  const cut=options.layer==='cut' && media.mask
  if (!cut && !options.edit && Math.abs(w-W)+Math.abs(h-H)>2) {
    const q=Math.max(W/w,H/h)
    g.save()
    g.globalAlpha=.23;g.filter='blur(12px)'
    g.drawImage(media.photo,(W-w*q)/2,(H-h*q)/2,w*q,h*q)
    g.restore()
  }
  g.drawImage(cut||media.photo,x,y,w,h)
  if (options.hidden || options.layer==='clean') {g.restore();return map}
  if (!cut && media.mask) {
    g.save()
    g.globalAlpha=.19
    g.drawImage(media.tint,x,y,w,h)
    g.restore()
  }
  function box(rect,active) {
    if (!rect) return
    const [l,t,a,b]=rect
    g.lineWidth=active?1.5:1
    g.strokeStyle=active?'#66ffe8':'#ffffff77'
    g.strokeRect(x+l*w,y+t*h,w*a,h*b)
    if (!active) { g.fillStyle='#102b3544';g.fillRect(x+l*w,y+t*h,w*a,h*b) }
  }
  for (const other of r.other_boxes || []) box(other,false)
  box(r.bbox,true)
  function line(p,q,color) {
    if (!visible(p)||!visible(q)) return
    g.save()
    g.beginPath();g.moveTo(...map.pos(p));g.lineTo(...map.pos(q))
    g.strokeStyle='#132e3f99';g.lineWidth=2.3;g.stroke()
    g.setLineDash([6,4]);g.strokeStyle=color;g.lineWidth=1.6;g.stroke()
    g.restore()
  }
  if (visible(points[0]) && visible(points[1])) {
    const [a,b,c]=points
    line(a,b,'white')
    if (r.solo) {
      const [u,v]=map.pos(a),[tx,ty]=map.pos(b)
      g.save()
      g.translate(u,v)
      g.rotate(Math.atan2(v-ty,u-tx))
      g.beginPath();g.moveTo(-17,-5);g.lineTo(-6,0);g.lineTo(-17,5)
      g.strokeStyle='#102b35';g.lineWidth=4;g.stroke()
      g.strokeStyle=colors[0];g.lineWidth=2;g.stroke()
      g.restore()
    }
    line({x:(a.x+b.x)/2,y:(a.y+b.y)/2,v:2},c,colors[2])
  }
  const labels=[]
  const position=(u,v,width)=>{
    for (const dy of [-10,3,-24,17,-38,32,-54]) {
      for (const dx of (u<W/2?[10,-width-10]:[-width-10,10])) {
        const x=u+dx,y=v+dy
        if (x<0 || x+width>W || y<0 || y+20>H) continue
        if (labels.some(([a,b])=>Math.abs(a-x)<width+1 && Math.abs(y-b)<21)) continue
        if (points.some(p=>{
          if (!visible(p)) return false
          const [a,b]=map.pos(p)
          return a>x-7 && a<x+width+7 && b>y-7 && b<y+27
        })) continue
        labels.push([x,y])
        return [x,y]
      }
    }
    return [Math.max(0,Math.min(W-width,u+10)),Math.max(0,Math.min(H-20,v-10))]
  }
  points.forEach((p,i)=>{
    if (!visible(p)) return
    const [u,v]=map.pos(p), active=options.slot===i
    if (u<-6||v<-6||u>W+6||v>H+6) return
    g.save()
    g.beginPath();g.arc(u,v,options.edit?6:4.4,0,Math.PI*2)
    g.fillStyle=colors[i];g.fill()
    g.lineWidth=1.8;g.strokeStyle='#092934'
    if (!confirmed(p)) g.setLineDash([3,2])
    g.stroke()
    if (active || p.v===1) {
      g.beginPath();g.arc(u,v,10,0,Math.PI*2)
      g.strokeStyle=p.v===1?'#ffc460':'white';g.stroke()
    }
    if (i<3 || options.edit || (r.solo && core.includes(i))) {
      const width=r.solo?32:22
      const [dx,dy]=r.solo?position(u,v,width):[Math.min(W-24,Math.max(2,u+(u<W/2?11:-33))),Math.min(H-22,Math.max(2,v-10))]
      g.beginPath();g.roundRect(dx,dy,width,20,5)
      g.fillStyle='#102b35ef';g.fill()
      g.fillStyle=colors[i];g.font='bold 12px system-ui';g.textAlign='center';g.textBaseline='middle'
      g.fillText(r.solo?names[i]:names[i][0],dx+width/2,dy+10)
    }
    g.restore()
  })
  for (const s of options.strokes||[]) {
    g.beginPath();g.arc(...map.pos(s),s.radius*Math.max(w,h),0,Math.PI*2)
    g.fillStyle=s.erase?'#ff815580':'#42f8cc88';g.fill()
  }
  g.restore()
  return map
}
