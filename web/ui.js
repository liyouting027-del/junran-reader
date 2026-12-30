'use strict'
const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)]
const esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))
const btn=(a,s,v='',c='',dis=false)=>`<button data-do="${a}" data-v="${esc(v)}" class="${c}" ${dis?'disabled':''}>${esc(s)}</button>`
const input=(id,value='',placeholder='',type='text')=>`<input type="${type}" id="${id}" value="${esc(value)}" placeholder="${esc(placeholder)}">`
const opt=(arr,val)=>arr.map(([a,s])=>`<option value="${a}" ${a==val?'selected':''}>${s}</option>`).join('')
const kinds=[['text','正文'],['map','图中文字'],['table','表格']],states=['待校对','已初校','已确认']
let books=[],book,page=1,mode='read',view='pair',zoom=100,selected='',english=false,notes=true,labels=false,preview=false,filter='',draw='',drag,tm,ai={},results,ids,review
const cur=()=>book.pages[page-1],blocks=()=>book.pages.flatMap(p=>p.blocks),block=id=>blocks().find(b=>b.id===id)
const url=path=>`/${path}?book=${book?.id}&p=${page}`
async function api(path,data,raw=false){
 let r=await fetch(path,data?{method:'POST',headers:{'X-Reader':'1'},body:raw?data:JSON.stringify({rev:book?.rev,...data})}:{})
 if(!r.ok)throw Error('本机服务未响应')
 const x=await r.json();if(x.error)throw Error(x.error);return x
}
function toast(msg){clearTimeout(tm);$('#toast').textContent=msg;tm=setTimeout(()=>$('#toast').textContent='',4400)}
function fail(e){if($('#dialog').open)$('#err').textContent=e.message;else toast(e.message)}
function modal(title,body){
 $('#modal').innerHTML=`<div class="head"><h2>${esc(title)}</h2>${btn('close','关闭 ×')}</div>${body}<div id="err" class="error" role="alert"></div>`
 if(!$('#dialog').open)$('#dialog').showModal()
 $('#dialog').scrollTop=0
}
function closeModal(){$('#dialog').close()}
async function init(key){
 books=await api('/books')
 if(!books.length){
 $('#bar').innerHTML='<span class="muted">本机资料库</span>'
 $('main').className='focus wide'
 $('#reader').innerHTML=`<article class="welcome"><div class="kicker">俊然阅读器</div><h1>导入第一份 PDF</h1><p>本机识别文字，保留原图。可以先阅读，也可以连接模型进行翻译和复核。</p><div class="row">${btn('import','＋ 导入 PDF','','primary')}${btn('settings','模型设置','','on')}</div></article>`
 return
 }
 key=key||localStorage.last
 if(!books.some(i=>i.id===key))key=books[0].id
 book=await api('/book?book='+key);localStorage.last=key
 $('#bookName').textContent=book.name
 document.title=book.name+' · 俊然阅读器'
 page=Math.min(book.pages.length,+localStorage[key]||1);mode='read';view='pair';selected='';preview=false;zoom=100
 document.documentElement.style.setProperty('--fs',(localStorage.fs||19)+'px')
 document.documentElement.style.setProperty('--lh',localStorage.lh||1.95)
 closeModal();render()
 $('#reader').scrollTop=+localStorage[key+'-scroll']||0
}
async function library(){
 books=await api('/books')
 modal('我的资料库',books.map(b=>btn('open',b.name,b.id,'list')).join('')+`<div class="row">${btn('import','＋ 导入 PDF','','primary')+btn('settings','模型设置')}<small>仅在本机处理 · 同一文件会打开已有进度</small></div>`)
}
$('#upload').onchange=async e=>{
 const f=e.target.files[0];if(!f)return
 e.target.value=''
 try{
 modal('正在导入','<p id="progress">读取 PDF…</p>')
 const {job}=await api('/import?name='+encodeURIComponent(f.name.replace(/\.pdf$/i,'')),f,true)
 for(;;){
 await new Promise(r=>setTimeout(r,700))
 const state=await api('/job?job='+job)
 if(state.id){
   await init(state.id)
   const missing=book.pages.filter(p=>p.ocrWarning)
   if(missing.length)toast('已导入 '+book.pages.length+' 页，其中 '+missing.length+' 页待识别。')
   break
 }
 if($('#progress'))$('#progress').textContent=state.message
 }
 }catch(e){
 modal('PDF 导入未完成','<p></p><div class="row">'+btn('import','重新选择 PDF','','primary')+'</div>')
 $('#modal p').textContent=e.message
 }
}
function toolbar(){
 const p=cur(),last=book.pages.length
 $$('nav button').forEach(b=>b.classList.toggle('on',b.dataset.do===mode))
 $('#bar').innerHTML=`<div class="row">${btn('toc','☰ 目录')}${btn('prev','←','','',page===1)}<select id="jump" aria-label="页码">${opt(book.pages.map(k=>[k.n,k.n+' / '+last]),page)}</select>${btn('next','→','','',page===last)}<small class="optional">原书 ${esc(p.folio)}</small></div>
 <div class="row">${view!=='focus'?btn('zoom','−',-25,'',zoom<=75)+btn('reset',zoom+'%')+btn('zoom','＋',25,'',zoom>=350)+btn('preview',preview?'看原件':'看复原', '',preview?'on':''):''}
 <select id="view" aria-label="阅读模式">${opt([['pair','原译对照'],['focus','专注阅读'],['original','仅看书页']],view)}</select>
 ${p.partner?btn('spread','跨页'):''}${btn('english','双语','',english?'on':'')}${mode==='proof'?btn('add','框选','',draw?'on':'')+btn('ai','翻译 / 复核','','primary'):btn('hints','注释','',notes?'on':'')}</div>`
 $('#jump').onchange=e=>go(+e.target.value)
 $('#view').onchange=e=>{view=e.target.value;render(true)}
}
function render(keep=false){
 const s=$('#reader').scrollTop,ascroll=$('#toc').scrollTop
 $('main').classList.toggle('focus',view==='focus');$('main').classList.toggle('original',view==='original')
 toolbar()
 $('#toc').innerHTML=`<div class="tocHead">篇目　·　${book.pages.length} 页</div>`+book.pages.map(p=>`<button data-do="go" data-v="${p.n}" class="${p.n===page?'on':''}"><img alt="" loading="lazy" src="/thumb?book=${book.id}&p=${p.n}"><span>${esc(p.title)}<small>${String(p.n).padStart(2,'0')}　${esc(p.folio)}${p.blocks.some(b=>b.star)?' ★':''}</small></span></button>`).join('')
 $('#toc').scrollTop=ascroll
 const toc=$('#toc'),curBtn=$('#toc .on');if(curBtn){let t=curBtn.offsetTop-toc.offsetTop;if(t<toc.scrollTop||t+curBtn.offsetHeight>toc.scrollTop+toc.clientHeight)toc.scrollTop=Math.max(0,t-80)}
 paint();reader()
 $('#reader').scrollTop=keep?s:0
 if(!keep)$('#fac').scrollTo(0,0)
}
function paint(){
 const p=cur(),paper=$('#paper')
 paper.style.width=zoom+'%';paper.style.aspectRatio=p.width+'/'+p.height
 paper.classList.toggle('draw',!!draw)
 paper.innerHTML=`<img alt="第 ${page} 页" draggable="false" src="${url(preview?'preview':'page')}&original=${+!!p.original}&rev=${book.rev}&labels=${+labels}">`+p.blocks.map(b=>{
 let [x,y,r,d]=b.box
 return `<button aria-label="定位 ${esc(b.title||b.id)}" data-do="hit" data-v="${b.id}" class="hit ${selected==b.id?'sel':''}" style="left:${x*100}%;top:${y*100}%;width:${(r-x)*100}%;height:${(d-y)*100}%"></button>`
 }).join('')
}
function highlighted(text,b){
 const possible=book.terms.map((t,i)=>({...t,i})).filter(t=>t.zh&&text.includes(t.zh)&&b.src.toLowerCase().includes(t.src.toLowerCase())).sort((a,b)=>b.zh.length-a.zh.length)
 if(!possible.length)return esc(text)
 let s='',at=0
 while(at<text.length){
 const t=possible.find(t=>text.startsWith(t.zh,at))
 if(t){s+=`<mark tabindex="0" role="button" data-do="term" data-v="${t.i}" title="${esc(t.src)}">${esc(t.zh)}</mark>`;at+=t.zh.length}
 else s+=esc(text[at++])
 }
 return s
}
function card(b){
 let proof=mode==='proof', warn=b.alerts.concat(b.issue||[]).filter(Boolean)
 let name=b.title||kinds.find(i=>i[0]==b.kind)?.[1],k=b.id
 if(!proof&&!english&&(b.kind!=='text'||['title','sub'].includes(b.style))&&b.zh){
 const heading=['title','sub'].includes(b.style)
 return `<div class="block compact ${selected===k?'selected':''}" id="${k}" data-id="${k}"><div class="head"><div>${heading?'':'<small>'+esc(b.src)+'</small>'}<p class="zh">${highlighted(b.zh,b)}</p></div><div class="row">${btn('star',b.star?'★':'☆',k,'mini')}${btn('edit','校订',k,'mini')}${btn('note','笔记',k,'mini')}</div></div>${b.note?'<div class="note">'+esc(b.note)+'</div>':''}${b.hint&&notes?'<div class="hint">'+esc(b.hint)+'</div>':''}</div>`
 }
 const display=(!proof&&b.title&&b.zh.startsWith(b.title+'　'))?b.zh.slice(b.title.length+1):b.zh
 return `<div class="block ${selected===k?'selected':''}" id="${k}" data-id="${k}">
 <div class="head"><strong>${esc(name)}</strong><div class="row">${btn('star',b.star?'★':'☆',k,'mini')}${btn('edit','校订',k,'mini')}</div></div>
 ${proof||english||!b.zh?`<p class="source" lang="en">${esc(b.src)}</p>`:''}
 <p class="zh">${highlighted(display||'〔待译〕',b)}</p>
 ${notes&&b.hint?`<div class="hint">译注　${esc(b.hint)}</div>`:''}
 ${b.note?`<div class="note">笔记　${esc(b.note)}</div>`:''}
 ${proof&&warn.length?`<div class="warn">${esc(warn.join(' · '))}</div>`:''}
 <div class="foot"><span>${k}　${states[b.status]}${warn.length&&!b.status?' · 待核':''}</span><div>${btn('locate','定位原页',k)}${btn('note','写笔记',k)}${proof?btn('single','AI 译校',k):''}</div></div></div>`
}
function reader(){
 const p=cur(),el=$('#reader'),proof=mode==='proof'
 if(mode==='terms'||mode==='notes'){
 el.innerHTML=`<article><div class="kicker">全书索引</div><h1>${mode==='terms'?'专名与术语':'书签与笔记'}</h1>${mode==='terms'?btn('term','＋ 新增专名','','primary')+btn('pending','待确认','','mini'):''}${input('find','','搜索原词、译名或笔记')}<div id="matches"></div></article>`
 $('#find').oninput=()=>matches($('#find').value);matches('');return
 }
 let arr=p.blocks.filter(b=>proof?(filter==='pending'?b.status!==2:filter==='alert'?b.alerts.length||b.issue:!filter||b.kind===filter):b.style!=='head')
 el.innerHTML=`<article><div class="kicker">${p.folio==='附图'?'附图':'原书 '+esc(p.folio)}　/　${proof?'逐段译校':'中文译读'}</div><h1>${esc(p.title)}</h1>
 ${proof?`<div class="row"><select id="filter" aria-label="校对筛选">${opt([['','全部内容'],...kinds,['pending','未确认'],['alert','有提示']],filter)}</select>${btn('ocr','识别底稿')}${btn('classify','整页分类')}${btn('pendingBlock','下一待核')}${p.removed?.length?btn('recover','恢复移除'):''}<small>已确认 ${p.blocks.filter(b=>b.status===2).length} / ${p.blocks.length}</small></div>`:notes&&p.guide?`<div class="guide">${esc(p.guide)}<div class="row">${p.links.map(n=>btn('go','↗ '+book.pages[n-1].title,n)).join('')}</div></div>`:''}
 ${p.ocrWarning?`<div class="warn">已保留第 ${page} 页原图。文字识别待完成。<br>${esc(p.ocrWarning)}<div class="row">${btn('retryOCR','重新识别本页','','on')}<small>也可在译校中框选补录</small></div></div>`:''}
 ${arr.map(card).join('')||'<p class="empty">没有匹配的译段。可在译校中框选区域补录。</p>'}
 <div class="row end">${btn('prev','← 上一页','','',page===1)}${btn('next','下一页 →','','primary',page===book.pages.length)}</div></article>`
 if($('#filter'))$('#filter').onchange=e=>{filter=e.target.value;reader()}
}
function spread(){
 const p=cur(),start=p.partner?Math.min(p.partner,page):page
 const imgs=[start,start+1].map(n=>`<img alt="第 ${n} 页" src="${url(preview?'preview':'page').replace('&p='+page,'&p='+n)}&rev=${book.rev}&original=${+!!book.pages[n-1].original}">`).join('')
 modal('跨页阅读',`<div class="row">${btn('spreadSize','适合窗口','100')}${btn('spreadSize','放大 1.5 倍','150')}${btn('spreadSize','放大 2 倍','200')}<small>横向滚动对照左右栏</small></div><div class="spread"><div id="strip">${imgs}</div></div>`)
}
function go(n,id=''){
 if(!book.pages[n-1])return
 closeModal();page=n;localStorage[book.id]=n;localStorage[book.id+'-scroll']=0
 $('main').classList.remove('show');selected=id;filter='';draw=''
 if(mode==='terms'||mode==='notes')mode='read'
 if(id&&block(id)?.style==='head')mode='proof'
 if(id&&view==='original')view='pair'
 render();if(id)locate(id,true)
}
function locate(id,scroll=false){
 selected=id
 $$('.hit').forEach(e=>e.classList.toggle('sel',e.dataset.v===id))
 $$('.block').forEach(e=>e.classList.toggle('selected',e.id===id))
 if(view!=='focus')$('.hit.sel')?.scrollIntoView({block:'nearest',inline:'center'})
 if(scroll)$('#'+id)?.scrollIntoView({block:'start'})
}
function snippet(b,q){
 const found=[b.note,b.zh,b.src,b.title].find(s=>s&&s.toLowerCase().includes(q))||b.zh||b.src
 const i=Math.max(0,found.toLowerCase().indexOf(q)-24)
 return (i?'…':'')+found.slice(i,i+100)
}
function matches(q,pending=false){
 q=q.trim().toLowerCase()
 const rows=mode==='terms'&&!$('#dialog').open?book.terms.map((t,i)=>[t,i]).filter(([t])=>(!pending||!t.confirmed)&&[t.src,t.zh,t.desc].join(' ').toLowerCase().includes(q)).map(([t,i])=>`<button class="list" data-do="term" data-v="${i}"><strong>${esc(t.src)}<span>${esc(t.zh||'待译')}</span></strong><small>${t.confirmed?'已确认':'待核'}　${esc(t.desc)}</small></button>`):book.pages.flatMap(p=>p.blocks.filter(b=>(mode!=='notes'||$('#dialog').open||b.note||b.star)&&[b.title,b.src,b.zh,b.note].join(' ').toLowerCase().includes(q)).map(b=>`<button class="list" data-do="jumpTo" data-v="${b.id}"><strong>${b.star?'★ ':''}${esc(p.title)} · ${b.id}</strong>${esc(snippet(b,q))}</button>`))
 $($('#dialog').open?'#searchResults':'#matches').innerHTML=`<small>${rows.length} 条记录</small>`+rows.slice(0,300).join('')
}
function term(i){
 const t=book.terms[i]||{}
 const refs=t.src?blocks().filter(b=>b.src.toLowerCase().includes(t.src.toLowerCase())):[]
 modal('专名核对',`<label>原文拼法</label>${input('termSrc',t.src)}<label>统一译名</label>${input('termZh',t.zh)}<label>释义 / 依据</label><textarea id="desc">${esc(t.desc)}</textarea><label><input type="checkbox" id="confirmed" ${t.confirmed?'checked':''}> 已核定此译名</label><div class="row">${btn('saveTerm','保存词条',i,'primary')}<small>确认后标记译名不一致处，保留原译文。</small></div><br><h3>出现位置 · ${refs.length} 段</h3>${refs.map(b=>btn('jumpTo',b.id+'　'+(b.zh||b.src).slice(0,32),b.id,'list')).join('')}`)
}
async function change(path,d){
 book=await api(url(path),d);closeModal();render(true);toast('已保存到本机')
}
function edit(id,justNote=false){
 const b=block(id)
 modal(justNote?'阅读笔记':'校订 · '+id,`${justNote?`<p class="hint">${esc(b.zh||b.src)}</p>`:`<div class="row"><select id="kind">${opt(kinds,b.kind)}</select><select id="style">${opt([['body','段落'],['row','短行'],['label','图表标签'],['title','标题'],['sub','副题'],['head','页眉']],b.style)}</select>${btn('rebox','重画位置',id)}</div>
 <div class="row">${btn('split','拆分此段',id,'mini')}${btn('merge','合并下段',id,'mini')}${btn('hide','移出译稿',id,'mini')}</div><label>原文转录</label><textarea id="src" rows="5">${esc(b.src)}</textarea><label>中文译文</label><textarea id="zh" rows="6">${esc(b.zh)}</textarea>
 ${b.issue||b.alerts.length?`<div class="warn">${esc([b.issue,...b.alerts].filter(Boolean).join(' · '))}</div>`:''}`}
 <label>个人笔记</label><textarea id="note" rows="3">${esc(b.note)}</textarea>
 <div class="row">${justNote?'':`<select id="status">${opt(states.map((s,i)=>[i,s]),b.status)}</select>`}${btn('save','保存',id,'primary')}${b.history.length?btn('undo','撤销上次修改',id):''}</div>`)
 if(!justNote)for(const k of ['#zh','#src'])$(k).oninput=()=>$('#status').value=0
}
const deep='https://api.deepseek.com'
const defaults={service:'deepseek',url:deep,model:'deepseek-flash',key:''}
try{
 const stored=JSON.parse(localStorage.getItem('junran-ai')||'{}')
 ai={...defaults,...stored,key:'',useSaved:false}
}catch{ai={...defaults}}
function settingsForm(){
 return `<div class="settings">
 <label for="service">服务商</label><select id="service" class="full">${opt([['deepseek','DeepSeek 官方'],['custom','自定义 · OpenAI 兼容接口']],ai.service)}</select>
 <label for="endpoint">API 地址</label>${input('endpoint',ai.url,'https://服务地址/v1')}
 <small id="addressHint"></small>
 <label for="key">API Key</label><input id="key" type="password" spellcheck="false" autocomplete="off" placeholder="输入密钥，本机无鉴权接口可留空">
 <div class="vaultRow"><label><input id="rememberKey" type="checkbox"> 记住 API Key</label><button class="mini" data-do="forgetKey" id="forgetKey" hidden>删除已存密钥</button></div>
 <small id="keyInfo" role="status">仅在当前页面使用，刷新后清空。</small>
 <label for="model">模型名称</label><div class="modelRow">${input('model',ai.model,'服务商提供的模型 ID')}${btn('models','获取模型','','on')}</div>
 <datalist id="suggestions"></datalist><div id="modelList" class="row"></div>

 <div class="row">${btn('probe','测试连接','','on')}${btn('storeAI','应用设置','','primary')}${btn('clearAI','清除设置')}</div>
 <p class="muted" id="testResult" role="status">测试会发送一句简短消息，可能产生少量费用。不会发送文档。</p></div>`
}
function credentialTarget(){
 const service=$('#service').value
 const url=$('#endpoint').value.trim().replace(/\/+$/,'')
 return {service,url}
}
function vault(action,opts){return api('/credentials',{action,opts})}
function showKeyState(saved){
 const box=$('#rememberKey'),key=$('#key')
 box.dataset.saved=saved?'yes':'no'
 box.checked=saved
 $('#forgetKey').hidden=!saved
 key.placeholder=saved?'已保存 · 留空即可使用，输入新值可替换':'输入密钥，本机无鉴权接口可留空'
 describeKey()
}
function describeKey(){
 const box=$('#rememberKey'),saved=box.dataset.saved==='yes'
 const text=box.checked
 ? (saved?($('#key').value.trim()?'应用设置时将替换此接口的已存密钥。':'本机已保存，重新打开可直接使用。'):'应用设置后保存在本机系统凭据库，仅用于当前接口。')
 : (saved?'应用设置后将删除此接口的已存密钥。若要临时使用，请重新输入。':'仅在当前页面使用，刷新后清空。')
 $('#keyInfo').textContent=text
}
let pendingVault=Promise.resolve()
function lookupKey(){
 const box=$('#rememberKey'),target=credentialTarget()
 const valid=()=>box.isConnected&&target.service===$('#service').value&&target.url===credentialTarget().url
 showKeyState(false)
 if(!target.url)return pendingVault=Promise.resolve()
 const key=$('#key')
 const previous=box.checked
 pendingVault=vault('status',target).then(data=>{
   if(!valid())return
   const changed=box.checked!==previous
   showKeyState(data.saved)
   if(changed)box.checked=true
   describeKey()
   if(data.saved&&$('#modelOptions')&&ai.service===target.service&&ai.url===target.url&&!key.value)ai.useSaved=true
 }).catch(()=>{
   if(valid())$('#keyInfo').textContent='未能查询系统凭据库。可直接输入密钥临时使用。'
 })
 return pendingVault
}
function setupForm(){
 const service=$('#service'),endpoint=$('#endpoint'),model=$('#model'),key=$('#key')
 key.value=ai.key
 model.setAttribute('list','suggestions')
 const reset=()=>{$('#testResult').textContent='';$('#err').textContent=''}
 const sync=()=>{
 const preset=service.value==='deepseek'
 endpoint.readOnly=preset
 if(preset)endpoint.value=deep
 $('#addressHint').textContent=preset?'官方地址已填好，输入密钥即可使用。':'可填基础地址（含版本路径）或完整的 /chat/completions 地址。支持 localhost 和 127.0.0.1。'
 $('#suggestions').innerHTML=preset?'<option value="deepseek-flash"></option><option value="deepseek-v4-pro"></option>':''
 $('#modelList').replaceChildren()
 }
 service.onchange=()=>{
 key.value='';endpoint.value='';model.value=service.value==='deepseek'?'deepseek-flash':''
 sync();reset();lookupKey()
 }
 endpoint.oninput=()=>{key.value='';reset();sync();showKeyState(false)}
 endpoint.onchange=lookupKey
 key.oninput=()=>{reset();describeKey()}
 $('#rememberKey').onchange=describeKey
 model.oninput=reset
 sync();lookupKey()
}
function config(requireModel=true){
 const opts={...credentialTarget(),model:$('#model').value.trim(),key:$('#key').value.trim()}
 opts.useSaved=!opts.key&&$('#rememberKey').checked&&$('#rememberKey').dataset.saved==='yes' 
 let u
 try{u=new URL(opts.url)}catch{throw Error('请填写完整的接口地址。')}
 if(u.username||u.password||u.search||u.hash||!(u.protocol==='https:'||u.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(u.hostname)))throw Error('仅支持 HTTPS 和本机 HTTP 地址。密钥请单独填写。')
 if(requireModel&&!opts.model)throw Error('请输入模型名称。')
 if(opts.service==='deepseek'&&!opts.key&&!opts.useSaved)throw Error('请输入 DeepSeek API Key。')
 return opts
}
function remember(opts){
 ai=opts
 localStorage.setItem('junran-ai',JSON.stringify({service:ai.service,url:ai.url,model:ai.model}))
}
async function forgetKey(){
 const target=credentialTarget(),box=$('#rememberKey')
 if(!confirm('从本机系统凭据库删除此接口的 API Key？其他接口不受影响。'))return false
 await vault('delete',target)
 if(ai.service===target.service&&ai.url===target.url){ai.key='';ai.useSaved=false}
 if(box.isConnected&&credentialTarget().url===target.url&&credentialTarget().service===target.service){
   $('#key').value='';showKeyState(false)
   $('#err').textContent=''
   $('#testResult').textContent='已删除本机保存的密钥。'
 }
 return true
}
async function applySettings(sending=false){
 await pendingVault
 const box=$('#rememberKey'),saved=box.dataset.saved==='yes'
 const remove=saved&&!box.checked
 if(remove&&sending)throw Error('请先点「应用设置」确认移除已保存的密钥。')
 if(remove&&!$('#key').value.trim()){
   if(!await forgetKey())return false
   remember({...credentialTarget(),model:$('#model').value.trim(),key:'',useSaved:false})
   return true
 }
 const opts=config()
 if(remove){
   if(!await forgetKey())return false
   $('#key').value=opts.key
 }else if(box.checked&&!opts.useSaved){
   if(!opts.key)throw Error('请先输入要保存的密钥。')
   if(saved&&!confirm('用新输入的密钥替换此接口已保存的密钥？'))return false
   await vault('save',opts)
   opts.key='';opts.useSaved=true
   if(box.isConnected){$('#key').value='';showKeyState(true)}
 }
 remember(opts)
 return true
}
function showSettings(){modal('模型设置',settingsForm());setupForm()}
async function testService(a,el){
 await pendingVault
 const opts=config(a==='probe'),status=$('#testResult')
 $('#err').textContent=''
 status.textContent=a==='probe'?'正在测试模型…':'正在获取模型列表…'
 el.disabled=true
 try{
 const data=await api('/'+a,{opts})
 if(!el.isConnected||!$('#dialog').open||JSON.stringify(config(false))!==JSON.stringify(opts))return
 if(a==='probe'){
 status.textContent='连接成功 · '+opts.model+' 已返回答复。请点「应用设置」保存选择。'
 }else{
 const picker=document.createElement('select')
 picker.className='full'
 picker.append(new Option('从 '+data.models.length+' 个模型中选择',''))
 for(const name of data.models)picker.append(new Option(name,name))
 picker.onchange=()=>{if(picker.value)$('#model').value=picker.value;status.textContent=''}
 $('#modelList').replaceChildren(picker)
 status.textContent='模型列表已加载。'
 }
 }catch(e){status.textContent='';if(el.isConnected)throw e}
 finally{el.disabled=false}
}

