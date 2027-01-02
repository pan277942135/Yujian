'use strict'
const $=s=>document.querySelector(s)
const decode=s=>Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')),c=>c.charCodeAt(0))
const encode=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'')
async function post(action,body){
 const r=await fetch('/auth/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-R323':'1'},body:JSON.stringify(body)})
 if(!r.ok)throw Error(r.status===409?'密钥数量已达上限或状态已变化。请重新登录后管理设备。':r.status===403?'验证未通过。请确认密钥或本次所有者审批，配对码只能使用一次。':'服务暂时不可用，请稍后重试。')
 return r.json()
}
async function credential(register){
 if(!window.PublicKeyCredential)throw Error('请用支持通行密钥的浏览器直接打开本页。')
 const publicKey=await post('options',{register})
 publicKey.challenge=decode(publicKey.challenge)
 if(register)publicKey.user.id=decode(publicKey.user.id)
 const c=await navigator.credentials[register?'create':'get']({publicKey})
 const response={}
 for(const field of ['clientDataJSON','attestationObject','authenticatorData','signature','userHandle'])if(c.response[field])response[field]=encode(c.response[field])
 const r=await post('finish',{id:c.id,type:c.type,rawId:encode(c.rawId),response})
 if(!r.registered && location.pathname==='/fishpose/'){
  const result=await fetch('/fishpose/open',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})
  if(!result.ok)throw Error('审核权限未开通或服务暂不可用，请稍后重试。')
  return location.replace('/legacy/fishpose/review')
 }
 if(!r.registered)return location.replace('/admin/')
 $('details').open=false
 $('section').hidden=true
 $('#notice').textContent='绑定成功。请使用新通行密钥登录。'
 $('#login').focus()
}
function bind(selector,fn,msg){
 $(selector).onclick=async()=>{
 const el=$(msg);el.textContent='请稍候…';$(selector).disabled=true
 try{await fn();if(el.textContent==='请稍候…')el.textContent=''}
 catch(e){el.textContent=e.name==='NotAllowedError'?'已取消或未找到可用密钥，请重试。':e.message}
 finally{$(selector).disabled=false}
 }
}
bind('#login',()=>credential(false),'#notice')
bind('#bind',()=>credential(true),'#result')
bind('#start',async()=>{
 const reset=$('#reset').checked
 if(reset&&!confirm('新密钥绑定成功时，所有旧密钥和会话将失效。继续吗？'))return
 $('output').textContent=(await post('pair',{action:reset?'reset':'add'})).code
 $('section').hidden=false
 $('#result').textContent=''
},'#notice')
$('#reset').onchange=()=>{$('section').hidden=true}
bind('#copy',async()=>{await navigator.clipboard.writeText($('output').textContent);$('#result').textContent='已复制。请到 Google Cloud 审批页保存。'},'#result')
