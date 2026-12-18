// Only the built-in desktop snapshot is allowed to use the narrow Python bridge.
const lookupPort=window.xunxianBrowser||(window.xunxian&&window.chrome?.webview)
const lookupHost=!!lookupPort
const lookupLabels={pick:'时令选品',rank:'品种与客群',season:'全年赏味',schedule:'供应与返场',mix:'组合供货',market:'批发行情',atlas:'产区与禀赋'}
const lookup={config:null,running:null,auto:false,timer:null,done:new Set(),progress:'',error:'',count:0}
function canLookup(){
 return lookupHost&&currentRaw===firstData&&!db.demo
}
function lookupRequest(target=null){
 const section=inlinePanel?.mode||(view==='mix'?'mix':view==='season'?(seek.schedule?'schedule':'season'):ranking()?'rank':'pick')
 if(!target&&inlinePanel)target=section==='atlas'?mapData().current?.p:byId(inlinePanel.id)
 const spec=buildRequest(target)
 spec.section=section
 if(!target&&view==='mix')spec.query=seek.path.at(-1)||''
 if(view==='mix'||target)spec.requirements={}
 if(section==='market'||section==='mix'||section==='schedule')spec.tags=[]
 if(!spec.query&&!spec.path.length)spec.query=section==='pick'?'全部食材':'时令鲜果'
 return spec
}
function lookupKey(spec){
 const req=spec.requirements||{}
 const hints=spec.hints||[req.region,req.texture,['sweet','brix','acid','aroma','juice'].some(k=>k in req)&&'糖酸 口感 实测',
  'cost' in req&&'到货价','when' in req&&'供应期'].filter(Boolean)
 return JSON.stringify([spec.section,spec.path,spec.query,spec.productId||'',spec.month,spec.market,spec.tags,spec.year,hints])
}
function lookupTools(){
 return canLookup()?action('Request','',icon('FileSearch')+'自动检索','gh-refresh','按当前条件检索并回填'):''
}
function lookupHistory(spec){
 const all=objects(currentRaw?.lookups)
 return all.filter(v=>lookupKey(v.scope)===lookupKey(spec)).reverse()
}
function lookupStatus(){
 if(!canLookup())return ''
 if(lookup.branchResult&&!lookup.running){
  return '<div class="sx-line wrap lookup-status" role="status"><span>'+esc(lookup.branchResult.text)+'</span><span class="sx-spacer"></span>'+
   action('Feedback','','查看本轮反馈')+action('Dismiss','','收起')+'</div>'
 }
 if(view==='pick'&&seek.tab==='evidence'&&!lookup.running&&!lookup.auto&&!lookup.error)return ''
 const spec=lookupRequest(),last=lookupHistory(spec)[0]
 const pending=lookup.running,scope=pending||spec
 const title=scope.partitionIds?scope.path.join(' / ')||'全部食材':[lookupLabels[scope.section],scope.query].join(' · ')
 let text=lookup.error||lookup.progress
 if(!text&&currentRaw.catalogue?.discovery&&view==='pick')return discoveryStatus()
 if(!text&&currentRaw.catalogue?.discovery)return ''
 if(!text&&last?.catalogue)return layerStatus()
 if(!text&&last){
  text=title+'　'+last.date.slice(5,16).replace('T',' ')+'　已读 '+last.read+' 篇 · '+last.sources.length+' 条资料 · '+last.accepted+' 条通过核样 · 补充 '+last.updated+' 款'
  if(last.incomplete)text+=' · 部分请求失败'
 }
 if(!text&&lookup.auto)text='自动补查已开启 · 本次窗口有效'
 if(!text&&currentRaw.lookups?.length)text='已保存 '+currentRaw.lookups.length+' 轮检索资料'
 if(!text)return ''
 const details=last||currentRaw.lookups?.length?action('Findings','','查看资料'):''
 return '<div class="sx-line wrap lookup-status" role="status"><span>'+esc((pending?title+'　':'')+text)+'</span><span class="sx-spacer"></span>'+details+
  (lookup.auto?action('StopAuto','','关闭自动补查'):'')+(lookup.error?action('Dismiss','','知道了'):'')+'</div>'
}
function paintLookup(){
 const rail=$('lookupRail')
 if(rail)rail.innerHTML=lookupStatus()
}
function lookupDetails(){
 const spec=lookupRequest()
 const all=objects(currentRaw.lookups).slice().reverse()
 const relevant=lookupHistory(spec)
 const ordered=[...relevant,...all.filter(v=>!relevant.includes(v))]
 const html=ordered.map((r,i)=>{
  const a=r.scope
  const meta=[a.query,a.market,...a.tags,a.year+' 年 '+a.month+' 月'].filter(Boolean)
  return '<details class="lookup-log" '+(!i?'open':'')+'><summary>'+esc(lookupLabels[a.section]+' · '+meta.join(' / '))+
   '<small>'+esc(r.date.slice(0,16).replace('T',' '))+'　'+r.sources.length+' 条资料</small></summary>'+
   '<p>读取 '+r.read+' 篇原文，'+r.accepted+' 条通过核样，补充 '+r.updated+' 款商品。'+(r.incomplete?'部分检索未完成。':'')+'</p>'+
   (r.sources.map(v=>'<article><div class="sx-line wrap">'+badge(v.role)+'<b>'+esc(v.title)+'</b></div><p>'+esc(v.text)+'</p><small>'+
   esc([v.date,'第 '+v.paragraph+' 段',v.productIds.length?'已回填':v.trusted?'仅作参考，商品或指标未核齐':'来源待复核'].join(' · '))+
   '　'+link(v.url,'查看原文')+'</small></article>').join('')||'<p>暂无同时核对到标题、日期与相关原段的资料。已保留原有数据。</p>')+'</details>'
 }).join('')
 pop('检索资料','<div class="sx-proof">'+(html||'<p>尚未检索。</p>')+'</div>',
     btn('close','完成','','btn primary'),'wide')
}
// A directory action uses the clicked path, independently of the active page, filters or open product.
function branchPlan(path,newOnly=false){
 const c=currentRaw.catalogue,visits=c?.discovery?.arrivalVisits||{}
 const pool=(c?.coverage||db.directory).map((r,i)=>({id:i,path:r.path})).filter(r=>samePath(r.path,path.slice(0,3)))
 if(!pool.length||path.length>4)return null
 const batch=newOnly?pool.slice().sort((a,b)=>(visits[a.id]||0)-(visits[b.id]||0)||a.id-b.id).slice(0,8):pool
 const spec={schema:'xunxian-request-1',section:'pick',path:path.slice(),query:path.at(-1)||'全部食材',
  year:yearNow(),month:Number(db.asOf.slice(5,7)),asOf:db.asOf,tags:[],requirements:{},
  need:['具体品种及别名','产地与时令','风味、核心卖点及营养依据']}
 if(path.length<=3)spec.partitionIds=batch.map(r=>r.id)
 if(newOnly)spec.newOnly=true
 return {spec,names:batch.map(r=>r.path[2]),total:pool.length}
}
function openBranchSearch(path,newOnly=false,switching=false){
 if(lookup.running)return notify('已有检索正在进行，请在完成后重试。')
 const online=canLookup(),config=lookup.config
 const allowNew=path.length<=3&&!!currentRaw.catalogue?.discovery?.foundation
 const plan=branchPlan(path,allowNew&&newOnly)
 if(!plan)return notify('找不到这个分区，请重新打开目录。')
 clearTimeout(lookup.timer)
 const {spec,names,total}=plan,n=names.length,groups=Math.ceil(n/61)
 lookup.draft=spec
 const ready=online&&config?.enabled&&config.services?.filter(Boolean).length===3
 const toggle=allowNew?'<div class="gh-periods" role="group" aria-label="检索方式">'+
  [['deep','深度检索'],['new','只查新品']].map(([k,t])=>'<button type="button" data-a="sxBranchMode" data-k="'+k+'" aria-pressed="'+((k==='new')===!!spec.newOnly)+'">'+t+'</button>').join('')+'</div>':''
 const scope=path.join(' / ')||'全部食材'
 const count=path.length===4?'单个品种':(n===total?n:n+' / '+total)+' 个分区'
 const hint=spec.newOnly?'查近 90 天的报道，跳过已有品种，仅为新线索补查详情。'+(total>n?'每轮优先查访问次数少的 8 个分区。':''):
  path.length===4?'按该品种和所属分区核对公开资料。':'查找品种、地方特色、展会和育种成果，核对原文后补充档案。'
 const limits=spec.newOnly?[n+8,18]:path.length===4?[9,9]:[490*groups,140*groups]
 const note=!online?'当前为离线预览，可导出这个范围的检索任务。':!config?'正在连接桌面程序，请稍后重试。':
  !ready?'请在设置中启用并配置模型、搜索和正文服务。':
  '本轮上限为搜索 '+limits[0]+' 次、模型调用 '+limits[1]+' 次，按实际用量计费。仅发送公开检索词、网址和网页资料。<br>'+esc(config.services.join(' · '))
 const submit=!online?action('BranchExport','','导出任务','btn primary'):ready?action('LookupRun','',spec.newOnly?'开始查新品':'开始检索','btn primary'):
  config?btn('bridge','前往设置','settings','btn primary'):''
 pop('按目录检索','<div class="branch-plan"><div class="branch-range"><b>'+esc(scope)+'</b><span>'+count+'</span></div>'+toggle+
  (total>1?'<p class="branch-parts">'+esc(names.join('、'))+'</p>':'')+'<p>'+hint+'</p><div class="branch-bill">'+note+'</div></div>',
  btn('close','取消')+submit,'branch-dialog')
 if(switching)modal.querySelector('[aria-pressed=true]')?.focus()
}
// Compare only the confirmed partitions. Stored lead flags and catalogue totals can span several runs.
function branchFeedback(request,previous,error=''){
 const path=request.path.slice(),scope=path.join(' / ')||'全部食材',fresh=!!request.newOnly
 const report={path,scope,fresh,error,mode:fresh?'只查新品':'深度检索',added:[],updated:[],parts:[],page:0}
 if(error)return {...report,title:'检索未完成',text:scope+' · 检索未完成'}
 const c=currentRaw.catalogue,d=c.discovery,run=fresh?d.arrivalRuns.at(-1):null
 const ids=request.partitionIds,selected=new Map()
 ids.forEach((id,index)=>{
  const row=c.coverage[id],job=fresh?run.queries[index]:row
  const part={path:row.path,error:job?.error||'',hits:job?.hits,added:0,updated:0}
  selected.set(catalogueKey(row.path),part)
  report.parts.push(part)
 })
 const before=new Map(previous.filter(p=>p.lead).map(p=>[p.id,p]))
 for(const p of db.products){
  if(!p.lead)continue
  const part=selected.get(catalogueKey(p.sel.path))
  if(!part)continue
  const old=before.get(p.id)
  const fields=Object.keys(p.layers||{}).filter(k=>k!=='variety'&&fieldValue(p,k)&&(!old||fieldValue(p,k)!==fieldValue(old,k)))
  const labels=uniq(fields.map(k=>leadTitles[k]||layerTitles[k]||'其他资料'))
  if(old&&!fields.length){
   if(!p.evidence.some(v=>!old.evidence.some(e=>e.url===v.url&&e.text===v.text)))continue
   labels.push('补充来源')
  }
  const description=['origin','season','taste'].filter(k=>fields.includes(k)).map(k=>fieldValue(p,k).replace(/^时令 · /,'')).join(' · ')
  const summary=(!old&&description)||labels.join('、')||'仅名称，详情待核'
  const type=old?'updated':'added'
  part[type]++
  report[type].push({id:p.id,name:p.name,goods:p.goods,summary})
 }
 report.parts.sort((a,b)=>Number(!!b.error)-Number(!!a.error))
 report.pending=Number(run?run.pending:d.pending)||0
 report.failed=report.parts.filter(p=>p.error).length
 report.rejected=run?run.queries.filter(q=>q.error).length:d.rejected
 report.usage=run?run.usage:latestReview()?.usage
 report.incompleteUsage=!fresh&&d.incompleteUsage
 report.tab=report.added.length?'added':report.updated.length?'updated':'parts'
 report.title=report.failed||report.rejected?'部分请求未完成':report.pending?'检索结束，部分资料待核':'检索完成'
 report.text=scope+' · '+report.title+' · 新增 '+report.added.length+' 条，更新 '+report.updated.length+' 条'
 return report
}
function presentBranchFeedback(result){
 lookup.queued='';lookup.branchResult=result;paintLookup()
 // Leave a product or unsaved editor intact until its dialog is closed.
 const present=()=>{
  if(lookup.branchResult!==result||lookup.running)return
  const busy=document.querySelector('dialog[open]')
  if(busy){busy.addEventListener('close',present,{once:true});return}
  showFeedback()
 }
 present()
}
function feedbackRows(r){
 const rows=r[r.tab],perPage=6,start=r.page*perPage
 const content=rows.slice(start,start+perPage).map(row=>{
  if(r.tab==='parts'){
   const status=row.added||row.updated?'新增 '+row.added+' · 更新 '+row.updated:row.hits===0?'未命中网页':'暂无变动'
   const tail=row.error?action('BranchRetry',catalogueKey(row.path),'重查此分区','sx-link'):'<small>'+esc(status)+'</small>'
   return '<div class="feedback-row"><b>'+esc(row.path.at(-1))+'</b><span>'+esc(row.error||row.path.slice(0,2).join(' / '))+'</span>'+tail+'</div>'
  }
  return '<button type="button" class="feedback-row" data-a="detail" data-k="'+esc(row.id)+'"><b>'+esc(row.name)+'<small>'+esc(row.goods)+'</small></b><span title="'+esc(row.summary)+'">'+esc(row.summary)+'</span><small>查看档案 '+icon('ChevronRight')+'</small></button>'
 }).join('')
 const pages=Math.ceil(rows.length/perPage)
 const pager=pages<=1?'':'<div class="sx-line feedback-pages">'+(r.page?action('FeedbackPage',r.page-1,'上一页'):'')+
  '<span>'+(r.page+1)+' / '+pages+'</span>'+(r.page+1<pages?action('FeedbackPage',r.page+1,'下一页'):'')+'</div>'
 return content+pager
}
function showFeedback(tab='',page=0){
 const r=lookup.branchResult
 if(!r)return
 if(tab){r.tab=tab;r.page=page}
 const scope='<p class="feedback-path">'+esc(r.scope)+'<span>'+esc(r.mode)+'</span></p>'
 if(r.error){
  return pop(r.title,scope+'<p class="feedback-error" role="alert">'+esc(r.error)+'</p><p class="sx-muted">可重新确认检索范围和服务设置后再试。</p>',
   btn('close','关闭')+action('BranchRetry','','重新确认范围','btn primary'),'feedback-dialog')
 }
 const tabs=[['added','新增线索'],['updated','更新档案'],['parts','检索分区']].map(([k,label])=>
  '<button type="button" data-a="sxFeedback" data-k="'+k+'" aria-pressed="'+(r.tab===k)+'" '+(!r[k].length?'disabled':'')+'>'+label+'<b>'+r[k].length+'</b></button>').join('')
 const warnings=[r.failed&&r.failed+' 个分区有请求失败',!r.failed&&r.rejected&&r.rejected+' 次请求失败',r.pending&&r.pending+' 项待复核'].filter(Boolean)
 const message=warnings.length?'<p class="feedback-warning">'+esc(warnings.join('，'))+(r.failed?'。可在「检索分区」中单独重查。':'。请查看检索资料。')+'</p>':
  !r.added.length&&!r.updated.length?'<p class="sx-muted">本轮没有可写入的新资料，已有档案保持不变。</p>':''
 const usage=r.usage,fee=usage?.estimatedCNY
 const bill=usage?'<span class="feedback-usage">'+(r.incompleteUsage?'已记录 ':'本轮 ')+esc(usage.total_tokens?.toLocaleString('zh-CN')??'—')+' tokens'+
  (fee!=null&&Number.isFinite(+fee)?' · 估算 ¥'+Number(fee).toFixed(4):'')+'</span>':''
 const body=scope+'<div class="feedback-tabs" role="group" aria-label="本轮检索明细">'+tabs+'</div>'+message+
  '<div class="feedback-rows">'+feedbackRows(r)+'</div>'
 const open=action('BranchResults','',r.fresh&&r.added.length?'查看本轮新品':'查看分区商品','btn primary')
 pop(r.title,body,bill+btn('close','关闭')+open,'feedback-dialog')
 if(tab)modal.querySelector('[aria-pressed=true]')?.focus({preventScroll:true})
}
function showBranchResults(){
 const result=lookup.branchResult
 if(!result)return
 modal.close()
 view='pick';seek.tab='list';seek.path=[];filter=zero()
 setCategory(result.path)
 if(result.fresh&&result.added.length){seek.tab='arrivals';render()}
}
function startLookup(target=null,detailMode=false,mode=''){
 if(!canLookup())return exportRequest(target)
 if(lookup.running)return notify('正在检索，完成后会自动更新工作台。')
 const config=lookup.config
 if(!config)return notify('正在连接桌面程序，请稍后重试。')
 if(!config.enabled||config.services?.filter(Boolean).length!==3){
  return pop('连接检索服务','<p>在设置中分配大模型、网页搜索和正文抓取服务，并开启外部 API。连接后可直接按当前分类检索。</p><p>当前仍可浏览本机资料。</p>',
   btn('close','稍后')+btn('bridge','前往设置','settings','btn primary'),'smallmodal')
 }
 const spec=lookupRequest(target)
 if(mode==='market'&&target){
  Object.assign(spec,{section:'market',marketRefresh:true,tags:[],requirements:{}})
  lookup.draft=spec
  return pop('更新行情','<div class="lookup-confirm"><b>'+esc(target.goods+' · '+target.name)+'</b><p>仅查询这个商品近 30 天的公开批发报价、规格和计价单位。附来源，未核实的内容只供参考。保留已有品种档案与买手记录。</p><p>'+esc(config.services.join(' · '))+'</p><p>只发送公开品名、目录、检索条件与网页资料。最多调用模型 9 次、搜索 9 次、抓取 18 次，按服务商计费。</p></div>',btn('detail','返回档案',target.id)+action('LookupRun','','立即更新','btn primary'),'smallmodal')
 }
 if(detailMode){
  if(!target?.lead)return
  spec.section='pick';spec.detailMode=true;spec.tags=[]
 }
 if(lookup.auto&&!fullLookup(spec)&&!detailMode)return sendLookup(spec)
 lookup.draft=spec
 const subject=spec.productId?byId(spec.productId):null
 const details=uniq([...spec.path,spec.query,subject?.owner,subject&&place(subject)])
 const hints=spec.requirements
 const params=[spec.year+' 年 '+spec.month+' 月',...(spec.tags.length||spec.section==='rank'?[spec.market,...spec.tags]:[]),hints.region,hints.texture]
 const services=config.services.map((v,i)=>['模型','搜索','正文'][i]+' · '+v)
 if(spec.detailMode){
  const missing=['taste','appearance','season','origin','spec','sugar','shipping','breeding'].filter(k=>!fieldValue(target,k)).map(k=>leadTitles[k])
  return pop('补查品种资料','<div class="lookup-confirm"><b>'+esc(target.goods+' · '+target.name)+'</b><p>'+esc(missing.length?'优先补查 '+missing.join('、'):'继续核实原有资料及新增证据')+'</p><p>只发送公开品种名、商品分区与网页摘录。最多 2 次搜索、1 次模型提取，按实际用量计费。检索结果会写回该品种，无法核实的内容留空。</p></div>',
   btn('detail','返回档案',target.id)+action('LookupRun','','开始补查','btn primary'),'smallmodal')
 }
 pop('自动检索 · '+lookupLabels[spec.section],'<div class="lookup-confirm"><b>'+esc(details.join(' / '))+'</b><p>'+esc(params.filter(Boolean).join(' · '))+
  '</p><p>由 Python 组织检索，大模型选择网页和证据段。核对原文后直接更新工作台，资料不足时保留待核。</p><p>'+esc(services.join('　'))+
  '</p><p>仅发送公开查询条件、检索词、网址和网页摘录。备注、预算、品鉴及内部排期保留在本机。'+(fullLookup(spec)?'将深查当前目录（不选分类时覆盖 327 分区），先找品种，再按品种名和缺失内容追查近期新品。每 61 个分区一组，不足按一组计算，每组最多搜索 490 次、模型 140 次，按实际用量计费。':'每轮最多调用模型 9 次、搜索 9 次、抓取 18 次，可能计费。')+'</p>'+
  '<label><input type="checkbox" id="lookupAuto"> 本次窗口自动补查</label><p class="sx-muted">切换商品分类、品种榜、市场偏好、日历或行内板块时自动检索。输入关键词后按回车。相同条件去重，最多连续执行 5 轮，可随时关闭。</p></div>',
  btn('close','取消')+action('LookupRun','','开始检索','btn primary'),'smallmodal')
}
function sendLookup(spec,automatic=false){
 clearTimeout(lookup.timer)
 if(!canLookup()||lookup.running)return
 const k=lookupKey(spec)
 if(automatic&&fullLookup(spec))return
 if(automatic&&(lookup.done.has(k)||lookupHistory(spec).some(r=>r.date.slice(0,10)===db.asOf&&!r.incomplete)))return
 lookup.running=spec
 lookup.branchResult=null
 lookup.error=''
 lookup.progress='正在连接检索服务…'
 if(lookup.auto&&++lookup.count>=5)lookup.auto=false
 paintLookup()
 lookupPort.postMessage({action:'lookup',data:{confirmed:true,fullCatalog:!spec.newOnly&&fullLookup(spec),request:spec,revision:lookup.config.revision}})
}
function queueLookup(){
 clearTimeout(lookup.timer)
 if(view==='pick'&&seek.tab==='evidence')return
 if(!canLookup()||!lookup.auto||document.querySelector('dialog[open]')||lookup.editing&&seek.query.trim())return
 const spec=lookupRequest()
 if(!spec.productId&&spec.path.length<3&&!seek.query.trim())return
 const k=lookupKey(spec)
 lookup.timer=setTimeout(()=>{
  if(!lookup.auto||!canLookup()||document.querySelector('dialog[open]')||k!==lookupKey(lookupRequest()))return
  if(lookup.running){lookup.queued=k;return}
  sendLookup(spec,true)
 },1000)
}
function lookupAction(k,id){
 switch(k){
  case 'LookupRun':
   if(!lookup.draft.detailMode)lookup.auto=!!$('lookupAuto')?.checked
   lookup.count=0;modal.close();sendLookup(lookup.draft);return
  case 'StopAuto':lookup.auto=false;clearTimeout(lookup.timer);paintLookup();return
  case 'Dismiss':lookup.error='';lookup.branchResult=null;paintLookup();return
  case 'Findings':return latestReview()?.catalogue?showEvidence():lookupDetails()
  case 'Request':lookup.editing=false;return startLookup()
  case 'Supplement':return startLookup(byId(id))
 }
}
function readLocalDelta(){
 if(!canLookup()||window.xunxianBrowser||lookup.running)return
 lookup.running=Object.assign(lookupRequest(),{readLocal:true})
 lookup.progress='正在读取本机采集资料…';lookup.error='';paintLookup()
 lookupPort.postMessage({action:'localRead'})
}
function refreshBoard(result){
 const raw=result.board
 if(!db.products.length&&!local.entries.length&&!local.notes.length&&!local.bundles.length&&!local.stars.length&&!unsaved){
  firstData=raw;openData(raw)
  window.dispatchEvent(new CustomEvent('buyer-points',{detail:result.points}))
  return
 }
 const model=normalize(raw)
 const top=$('view').scrollTop
 const focus=document.activeElement?.id==='sxQuery'?[$('sxQuery').selectionStart,$('sxQuery').selectionEnd]:null
 // Do not reopen the page. Keep the current filters, comparison, drafts and manual overrides.
 db=model;firstData=currentRaw=raw;key=boardKey(model)
 applyEntries()
 comp=new Set([...comp].filter(byId))
 if(unsaved||local.entries.length||local.bundles.length||local.notes.length||local.stars.length||local.todos.length||local.done.length)persist()
 render()
 $('view').scrollTop=top
 if(focus&&$('sxQuery')){$('sxQuery').focus({preventScroll:true});$('sxQuery').setSelectionRange(...focus)}
 window.dispatchEvent(new CustomEvent('buyer-points',{detail:result.points}))
}
if(lookupHost){
 lookupPort.addEventListener('message',event=>{
  const msg=event.data
  if(msg.panel==='settings')return
  if(msg.ready){lookup.config=msg.config;if(msg.result)refreshBoard(msg.result);return}
  if(!lookup.running)return
  if(msg.progress){lookup.progress=msg.progress;paintLookup();return}
  if(!msg.done)return
  const request=lookup.running,k=lookupKey(request),detailId=request.detailMode?request.productId:''
  const marketId=request.marketRefresh?request.productId:'',readLocal=request.readLocal
  const branch=!readLocal&&(request.partitionIds?request:fullLookup(request)?branchPlan(request.path)?.spec:null)
  lookup.running=null;lookup.progress=''
  function failed(message){
   lookup.auto=false;lookup.error=message
   if(branch)return presentBranchFeedback(branchFeedback(branch,[],message))
   paintLookup()
  }
  if(msg.error)return failed(msg.error)
  try{
   if(readLocal){
    lookup.config=msg.result.config;lookup.queued=''
    refreshBoard(msg.result)
    return notify('已重新读取本地资料。此次操作没有发起联网检索。')
   }
   lookup.done.add(k)
   const previous=db.products
   refreshBoard(msg.result)
   const latest=currentRaw.lookups.at(-1)
   if(branch)return presentBranchFeedback(branchFeedback(branch,previous))
   if(marketId){
    lookup.queued=''
    if(!modal.open&&byId(marketId))detail(marketId)
    notify('行情查询已完成，结果保留在档案中')
    return
   }
   if(detailId){
    const p=byId(detailId),changed=p?.lead?.supplemented||[]
    lookup.queued=''
    if(p&&!modal.open)detail(detailId)
    notify(changed.length?'已补充或更新 '+changed.length+' 项资料':'没有新的可核实字段，请查看档案与来源')
    return
   }
   notify(latest.discovery?'深查完成 · 新增 '+latest.discovery.first+' 条线索，累计 '+latest.discovery.total+' 条':'检索完成 · '+latest.sources.length+' 条资料，补充 '+latest.updated+' 款商品')
   if(lookup.queued===lookupKey(lookupRequest()))queueLookup()
  }catch{return failed('检索已结束，无法刷新当前列表，请重新打开工作台。')}
  lookup.queued=''
 })
 // Text edits only filter locally. No keystroke, note or form value triggers an API call.
 document.addEventListener('click',ev=>{
  const a=ev.target.closest('[data-a]')?.dataset.a
  if(['sxFolder','sxTab','sxApplyTags','sxSetMonth','sxSchedule','sxCalendarFor','go','sxAtlas','toMarket','sxSpot','sxSwapMarket','sxSwapAtlas'].includes(a))
   setTimeout(queueLookup,0)
 })
 document.addEventListener('change',ev=>{
  if(['sxMarket','sxMonth','marketId','sxMapCV'].includes(ev.target.id))setTimeout(queueLookup,0)
 })
 document.addEventListener('input',ev=>{if(ev.target.id==='sxQuery'){clearTimeout(lookup.timer);lookup.queued='';lookup.editing=true}})
 document.addEventListener('submit',ev=>{if(ev.target.id==='sxFind')lookup.editing=false})
}
