// DOM-free equivalent of the RGBA path of reference/review.js::processMask.
// The caller has already selected the instance and verified the source.
'use strict'
const fs = require('node:fs')
const kernel = require('./kernel.cjs')
const rules = require('./rules.cjs')
const extras = require('./extra.cjs')

function observe(data, w, h, verified) {
  if (![w,h].every(n => Number.isInteger(n) && n >= 16 && n <= 1280) ||
      data.length !== w*h*4) throw Error('BAD_FRAME')
  const alpha = new Uint8Array(w*h)
  for (let k=0; k<alpha.length; k++) alpha[k] = data[4*k+3]
  const {l,t,r,b,size,top,count} = rules.largest(alpha,w,h)
  const cw = r-l+1, ch = b-t+1
  if (size<450 || Math.max(cw,ch)<54 || size>w*h*.94) return {error:'SEG_EMPTY'}
  const buf = new Int32Array(cw*ch)
  const edgeMask = (l<=1?1:0)|(r>=w-2?2:0)|(t<=1?4:0)|(b>=h-2?8:0)
  for (let y=t; y<=b; y++) for (let x=l; x<=r; x++) {
    const k = y*w+x, i = k*4
    if (alpha[k]>=130)
      buf[(y-t)*cw+x-l] = (255<<24)|(data[i]<<16)|(data[i+1]<<8)|data[i+2]
  }
  const mask = {l,t,cw,ch,coverage:size/(w*h),components:count,kept:size/top,edgeMask}
  const raster = kernel.raster(buf,cw,ch)
  const f = Array.from(kernel.inspect(raster,384,edgeMask))
  const r1 = rules.frozenPose(raster,f)
  const r2 = rules.classify(f)
  const z = Array.from(kernel.measure3(raster,Float64Array.from(f)))
  const r3 = rules.candidate(f,z,r1)
  const r31 = rules.recheck(f,z,r1)
  const state = {w,h,workSize:[w,h],alpha,f,z,mask,r31,instanceVerified:verified}
  const native = f[0]===0 ? rules.projection(state) : Array(9).fill(null)
  const risks = []
  if (edgeMask) risks.push('EDGE')
  if (mask.kept<.92) risks.push('FRAGMENTED')
  if (!verified) risks.push('UNVERIFIED_INSTANCE')
  if (r31.route!=='TURN' || ['CLIPPED_HEAD','TIP_ATTACHMENT','CLIPPED_REVIEW'].includes(r31.why))
    risks.push(r31.why)
  try {
    if (!rules.truthFrom(native,state)) risks.push('INCOMPLETE')
  } catch { risks.push('GEOMETRY') }
  state.hazard = risks.length>0
  const extra = extras(state)
  const points = native.map((p,i) => {
    if (p) return {x:p[0],y:p[1],v:p[2]}
    if (extra[i]) return {x:extra[i].xy[0],y:extra[i].xy[1],v:2}
    return null
  })
  const origins = native.map((p,i) => p ? 'r31' : (extra[i]?.source || null))
  // The API uses degrees. Preserve the exact, unrounded radian output separately.
  const degrees = v => v.route==='TURN' && v.turn!=null ? v.turn*180/Math.PI : null
  const versions = {}
  for (const [id, v] of Object.entries({r036:r1,r2,r3,r31}))
    versions[id] = {...v,turnRadians:v.turn,turn:degrees(v)}
  return {
    route:r31.route,why:r31.why,turn:degrees(r31),retention:mask.kept,edges:edgeMask,
    points,origins,risks,mask,f,z,versions,params:rules.BASE,workSize:[w,h],
  }
}

const [w,h,verified] = process.argv.slice(2)
process.stdout.write(JSON.stringify(observe(fs.readFileSync(0),+w,+h,verified==='1')))
