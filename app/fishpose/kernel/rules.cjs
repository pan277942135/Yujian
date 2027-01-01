const kernel = require('./kernel.cjs')
const BASE = [1,1,.28,.21]
function classify(f,p=BASE){
 const z=kernel.vote(Float64Array.from(f),...p).split('|');
 return {route:z[0],h:+z[1],d:+z[2],turn:z[3]=='null'?null:+z[3],sh:+z[4],sd:+z[5],eye:+z[6],tail:+z[7],shape:+z[8],iris:+z[9],tone:+z[10],why:z[11]}
}
function candidate(f,z,old,p=[1,1,.28,.21]){
 const a=kernel.vote3(Float64Array.from(f),z?Float64Array.from(z):new Float64Array(176),old.h,old.d,old.why,...p).split('|')
 return {route:a[0],h:+a[1],d:+a[2],turn:a[3]==='null'?null:+a[3],sh:+a[4],sd:a[5]==='null'?null:+a[5],why:a[6],profile:a[7],parts:a[8].split(',').map(Number),input:z?.[0]?'pixels':'legacy'}
}
function frozenPose(buf,f){
 const a=kernel.baseline(buf,384).split('|'),h=Math.sign(+a[1]*f[3]+ +a[2]*f[4]),d=-h*Number(a[3])
 return {why:a[0],h,d,hx:+a[1],hy:+a[2],eye:+a[4],tail:+a[5],side:+a[3],turn:a[9]=='null'?null:+a[9],route:!h?'REVIEW':!d?'HEAD_ONLY':'TURN'}
}
function recheck(f,z,old,p=[1,1,.28,.21]){
 const a=kernel.vote31(Float64Array.from(f),z?Float64Array.from(z):new Float64Array(176),old.h,old.d,old.why,...p).split('|')
 return {route:a[0],h:+a[1],d:+a[2],turn:a[3]==='null'?null:+a[3],sh:+a[4],sd:a[5]==='null'?null:+a[5],why:a[6],profile:a[7],parts:a[8].split(',').map(Number),input:z?.[0]?'pixels':'legacy'}
}
function largest(a,w,h){
 const ids=new Int32Array(a.length),todo=new Int32Array(a.length);let count=0,best=0,top=0,size=0;
 for(let i=0;i<a.length;i++){
  if(a[i]<130||ids[i])continue;
  let lo=0,hi=1;todo[0]=i;ids[i]=++count;
  while(lo<hi){let j=todo[lo++],x=j%w;
   for(let k=-w;k<=w;k+=w)for(let m=x>0?-1:0;m<=(x<w-1?1:0);m++){
    const v=j+k+m;if(v>=0&&v<a.length&&a[v]>=130&&!ids[v]){ids[v]=count;todo[hi++]=v}
   }
  }
  if(hi>size){size=hi;best=count}top+=hi
 }
 let l=w,t=h,r=0,b=0;
 for(let i=0;i<a.length;i++)if(ids[i]!==best||!best)a[i]=0;else{let x=i%w,y=Math.floor(i/w);l=Math.min(l,x);t=Math.min(t,y);r=Math.max(r,x);b=Math.max(b,y)}
 return {l,t,r,b,size,top,count}
}
function truthFrom(points,r){
 if(!points?.slice(0,3).every(a=>a?.[2]===2))return null
 const q=points.slice(0,3).map(([a,b])=>[a,b])
 const [[ax,ay],[bx,by],[cx,cy]]=q.map(([a,b])=>[a*r.workSize[0],b*r.workSize[1]])
 const dx=ax-bx,dy=ay-by,len=Math.hypot(dx,dy)
 if(len<Math.max(r.mask.cw,r.mask.ch)*.34||Math.abs(dx*(cy-by)-dy*(cx-bx))<.026*len*len)throw Error('头尾过近或背侧过于靠近中轴，请重标。')
 return q
}
const none=()=>Array(9).fill(null),limit=x=>Math.min(1,Math.max(x,0))
function projection(r){
 const f=r.f,v=r.r31,b=r.mask,s=376/Math.max(b.cw,b.ch)
 function uv(u,d=0){return [b.l+b.cw/2+(f[1]+u*f[3]-d*f[4]+.5-192)/s,b.t+b.ch/2+(f[2]+u*f[4]+d*f[3]+.5-192)/s]}
 const point=([x,y])=>[limit(x/r.w),limit(y/r.h),2]
 // Average the surface of the mid-body over a narrow band. Reject fine fin rays by the median.
 function surf(sign){
  let ds=[]
  for(let k=-6;k<=6;k++){
   let d=0,last=0;const off=k*.016*(f[6]-f[5])
   for(;d<190;d+=.7){let [x,y]=uv(off,sign*d)
    if(x<0||y<0||x>=r.w||y>=r.h)break
    if(r.alpha[Math.floor(y)*r.w+Math.floor(x)]>=130)last=d
    else if(d-last>4&&last)break
   }
   if(last)ds.push(last)
  }
  return ds.length>=5?point(uv(0,sign*ds.sort((a,b)=>a-b)[ds.length>>1])):null
 }
 r.ends=[point(uv(f[5],f[28])),point(uv(f[6],f[29]))]
 r.sides=[surf(-1),surf(1)]
 let p=none()
 if(v.h){p[0]=r.ends[+(v.h>0)];p[1]=r.ends[+(v.h<0)]}
 if(v.d)p[2]=r.sides[+(v.d>0)]
 for(let i=0;i<2;i++){let q=p[i];if(!q)continue;let [x,y]=q
  if((x*r.w<4&&(b.edgeMask&1))||((1-x)*r.w<4&&(b.edgeMask&2))||(y*r.h<4&&(b.edgeMask&4))||((1-y)*r.h<4&&(b.edgeMask&8)))p[i]=null
 }
 if(v.why==='CLIPPED_HEAD')p[1]=null
 if(v.why==='TIP_ATTACHMENT')p[0]=null
 return p
}
module.exports = {BASE, classify, candidate, frozenPose, recheck, largest, truthFrom, projection}
