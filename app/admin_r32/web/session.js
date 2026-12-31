'use strict'
;(()=>{
const header=document.querySelector('header')
const logout=document.getElementById('logout')
const dialog=document.createElement('dialog')
document.body.append(dialog)
const channel=window.BroadcastChannel?new BroadcastChannel('r323'):null
let deadline=0,expired=false
function lock(){
 if(expired)return
 expired=true;document.body.replaceChildren();location.replace('/')
}
if(channel)channel.onmessage=lock
async function end(action,body={}){
 const r=await fetch('/auth/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-R323':'1'},body:JSON.stringify(body)})
 if(!r.ok)throw Error()
 channel?.postMessage('end');lock()
}
async function check(){
 const r=await fetch('/auth/session',{cache:'no-store'})
 if(!r.ok)return lock()
 const s=await r.json();deadline=Date.now()+s.remaining*1000
 return s
}
function button(text,handler){
 const b=document.createElement('button');b.textContent=text;b.onclick=handler;return b
}
logout.addEventListener('click',async e=>{
 e.stopImmediatePropagation()
 try{await end('logout')}catch{alert('退出未完成，请重试。')}
},true)
header.insertBefore(button('设备与会话',async()=>{
 const s=await check()
 if(!s)return
 dialog.replaceChildren()
 const h=document.createElement('h2');h.textContent='通行密钥与会话';dialog.append(h)
 for(const d of s.devices){
 const row=document.createElement('p')
 row.textContent=new Date(d.created*1000).toLocaleString('zh-CN')+' · '+d.key.slice(0,6)+' '
 if(d.current)row.append('本次登录')
 else row.append(button('移除此密钥',()=>revoke(d.key)))
 dialog.append(row)
 }
 const hint=document.createElement('p')
 hint.textContent='空闲 15 分钟或登录满 8 小时自动退出。添加设备请在新设备打开登录页。'
 dialog.append(hint,button('退出所有会话',()=>revoke('all')),button('关闭',()=>dialog.close()))
 dialog.showModal()
}),logout)
async function revoke(key){
 if(!confirm('此操作将结束所有会话，是否继续？'))return
 try{await end('revoke',{key})}catch{alert('操作未完成，请刷新后重试。')}
}
function refresh(){check().catch(lock)}
refresh()
setInterval(refresh,60000)
setInterval(()=>{if(deadline&&Date.now()>=deadline)refresh()},2000)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()})
window.addEventListener('pageshow',e=>{if(e.persisted)lock()})
})()
