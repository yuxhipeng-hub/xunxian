let reviewMode='quotes',reviewFilter='',reviewDoc=''
const latestReview=()=>objects(currentRaw?.lookups).at(-1)
const catalogReview=()=>objects(currentRaw?.lookups).findLast(r=>r.catalogue)
const activeReview=()=>['coverage','audience','reviewQueue','monitor','registry','localPrices','outside','visits'].includes(reviewMode)?catalogReview()||latestReview():latestReview()
function showEvidence(){
 const record=latestReview()
 if(!record)return
 inlinePanel=null;seek.tab='evidence';view='pick';modal.close();render();$('view').scrollTop=0
}
function reviewView(){
 const r=activeReview(),u=r.usage,pages=r.pages,quotes=r.sources
 const count=new Set(quotes.map(v=>v.url)).size
 const items=[['quotes','原文摘录',quotes.length],['pages','全部网页',pages.length],['cost','检索与费用',null]]
 if(currentRaw.catalogue)items.unshift(['coverage','分区覆盖',currentRaw.catalogue.coverage.length],['audience','客群资料',currentRaw.catalogue.audience.length])
 if(currentRaw.catalogue?.localFeed)items.unshift(['monitor','采集动态',null],['registry','名录与公示',null],['localPrices','行情日报',null])
 const feed=currentRaw.catalogue?.localFeed
 if(feed?.outside?.length)items.splice(1,0,['outside','目录外线索',feed.outside.length])
 if(feed?.visits?.length)items.splice(2,0,['visits','寻访线索',feed.visits.length])
 if(currentRaw.catalogue?.reviewQueue?.length)items.splice(2,0,['reviewQueue','待核名录',currentRaw.catalogue.reviewQueue.length])
 const usage=u?'<span>'+(r.discovery?.foundation?'历史目录深查 · ':r.discovery?.detailRuns?.some(t=>t.standalone)?'目录深查 · ':'')+(r.discovery?.incompleteUsage?'已记录 ':'')+u.total_tokens.toLocaleString('en-US')+' tokens　估算 ¥'+Number(u.estimatedCNY).toFixed(4)+'</span>':''
 const modes=items.map(([k,label,n])=>btn('reviewSwitch',label+(n===null?'':' '+n),k,'navbtn '+(k===reviewMode?'on':''))).join('')
 return '<section class="evidence-review"><div class="sx-line wrap review-summary"><strong>'+esc(r.scope.query||'全部食材')+' · '+esc(r.date.slice(5,16).replace('T',' '))+'</strong><span>'+(r.discovery?.foundation?'建库覆盖 '+r.discovery.foundation.sections+' 个分区':r.discovery?'本轮深查 '+r.discovery.scanned+' 个分区':r.catalogue?'已搜索 '+currentRaw.catalogue.counts.searched+' 个分区':'核对正文 '+r.read+' 篇')+'　摘录来自 '+count+' 篇　通过核样 '+r.accepted+' 条</span><span class="sx-spacer"></span>'+usage+'</div>'+
 '<div class="sx-line wrap review-mode"><div class="gh-periods">'+modes+'</div><div class="sx-spacer"></div>'+
 (reviewMode==='cost'?'':'<label class="sx-input">'+icon('Search')+'<input type="search" id="reviewFilter" aria-label="筛选本轮资料" placeholder="搜品种、产地或原文" value="'+esc(reviewFilter)+'"></label>')+'</div>'+
 '<div id="reviewRows">'+reviewRows()+'</div></section>'
}
function reviewRows(){
 const r=activeReview(),u=r.usage,pages=r.pages
 if(reviewMode==='cost'){
  const rows=u?[
   ...(r.discovery?[
    [r.discovery.foundation?'历史深查':'本轮深查',r.discovery.scanned+' 个分区 · '+r.terms.length+' 组查询 · '+r.discovery.newPages+' 个联网网址'],
    ['发现库',r.discovery.total+' 条名称线索 · '+r.discovery.archive+' 条历史补回 · '+r.discovery.latest+' 条近期新品动态'],
    ['待核对',r.discovery.pending+' 行名录未直接入库 · 名称待核 '+r.discovery.toCheck+' 条'],
    ...(r.discovery.incompleteUsage?[['用量缺口','曾中断写入，以下 Token 及费用只统计成功落盘的调用。余额变化按充值前后分段核对。']]:[])
   ]:r.catalogue?[['全局范围',currentRaw.catalogue.counts.searched+' 个分区 · '+r.terms.length+' 组检索词 · '+r.pages.length+' 个去重网址'],['果园核样','抓取后读到 '+r.checked+' 篇原文 · 审核 '+r.screening.reviewed+' 项 · 通过 '+r.accepted+' 项']]:[]),
   ['输入',u.prompt_tokens.toLocaleString('en-US')+' tokens　缓存命中 '+u.prompt_cache_hit_tokens+'，未命中 '+u.prompt_cache_miss_tokens],
   ['输出',u.completion_tokens.toLocaleString('en-US')+' tokens'],
   ['模型',u.modelCalls+' 次 · ¥'+u.modelCNY],['独立工具','搜索 '+u.search+' 次 · 抓取 '+u.fetch+' 次 · ¥'+u.webCNY],
   ...(r.balance?[['账户余额变化','减少 ¥'+r.balance+'　可能包含同期其他扣费或延迟结算']]:[]),
   ['费用估算','¥'+u.estimatedCNY+'　按 DeepSeek Flash 费率和已返回用量估算，超时请求以账单为准']
  ]:[]
  const base=r.discovery?.foundation
  const seed=base?'<article class="detail-bill"><b>'+esc('公开资料建库 · '+base.date+' · '+base.changed+' 条更新，含新增 '+base.added+' 条')+'</b><p>客户 API 消耗 0 tokens · ¥0　浏览本地资料不调用联网服务。</p></article>':''
  const arrivals=arr(r.discovery?.arrivalRuns).slice().reverse().map(b=>
   '<article class="detail-bill"><b>'+esc('查新品 · '+b.date.slice(0,10)+' · 新增 '+b.found+' 条 · '+b.completed+'/'+b.parts.length+' 个分区响应')+'</b><p>'+esc(b.parts.join('、')+'　'+b.model+' · '+(b.usage?.total_tokens??0).toLocaleString('en-US')+' tokens，费用以服务商账单为准。'+(b.pending?'有待核原文，保留重试进度。':''))+'</p><details><summary>查看本次检索词</summary>'+b.queries.map(q=>'<p>'+esc(q.query+'　'+(q.error||q.hits+' 条结果'))+'</p>').join('')+'</details></article>'
  ).join('')
  const details=arr(r.discovery?.detailRuns).slice().reverse().map((batch,i)=>{
   const bill=batch.usage
   const charge=bill?'<p>'+esc('输入 '+bill.prompt_tokens.toLocaleString('en-US')+' · 输出 '+bill.completion_tokens.toLocaleString('en-US')+' · 共 '+bill.total_tokens.toLocaleString('en-US')+' tokens　模型 ¥'+Number(bill.modelCNY).toFixed(4)+'　搜索 ¥'+bill.webCNY+'　估算合计 ¥'+Number(bill.estimatedCNY).toFixed(4)+(batch.balance!=null?'　账户减少 ¥'+batch.balance:''))+'</p>':'<p>费用已计入本轮深查。</p>'
   return '<article class="detail-bill"><b>'+esc('品种定向补查 · '+batch.targets+' 条线索 · '+batch.queries.length+' 组关键词 · '+batch.pages+' 个网址')+'</b>'+charge+'<p>'+esc('有选品详情 '+batch.before+' → '+batch.after+' 条　其中至少三项 '+batch.rich+' 条　归属待核 '+batch.ambiguous+' 条')+'</p>'+
    '<details><summary>实际关键词与来源数量</summary>'+batch.queries.map(q=>'<div class="rev-line"><small>'+esc(q.error||q.hits+' 条结果')+'</small><span>'+esc(q.query)+'</span></div>').join('')+'</details></article>'
  }).join('')
  return arrivals+seed+details+(u&&(details||base)?'<h3>历史目录深查费用</h3>':'')+rows.map(([label,v])=>'<div class="rev-line"><b>'+label+'</b><span>'+esc(v)+'</span></div>').join('')+
   '<h3>本轮实际检索词</h3><p class="sx-muted">下方保留本轮实际发出的检索词和返回条数，检索命中量包含重复网页。</p>'+
   r.terms.map(q=>'<div class="rev-line"><small>'+esc(q.error||q.hits+' 条结果')+'</small><span>'+esc(q.query)+'</span></div>').join('')
 }
 const match=(...v)=>reviewFilter.trim().split(/\s+/).every(t=>v.join(' ').toLowerCase().includes(t.toLowerCase()))
 if(['monitor','registry','localPrices','outside','visits'].includes(reviewMode)&&currentRaw.catalogue?.localFeed)return monitorRows(match)
 if(reviewMode==='coverage'&&currentRaw.catalogue)return coverageTable(match)
 if(reviewMode==='reviewQueue')return '<p class="sx-muted">以下摘录缺少可靠分类或行列关系，暂不纳入商品。分区表示查询来源，不代表归属。</p>'+currentRaw.catalogue.reviewQueue.filter(x=>match(x.name,x.org,x.goods,x.reason)).map(x=>'<article class="review-doc"><b>'+esc(x.name)+'</b>　'+badge(x.reason)+'<p>'+esc(x.org)+'</p><small>'+esc(x.goods+' · 行 '+x.line)+'　'+link(x.url)+'</small></article>').join('')
 if(reviewMode==='audience')return audienceRows(match)
 const byUrl=new Map()
 for(const ev of r.sources){if(!byUrl.has(ev.url))byUrl.set(ev.url,[]);byUrl.get(ev.url).push(ev)}
 const sources=pages.map(d=>({d,rows:byUrl.get(d.url)||[]}))
 const all=reviewMode==='pages'
 const cards=sources.map(({d,rows})=>{
  const label=[d.site,d.title,d.date,d.status,...d.reasons]
  const shown=rows.filter(v=>match(...label,v.text,v.role,v.goods))
  if(!all&&!shown.length||all&&!match(...label)&&!shown.length)return ''
  const note=uniq([...d.reasons,d.error,d.status==='已读正文'&&!d.dateOk?'日期未核实':'',d.status==='已读正文'&&!d.titleOk?'标题待核':'']).join(' · ')
  const title=link(d.url,d.title||d.site)
  const meta=[d.site,d.date||'日期待核',d.status].join('　')
  if(all)return '<article class="review-doc"><div class="sx-line wrap"><b>'+title+'</b><span class="sx-spacer"></span>'+(rows.length?action('ReviewDoc',String(d.id),rows.length+' 条摘录'):'')+'</div><small>'+esc(meta+(note?'　'+note:''))+'</small></article>'
  if(reviewDoc&&String(d.id)!==reviewDoc)return ''
  return '<article class="review-doc"><b>'+title+'</b><small>'+esc(meta)+'</small>'+
   (note?'<p class="review-note">'+esc(note)+'</p>':'')+
   shown.map(v=>'<div class="review-quote"><div>'+(r.catalogue?'原文行 '+esc(v.paragraph):'第 '+esc(v.paragraph)+' 段')+'<small>'+esc(v.goods?v.goods+' · '+v.role:v.productIds.length?'已回填':v.trusted?'待核对':'来源待核')+'</small></div><p>'+esc(v.text)+'</p></div>').join('')+'</article>'
 }).filter(Boolean)
 const part=splitList(cards,'docs-'+reviewMode+reviewDoc+reviewFilter,45)
 return (reviewDoc?action('ReviewDoc','','查看全部摘录'):'')+part.buttons+(part.items.join('')||empt('暂无匹配资料','可以清除搜索词，或查看全部网页。'))+part.buttons
}
function monitorRows(match){
 const c=currentRaw.catalogue,f=c.localFeed,m=c.discovery.monitor
 const renderList=(title,body,rows,fn)=>{
  const part=splitList(rows,'local-'+reviewMode+reviewFilter,40)
  return '<article class="detail-bill"><b>'+esc(title)+'</b><p>'+esc(body)+'</p></article>'+part.buttons+
    (part.items.map(fn).join('')||empt('暂无匹配资料','可以按名称、地区、日期或分区查询。'))+part.buttons
 }
 if(reviewMode==='outside'){
  const rows=objects(f.outside).filter(r=>match(r.name,r.area,r.cultivars,r.sensory,r.metrics))
  return renderList('目录外地方产品 · '+rows.length+' 条','按名称、产地或指标筛选。以下为地理标志保护要求摘录，可能含同物异名。等级和单位以原文件为准。',rows,r=>
   '<article class="review-doc"><b>'+esc(r.name)+'</b>　'+link(r.url,'保护要求')+
   (r.sensory?'<p>'+esc(r.sensory)+'</p>':'')+
   '<small>'+esc(r.area)+'</small>'+
   (r.metrics||r.cultivars?'<details><summary>查看种源与理化要求</summary>'+[r.cultivars,r.metrics].filter(Boolean).map(s=>'<p>'+esc(s)+'</p>').join('')+'</details>':'')+'</article>')
 }
 if(reviewMode==='visits'){
  const rows=objects(f.visits).filter(r=>match(r.name,r.goods,r.area,r.product,r.organisation,r.scope,r.title))
  return renderList('寻访线索 · '+rows.length+' 条','供核对品种、产地或推介单位。列名不代表已获标、获奖或当季有货。',rows,r=>
   '<article class="review-doc"><b>'+esc(r.name)+'</b>　'+badge(r.goods)+'　'+btn('detail','商品档案',r.id,'sx-link')+
   '<p>'+esc([r.area,r.product,r.organisation].filter(Boolean).join(' · '))+'</p><small>'+esc(r.scope)+'　'+link(r.url,r.title)+'</small></article>')
 }
 if(reviewMode==='registry'){
  const names=new Map(c.coverage.map(x=>[x.path[2],x.path[0]]))
  const ids=new Map(db.products.filter(p=>p.lead).map(p=>[p.goods+'|'+p.name,p.id]))
  return renderList('历史正式名录 '+m.official+' 条 · 含同名不同县域','农业农村部农产品质量安全中心公开资料。公示待核，注销保留作历史记录。县域表示公告归属，证书有效性需另核。',f.register.filter(([g,n,a,t,k,d,j,i,s])=>match(names.get(g),g,n,a,t,k,d,s)),([g,n,a,t,k,d,j,i,s])=>{
   const id=ids.get(g+'|'+n)
   return '<article class="review-doc"><b>'+esc(n)+'</b>　'+badge(t)+'　'+esc(g+' · '+a)+(id?'　'+btn('detail','商品档案',id,'sx-link'):'')+'<small>'+esc([d,s,k,'序号 '+i].filter(Boolean).join(' · '))+'　'+link(f.urls[j],'核对公告')+'</small></article>'
  })
 }
 if(reviewMode==='localPrices')return renderList('全国农产品批发均价','单位为元/公斤。全国数据不代表单个产地、品种或采购批次。各市场原有报价保留在行情板块。',f.prices.filter(([n,d])=>match(n,d)).sort((a,b)=>b[1].localeCompare(a[1])),([n,d,v,u])=>
  '<div class="rev-line"><b>'+esc(n)+'</b><span>'+esc(d+'　¥'+v+'/kg')+'　'+link(u,'农业农村部')+'</span></div>')
 const progress=m.progress
 const note=progress?.最近心跳?'上次进度 '+progress.最近心跳.slice(5,16).replace('T',' ')+' · '+progress.状态+' · 已尝试 '+(progress.已尝试||0)+' 条，队列待查 '+(progress.本轮待查||0)+' 条，读取失败 '+(progress.读取失败||0)+' 条。':''
 return (note?'<article class="detail-bill"><div class="sx-line wrap"><b>公开资料采集</b><span class="sx-spacer"></span>'+(canLookup()&&!window.xunxianBrowser?btn('localRefresh','读取本地更新','','sx-link'):'')+'</div><p>'+esc(note)+'本地采集未调用企业模型接口。</p></article>':'')+
 renderList('本地采集 · '+m.checked.slice(0,16).replace('T',' ')+' · '+m.sources+' 个公告与新闻来源页',
  '累计为 '+m.categories+' 个大类、'+m.partitions+' 个商品分区的 '+m.cards+' 条档案补充详情。另有 '+m.linked+' 条名录关联，可能与补充详情重合。以下为展会、科研和产销报道，报道时间不代表新品上市。'+(m.network?.errors?' 本轮有 '+m.network.errors+' 个请求未成功，已保留旧资料。':''),
  f.news.filter(x=>match(...x)),([d,t,n,u,s])=>'<article class="review-doc">'+badge(t)+'　'+link(u,n)+'<small>'+esc([d,s].filter(Boolean).join(' · '))+'</small></article>')
}
document.addEventListener('input',ev=>{
 if(ev.target.id==='reviewFilter'){
  reviewFilter=ev.target.value;reviewDoc='';$('reviewRows').innerHTML=reviewRows()
 }
})
