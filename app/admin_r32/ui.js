'use strict'
const $=s=>document.querySelector(s), root=$('#content'), form=$('form')
const menu={overview:'概览',users:'用户',catches:'鱼获',species:'鱼鉴',gaps:'图片核查'}
const names={users:'用户',catches:'有效鱼获',species:'在册鱼种',ready:'数据库就绪',active_slots:'生效槽位（含旧卡）',historical:'历史缺图清单',sampled_at:'采样时间',origin:'记录来源',nickname:'昵称',disabled:'已禁用',created_at:'创建时间',avatar:'头像',consent:'模型改进授权',user_id:'所属用户',species_id:'鱼种编号',species_name:'鱼种',length_cm:'长度 cm',weight_kg:'重量 kg',captured_at:'捕获时间',bside_status:'B 面状态',photo:'主图',bside:'B 面',name_cn:'中文名',reference:'对象指纹',active:'当前生效',refs:'引用数',state:'对象状态',version:'版本',asset_role:'槽位',status:'发布状态',visual_qa_result:'视觉审核',content_qa_result:'内容审核',id:'编号'}
const labels={COVER_HERO:'封面',HERO:'主视觉',IDENTIFICATION:'识别',ECO:'生态',GEAR:'装备',SKILL:'技巧'}
function el(parent,tag,text,attrs={}){
 const n=document.createElement(tag);n.textContent=text??'';Object.assign(n,attrs);parent.append(n);return n
}
const link=(p,t,url)=>el(p,'a',t,{href:'#'+url})
const date=d=>new Date(d).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})
const show=(k,v)=>v==null?'待核':typeof v==='boolean'?(v?'是':'否'):k.endsWith('_at')?date(v):String(v)
let me,seq=0
async function get(url){
 const r=await fetch('api/v1/'+url,{cache:'no-store'})
 if(!r.ok)throw Error(r.status===403?'无访问权限，请核对 Google 身份':'暂时无法加载，请检查服务或筛选条件')
 return r.json()
}
function image(p,kind,id){
 if(!me.media)return
 const btn=el(p,'button','查看图片')
 btn.onclick=()=>{btn.remove();const img=el(p,'img','',{alt:'预览'});img.onerror=()=>img.replaceWith('缺图或无权限');img.src='api/v1/media/'+kind+'/'+encodeURIComponent(id)}
}
function cards(row,slot=false){
 const grid=el(root,'div','',{className:'grid'})
 for(const [k,v] of Object.entries(row)){
 const a=el(grid,'article',labels[k]||names[k]||k)
 el(a,'div',slot?(v?(String(v).startsWith("c")?"旧卡 #"+v.slice(1):"#"+v):'缺少有效绑定'):show(k,v))
 if(slot&&v)image(a,'asset',v)
 }
}
function table(rows,type){
 if(!rows.length){el(root,'p','暂无记录');return}
 const t=el(el(root,'div','',{className:'scroll',tabIndex:0}),'table'),head=el(t,'tr')
 const cols=Object.keys(rows[0]);if(type!=='gaps')el(head,'th','操作')
 cols.forEach(k=>el(head,'th',names[k]||k))
 for(const row of rows){
 const tr=el(t,'tr')
 if(type==='versions')image(el(tr,'td'),'asset',row.id)
 else if(type!=='gaps')link(el(tr,'td'),'详情',type+'/'+encodeURIComponent(row.id))
 for(const k of cols)el(tr,'td',show(k,row[k]))
 }
}
function filters(type,q){
 const fields={users:{q:'昵称',status:'账号状态'},catches:{user_id:'用户编号',species_id:'鱼种编号',from:'起始日期',to:'结束日期'}}[type]
 if(!fields)return
 for(const [name,label] of Object.entries(fields)){
 const n=el(form,name==='status'?'select':'input','',{name,placeholder:label,title:label})
 n.setAttribute('aria-label',label)
 if(name==='status')for(const [value,t] of [['','全部状态'],['enabled','正常'],['disabled','已禁用']])el(n,'option',t,{value})
 if(['from','to'].includes(name))n.type='date'
 n.value=q.get(name)||''
 }
 el(form,'button','查询')
 form.onsubmit=e=>{e.preventDefault();const p=new URLSearchParams();for(const [k,v] of new FormData(form))if(v)p.set(k,v);location.hash=type+'?'+p}
}
async function render(){
 const current=++seq
 const [path,search]=(location.hash.slice(1)||'overview').split('?'),[type,id]=path.split('/'),q=new URLSearchParams(search)
 if(!Object.hasOwn(menu,type)||!/^\w+(\/[\w.-]+)?$/.test(path)||id==='..'||id==='.')return location.replace('#overview')
 $('nav').replaceChildren();form.replaceChildren();root.textContent='加载中…'
 for(const [k,t] of Object.entries(menu))if(link($('nav'),t,k)&&k===type)$('nav').lastChild.setAttribute('aria-current','page')
 $('h1').textContent=menu[type]+(id?'详情':'')
 filters(type,q)
 try{
 const [identity,data]=await Promise.all([get('me'),get(path+'?'+q)])
 if(seq!==current)return
 me=identity;$('#account').textContent=me.account;$('#rev').textContent=me.revision
 $('#clock').textContent='北京时间 · '+date(Date.now());root.replaceChildren()
 if(type==='overview'){cards(data);el(root,'p','生效槽位按版本绑定及旧卡回退统计。实际可读性请查看图片核查。')}
 else if(id){
 el(root,'button','返回列表').onclick=()=>{if(history.state?.prior)history.back();else location.hash=type}
 const {versions,slots,...row}=data;cards(row)
 if(type==='users')link(root,'关联鱼获','catches?user_id='+encodeURIComponent(id))
 for(const [k,kind] of [['avatar','avatar'],['photo','catch'],['bside','bside']])if(row[k]){el(root,'h3',names[k]);image(root,kind,id)}
 if(slots){cards(slots,true);table(versions,'versions')}
 }else{
 table(data.items,type)
 const offset=Number(q.get('cursor')||0)
 if(offset){q.set('cursor',Math.max(0,offset-20));link(root,'上一页',type+'?'+q)}
 if(data.next!=null){q.set('cursor',data.next);link(root,'下一页',type+'?'+q)}
 }
 scrollTo(0,history.state?.scroll||0)
 }catch(e){if(seq===current){root.textContent=e.message+' ';el(root,'button','重试').onclick=render}}
}
document.addEventListener('click',e=>{if(e.target.tagName==='A')history.replaceState({...history.state,scroll:scrollY},'')})
window.onhashchange=e=>{if(!history.state)history.replaceState({prior:true},'');render()}
window.onpagehide=()=>{root.replaceChildren();$('#account').textContent=''}
window.onpageshow=e=>{if(e.persisted)location.reload()}
$('#logout').onclick=async()=>{
 ++seq;window.onhashchange=null;document.body.textContent='已清除页面，正在退出…'
 try{const r=await fetch('logout',{method:'POST',headers:{'X-R32-Action':'logout'}});if(!r.ok)throw Error()
 document.body.textContent='已退出预览。Google 会话仍有效。'}catch{document.body.textContent='请关闭本机代理并关闭页面。'}
}
render()
