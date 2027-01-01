'use strict';
// D1: confirmed instance only. No automatic detector, scored boxes or network models.
let segmenter, currentId='',rgb, width,height,assets;
const msg=(phase)=>postMessage({phase});
async function run(o){
 const start=performance.now();if(!assets){assets={};for(const [k,v] of Object.entries(o.assets))assets[k]=URL.createObjectURL(v)}
 let boxes=o.boxes||[],errorDet='',dt=0,et=0,st=0;
 if(o.im){
  rgb=o.im;width=rgb.width;height=rgb.height;currentId='';
  if(o.manual!==true)throw Error('MANUAL_BOX_REQUIRED')
 }
 const sel=o.sel,strokes=o.strokes;
 if(!boxes[sel] || !strokes?.length)throw Error('MISSING_PROMPT');
 if(!segmenter){
  msg('seg-load');
  importScripts(assets.mpjs);
  const wasm={wasmLoaderPath:assets.loader,wasmBinaryPath:assets.mpbin};
  const buf=new Uint8Array(await(await fetch(assets.model)).arrayBuffer());
  segmenter=await self.Vision.InteractiveSegmenter.createFromOptions(wasm,{baseOptions:{modelAssetBuffer:buf,delegate:'CPU'}});
 }
 if(o.id!==currentId){msg('encode');let a=performance.now();segmenter.setImage(rgb);et=performance.now()-a;currentId=o.id}
 msg('segment');let a=performance.now();
 const out=segmenter.segment(strokes),p=out.getAsFloat32Array();
 const mask=new Uint8Array(p.length);let max=-10,min=10,c=0;
 for(let i=0;i<p.length;i++){max=Math.max(max,p[i]);min=Math.min(min,p[i]);if(p[i]>.5)c++;mask[i]=Math.round(Math.max(0,Math.min(1,p[i]))*255)}
 st=performance.now()-a;
 if(!Number.isFinite(min)||!Number.isFinite(max))throw Error('NONFINITE_MASK');
 const data={kind:'mask',mask,w:out.width,h:out.height,boxes,sel,strokes,stats:{min,max,c},dt,et,st,total:performance.now()-start,errorDet};out.close();return data;
}
onmessage=async e=>{try{const data=await run(e.data);postMessage(data,data.mask?[data.mask.buffer]:[])}catch(err){postMessage({kind:'err'})}};