function aiDialog(id){
 ids=id?[id]:cur().blocks.filter(b=>b.status!==2&&b.src&&(filter==='pending'||!filter||b.kind===filter||(filter==='alert'&&(b.alerts.length||b.issue)))).map(b=>b.id)
 if(!ids.length||id&&block(id).status===2)return toast('没有可处理的原文，已确认的译段受保护。')
 review=ids.every(k=>block(k).zh)
 modal('翻译与复核',`<p>${id?'选中段落':'本页筛选范围'} · ${ids.length} 段</p>
 <div class="row"><select id="taskType">${opt([['new','只翻译空白段落'],['review','复核已有译文']],review?'review':'new')}</select></div>
 <div class="hint">可复制任务交给 AI，再粘贴 JSON 结果。也可直接连接兼容 Chat Completions 的模型。任何修订都要预览后才会写入。</div>
 <div class="row">${btn('copy','复制任务','','on')}${btn('paste','粘贴结果')}</div>
 <div id="manual"></div>
 <details id="modelOptions" ${ai.service==='deepseek'&&!ai.key&&!ai.useSaved||!ai.url?'open':''}><summary>模型设置 · ${esc(ai.model||'未选择模型')}</summary>${settingsForm()}</details>
 <label><input type="checkbox" id="image"> 同时发送本页图像（需要视觉模型）</label>
 <div class="row">${btn('request','发送至上述模型','','primary')}<small id="waiting">发送所选原文、译文和命中的已确认术语</small></div>`)
 setupForm()
}
let workIDs
function task(){
 review=$('#taskType').value==='review'
 workIDs=ids.filter(id=>!!block(id).zh===review)
 if(!workIDs.length)throw Error('当前范围没有符合条件的段落，请切换任务类型。')
 return {ids:workIDs,review}
}
function compare(data){
 if(!Array.isArray(data.items)||!data.items.length)throw Error('需要包含 items 数组的 JSON。')
 const seen=new Set()
 for(const r of data.items){
 if(!workIDs.includes(r.id)||seen.has(r.id)||typeof r.zh!=='string'||!r.zh.trim())throw Error('译段编号不匹配、重复或译文为空。')
 seen.add(r.id)
 }
 results=data
 modal('逐段接受建议',`<small>已返回 ${seen.size} / ${workIDs.length} 段。未勾选的段落保持原样。</small>${data.items.map((r,i)=>`<label><input type="checkbox" class="accept" value="${i}" checked> ${esc(r.id)}</label><p class="source">${esc(block(r.id).src)}</p><small>原译　${esc(block(r.id).zh||'空白')}</small><p class="zh">${esc(r.zh)}</p><p>${esc(r.note)}</p>`).join('')}<div class="row">${btn('apply','接受勾选的译文','','primary')}</div>`)
}
function startDraw(id){
 closeModal();mode='proof';view='pair';preview=false;draw=id||'new';render(true);toast('在原页上拖动框选，按 Esc 取消')
}
const paper=$('#paper')
function point(e){const r=paper.getBoundingClientRect(),clamp=x=>Math.min(1,Math.max(0,x));return [clamp((e.clientX-r.x)/r.width),clamp((e.clientY-r.y)/r.height)]}
paper.onpointerdown=e=>{
 if(!draw)return
 e.preventDefault();paper.setPointerCapture(e.pointerId);drag=point(e)
 paper.insertAdjacentHTML('beforeend','<div class="hit sel" id="rect"></div>')
}
paper.onpointermove=e=>{
 if(!drag)return
 const [x,y]=drag,[u,v]=point(e)
 Object.assign($('#rect').style,{left:Math.min(x,u)*100+'%',top:Math.min(y,v)*100+'%',width:Math.abs(x-u)*100+'%',height:Math.abs(y-v)*100+'%'})
}
paper.onpointerup=async e=>{
 if(!drag)return
 const [x,y]=drag,[u,v]=point(e),box=[Math.min(x,u),Math.min(y,v),Math.max(x,u),Math.max(y,v)]
 drag=null;const id=draw;draw='';paint()
 if(Math.abs(x-u)<.006||Math.abs(y-v)<.004)return toast('区域太小，请重新框选')
 try{if(id==='new'){await change('add',{page,box,kind:'map'});filter='';reader();locate(book.added,true);edit(book.added)}
 else{await change('edit',{id,box});locate(id,true);edit(id)}}catch(e){fail(e)}
}
async function act(a,v,el){
 switch(a){
 case 'settings':return showSettings()
 case 'models':case 'probe':return testService(a,el)
 case 'forgetKey':return forgetKey()
 case 'storeAI':
 if(!await applySettings())return
 if($('#modelOptions')){$('#modelOptions').open=false;$('#modelOptions summary').textContent='模型设置 · '+ai.model;$('#err').textContent=''}
 else{closeModal();toast('已应用模型设置')}
 return
 case 'clearAI':
 await pendingVault
 if($('#rememberKey').dataset.saved==='yes'&&!await forgetKey())return
 localStorage.removeItem('junran-ai');ai={...defaults}
 if($('#modelOptions')){$('#modelOptions').innerHTML='<summary>模型设置 · DeepSeek</summary>'+settingsForm();setupForm()}
 else showSettings()
 return
 case 'close':return closeModal()
 case 'library':return library()
 case 'retryOCR':{
 const previous=el.textContent
 el.textContent='正在识别…'
 try{
 const data=await api(url('retry-ocr'),{})
 if(data.id===book.id){book=data;render(true);toast('识别完成')}
 }finally{el.textContent=previous}
 return}
 case 'import':return $('#upload').click()
 case 'open':history.replaceState(null,'',location.pathname);return init(v)
 case 'prev':return go(page-1)
 case 'next':return go(page+1)
 case 'go':return go(+v)
 case 'jumpTo':return go(+v.slice(1).split('-')[0],v)
 case 'toc':return $('main').classList.toggle(innerWidth<=940?'show':'wide')
 case 'read':case 'proof':case 'notes':case 'terms':
 mode=a;filter='';draw='';if(view==='original')view='pair';render();break
 case 'zoom':case 'reset':{
 const pane=$('#fac'),x=(pane.scrollLeft+pane.clientWidth/2)/pane.scrollWidth,y=(pane.scrollTop+pane.clientHeight/2)/pane.scrollHeight
 zoom=a==='reset'?100:zoom+Number(v);toolbar();paper.style.width=zoom+'%';pane.scrollTo(x*pane.scrollWidth-pane.clientWidth/2,y*pane.scrollHeight-pane.clientHeight/2);break}
 case 'spread':return spread()
 case 'spreadSize':$('#strip').style.width=v+'%';break
 case 'preview':preview=!preview;paint();toolbar();break
 case 'english':english=!english;render(true);break
 case 'hints':notes=!notes;render(true);break
 case 'hit':if(draw)return
 if(!$('#'+v)){mode='proof';filter='';render(true)}
 if(view==='original'){view='pair';render(true)}
 locate(v,true);break
 case 'locate':if(view==='focus'){view='pair';render(true)}locate(v);break
 case 'search':modal('全文检索',input('query','','输入中文、英文或数字')+'<div id="searchResults"></div>');$('#query').oninput=e=>matches(e.target.value);$('#query').focus();matches('');break
 case 'pending':matches('',true);break
 case 'term':return term(v)
 case 'saveTerm':return change('term',{...(v!==''?{idx:+v}:{}),src:$('#termSrc').value,zh:$('#termZh').value,desc:$('#desc').value,confirmed:$('#confirmed').checked})
 case 'note':case 'edit':return edit(v,a==='note')
 case 'pendingBlock':{
 const all=blocks(),pos=all.findIndex(b=>b.id===selected),i=pos<0?all.indexOf(cur().blocks[0])-1:pos
 const pending=all.slice(i+1).concat(all.slice(0,i+1)).find(b=>b.status!==2&&(b.alerts.length||b.issue))
 if(!pending)return toast('未发现有提示的待核译段')
 go(+pending.id.split('-')[0].slice(1),pending.id);break}
 case 'hide':case 'merge':
 if(confirm(a==='hide'?'将这一段移出译稿并保留原图？可在译校栏恢复。':'要把这一段与下一段合并吗？请确保两段上下相邻，合并后需重新确认。'))return change(a,{id:v})
 break
 case 'recover':return change('recover',{page})
 case 'split':{
 const src=$('#src').value,zh=$('#zh').value
 modal('拆分译段',`<p>将下半段原文和译文剪切到对应的下栏。可在拆分后重画位置。</p><label>上段原文</label><textarea id="src">${esc(src)}</textarea><label>下段原文</label><textarea id="src2"></textarea><label>上段译文</label><textarea id="zh">${esc(zh)}</textarea><label>下段译文</label><textarea id="zh2"></textarea><label>上段占原区域的高度百分比</label>${input('ratio',50,'','number')}${btn('commitSplit','拆分',v,'primary')}`)
 break}
 case 'commitSplit':{
 const parts=Object.fromEntries(['src','zh','src2','zh2'].map(k=>[k,$('#'+k).value.trim()]))
 if(!parts.src2||!parts.src)throw Error('请填写上下两段原文')
 return change('split',{id:v,at:+$('#ratio').value/100,...parts})}
 case 'save':return change('edit',{id:v,note:$('#note').value,...($('#zh')?{zh:$('#zh').value,src:$('#src').value,status:+$('#status').value,kind:$('#kind').value,style:$('#style').value}:{})})
 case 'star':return change('edit',{id:v,star:!block(v).star})
 case 'undo':return change('undo',{id:v})
 case 'add':case 'rebox':return startDraw(v)
 case 'classify':
 modal('整页分类',`<p>将本页尚未确认的区域归入同一流程。适合新导入的整页扫描地图或表格。原图和已有译文会保留，页眉不变。</p><div class="row">${kinds.map(k=>btn('assign',k[1],k[0],'on')).join('')}</div>`);break
 case 'assign':return change('classify',{page,kind:v})
 case 'ocr':{
 let data=await api(url('raw'));modal('识别底稿',`<small>原始识别记录，未经校订</small>${data.map(r=>`<p class="source">${esc(r.text)}</p>`).join('')}`);break}
 case 'ai':case 'single':return aiDialog(v)
 case 'copy':{
 const data=await api(url('task'),task())
 $('#manual').innerHTML=`<textarea rows="4" id="prompt" readonly>${esc(data.prompt)}</textarea><small id="copied">已选中，可手动复制</small>`
 $('#prompt').select();try{await navigator.clipboard.writeText(data.prompt);$('#copied').textContent='已复制任务'}catch{}break}
 case 'paste':task();$('#manual').innerHTML=`<textarea rows="6" id="response" placeholder="粘贴模型返回的 JSON"></textarea>${btn('compare','预览')}`;break
 case 'compare':return compare(JSON.parse($('#response').value.trim().replace(/^\x60{3}(json)?\s*|\s*\x60{3}$/g,'')))
 case 'request':{
 const args=task();if(!await applySettings(true))return
 $('#waiting').textContent='等待模型回复…'
 try{let r=await api(url('ai'),{...args,opts:ai,image:$('#image').checked,page});if(el.isConnected&&$('#dialog').open)compare(r)}
 finally{if($('#waiting'))$('#waiting').textContent='可再次发送'}
 break}
 case 'apply':{const items=$$('.accept:checked').map(x=>results.items[+x.value]);if(!items.length)throw Error('请勾选要接受的译文')
 return change('apply',{items,terms:(results.terms||[]).filter(t=>items.some(i=>block(i.id).src.includes(t.src)))})}
 case 'typeset':{
 modal('阅读设置',`<label>字号</label><input type="range" min="15" max="30" id="fs" value="${localStorage.fs||19}"><label>行距</label><input type="range" min="1.5" max="2.5" step=".05" id="lh" value="${localStorage.lh||1.95}"><p class="zh">${esc(cur().blocks.find(b=>b.zh.length>20)?.zh.slice(0,65)||'在这里预览文字大小与行距。')}</p><p class="hint">← → 翻页　⌘ / Ctrl + K 检索　Esc 取消框选<br>点击译段可定位原文。点击带点线的词查看专名和出现位置。</p>`)
 for(const k of ['fs','lh'])$('#'+k).oninput=e=>{localStorage[k]=e.target.value;document.documentElement.style.setProperty('--'+k,e.target.value+(k==='fs'?'px':''))};break}
 case 'export':modal('导出与存档',`<p>共 ${book.pages.length} 页 · ${blocks().filter(b=>!b.zh).length} 段待译 · ${blocks().filter(b=>b.status!==2).length} 段未确认</p><div class="hint">PDF 按原页尺寸回填译文。未译区域、数字栏与原图默认保留。可先用「看复原」检查当前页。项目包包含原件、识别底稿、图片、坐标、译稿和笔记。</div><label><input id="labels" type="checkbox" ${labels?'checked':''}> 将图中标签也覆盖至原图上（可能遮挡线条）</label><div class="row">${btn('pdf','生成译本 PDF','','primary')}${btn('zip','完整项目 ZIP','','on')}</div><div class="row">${['原文.md','对照.md','我的笔记.md','专名表.json'].map(f=>btn('download',f,f)).join('')}</div><p id="exportInfo" class="muted"></p>`);$('#labels').onchange=e=>{labels=e.target.checked;if(preview)paint()};break
 case 'pdf':case 'zip':{
 $('#exportInfo').textContent='正在生成，请稍候…'
 const r=await api(url(a),{labels})
 if($('#exportInfo'))$('#exportInfo').textContent=r.warnings?.length?'请复查排版 · '+r.warnings.join('，'):'已生成并开始下载。'
 return act('download',a==='pdf'?'译本.pdf':'项目.zip')}
 case 'download':{const link=document.createElement('a');link.href=url('file')+'&file='+encodeURIComponent(v);link.download=v;link.click();break}
 }
}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-do]')
 if(!book&&el&&!['import','library','close','open','settings','models','probe','storeAI','clearAI','forgetKey'].includes(el.dataset.do))return library()
 if(!el){const row=e.target.closest('[data-id]');if(row&&!window.getSelection().toString())locate(row.dataset.id);return}
 if(el.disabled||el.dataset.busy)return
 el.dataset.busy='yes'
 try{await act(el.dataset.do,el.dataset.v||'',el)}catch(e){fail(e)}finally{delete el.dataset.busy}
})
document.onkeydown=e=>{
 if($('#dialog').open||!book||e.target.matches('input,select,textarea'))return
 if(e.key==='Escape'){draw='';drag=null;paint();toolbar()}
 if(e.key==='Enter'&&e.target.matches('mark'))e.target.click()
 if(e.key==='ArrowRight')go(page+1)
 if(e.key==='ArrowLeft')go(page-1)
 if((e.metaKey||e.ctrlKey)&&e.key==='k'){e.preventDefault();act('search')}
}
$('#reader').onscroll=()=>{if(book&&mode==='read')localStorage[book.id+'-scroll']=$('#reader').scrollTop}
const initialBook=new URLSearchParams(location.search).get('book')
init(initialBook).catch(fail)
