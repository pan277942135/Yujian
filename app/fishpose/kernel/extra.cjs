// Optional D1 candidate layer, separate from the frozen three-point reference.
// Every output is a suggestion only. The host must also verify ownership, ROI and mask quality.
function extras(r) {
 const {r31:v,f,z,w,h,mask:b,alpha}=r, out=Array(9).fill(null)
 if(!v||!f||f[0]!==0||z?.[0]!==1||v.route!=='TURN'||!v.h||!v.d||!alpha||!b||b.edgeMask||
    ['TIP_ATTACHMENT','CLIPPED_HEAD','CLIPPED_REVIEW'].includes(v.why)||r.hazard||!r.instanceVerified)return out
 const scale=Math.max(b.cw,b.ch)/376
 function put(i,x,y,kind){
  if(!(x>=0&&x<w&&y>=0&&y<h&&alpha[Math.floor(y)*w+Math.floor(x)]>=130))return
  out[i]={xy:[x/w,y/h],source:kind,status:'suggested'}
 }
 function point(i,x,y,kind){put(i,b.l+b.cw/2+(x+.5-192)*scale,b.t+b.ch/2+(y+.5-192)*scale,kind)}
 const side=v.h>0?1:0,j=6+21*side,k=14+3*side,t=6+21*(1-side),L=f[6]-f[5]
 if(!(L>0&&f[7]>0))return out
 const x=z[j+7],y=z[j+8],u=Math.abs((x-f[1])*f[3]+(y-f[2])*f[4]-f[5+side])/L
 if(z[j+6]>.4 && u>.025 && u<.265 && Math.hypot(f[k]-x,f[k+1]-y)<.13*f[7] && f[12+side]>.25)
  point(3,x,y,'eye_consensus')
 const idx=z[t+1],at=48+4*idx
 if(z[t]>.2&&Number.isInteger(idx)&&idx>=0&&idx<32&&Math.hypot(z[at+2],z[at+3])>0)
  point(6,z[at],z[at+1],'peduncle_section')
 const q=r.sides?.[v.d>0?0:1]
 if(q)put(8,q[0]*w,q[1]*h,'opposite_contour')
 return out
}
if(typeof module!=='undefined')module.exports=extras
