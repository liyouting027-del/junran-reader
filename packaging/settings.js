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

