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
 try {
  if (!(p instanceof Float32Array) || p.length !== out.width*out.height ||
      p.length>4194304) throw Error('BAD_CHANNELS');
  const mask=new Uint8Array(4*p.length),view=new DataView(mask.buffer);
  for(let i=0;i<p.length;i++) view.setFloat32(i*4,p[i],true);
  return {kind:'mask',mask,w:out.width,h:out.height,sel,et,st:performance.now()-a};
 } finally { out.close(); }
}
onmessage=async e=>{try{const data=await run(e.data);postMessage(data,data.mask?[data.mask.buffer]:[])}catch(err){postMessage({kind:'err'})}};
