const discoveryTabs=['comparable','deep','revisited','spotlight','focus','focusReview','recovered','linkedNames','selling','nutrients','found','foundation','ongoing','ready','arrivals','supplemented','rich','detailed','fresh','rescued','mapped','tested','pendingName']
discoveryTabs.push('complete','nearComplete','outreach')
function sampleState(p){return local.samples?.[p.id]||''}
function fieldGaps(p){
 const mask=p.sel.integrity
 return mask==null?null:['产地','风味','时令','独立卖点','营养'].filter((_,i)=>!(mask&(1<<i)))
}
function qualitySummary(p){
 const gap=fieldGaps(p)
 if(!gap||p.focusNote||p.lead?.ambiguous||p.lead?.otherCard)return ''
 return '<p class="five-check"><b>选品资料 '+(5-gap.length)+'/5</b>　'+
   (gap.length?esc('待补或待核　'+gap.join('、')):'产地、风味、时令、卖点及营养均有记录')+
   '</p><small>适种区和试验地单列。营养须有本品数据，克重和重复的口味描述不计作独立卖点。</small>'
}
function furtherEvidence(p){
 const rows=p.sel.depth||[]
 if(!rows.length)return ''
 const entries=rows.map(([k,v,scope,title,url])=>'<div class="lead-attribute"><span>'+esc(k)+'</span><div>'+esc(v)+'<small class="feature-scope">'+esc(scope)+'</small></div><span title="'+esc(title)+'">'+link(url,'依据')+'</span></div>')
 return '<div class="lead-attributes evidence-extension">'+entries.join('')+'</div>'
}
function canCompareEvidence(p){
 if(!p.lead||p.lead.dimensions<3||p.focusNote)return false
 const kinds=new Set(sellingTraits(p).map(r=>r.kind))
 const distinct=['award','heritage','comparison','craft','trait'].filter(k=>kinds.has(k)).length
 return !!((kinds.has('taste')||distinct)&&(p.composition?.specific?.length||kinds.has('sugar')||
  kinds.has('shipping')||distinct>=2||(kinds.has('taste')&&distinct)))
}
function passFilter(p,tab){
 if(tab==='complete')return p.sel.integrity===31
 if(tab==='nearComplete')return fieldGaps(p)?.length===1
 if(tab==='outreach')return !!p.sel.institutions?.length
 if(tab==='comparable')return canCompareEvidence(p)
 if(tab==='recovered')return !!(p.lead?.recovered&&p.lead.dimensions)
 if(tab==='linkedNames')return !!(p.lead?.registerLinks?.length&&!p.lead.dimensions)
 if(tab==='spotlight')return p.featured?.rows?.some(r=>['award','heritage','comparison','craft'].includes(r.kind))
 if(tab==='focus')return p.focusId&&p.lead?.dimensions>0
 if(tab==='deep')return p.sel.deep&&p.lead?.dimensions>0
 if(tab==='revisited')return p.sel.revisited&&p.lead?.dimensions>0
 if(tab==='focusReview')return !!p.focusNote
 if(tab==='selling')return !!(p.lead&&sellingTraits(p).length)
 if(tab==='nutrients')return !!p.composition?.specific.length
 if(tab==='reference')return p.layers&&!p.lead
 if(tab==='supplier')return !p.layers
 if(tab==='quoted')return latest(p)!=null
 if(tab==='fresh')return p.lead?.latest
 if(tab==='foundation')return !!p.lead?.seed?.length
 if(tab==='ongoing')return !!p.lead?.localFacts
 if(tab==='ready')return p.lead&&p.origin&&fieldValue(p,'taste')&&p.referenceMonths?.length
 if(tab==='arrivals')return p.lead?.arrival&&p.lead.arrival===currentRaw.catalogue.discovery.arrivalTag
 if(tab==='rescued')return p.lead?.archive
 if(tab==='mapped')return p.lead&&p.origin
 if(tab==='tested')return !!sampleState(p)
 if(tab==='rich')return p.lead?.dimensions>=3
 if(tab==='supplemented')return !!p.lead?.detailTag
 if(tab==='detailed')return p.lead?.dimensions>0
 if(tab==='pendingName')return p.lead&&(p.lead.dimensions===0||p.lead.dimensions==null&&p.lead.stage==='名称待核')
 if(tab==='found')return !!p.lead
 return true
}
function visibleDiscovery(items,tab){
 const set=items.filter(p=>passFilter(p,tab))
 if(tab==='fresh')set.sort((a,b)=>asText(b.lead.date).localeCompare(asText(a.lead.date)))
 if(tab==='supplemented')set.sort((a,b)=>asText(b.lead.detailDate).localeCompare(asText(a.lead.detailDate))||b.lead.dimensions-a.lead.dimensions)
 return ['supplemented','fresh'].includes(tab)?set:orderGoods(set)
}
let sliceKey='',slicePage=0
function splitList(items,key,size=60,locateId=null){
 const id=JSON.stringify([key,seek.prioritySort,seek.query,seek.path,seek.tab,seek.seasonTab,seek.month,items.length,filter])
 if(sliceKey!==id){sliceKey=id;slicePage=0}
 if(locateId){
  const pos=items.findIndex(row=>row.id===locateId)
  if(pos>=0)slicePage=Math.floor(pos/size)
 }
 const count=Math.ceil(items.length/size)
 slicePage=Math.max(0,Math.min(count-1,slicePage))
 const start=slicePage*size
 const buttons=count<=1?'':'<div class="sx-line hunt-pager">'+
  (slicePage?action('Jump',String(slicePage-1),'上一页','sx-link'):'')+
  '<span>'+(slicePage+1)+' / '+count+' 页 · 共 '+items.length+' 条</span>'+
  (slicePage+1<count?action('Jump',String(slicePage+1),'下一页','sx-link'):'')+'</div>'
 return {items:items.slice(start,start+size),buttons}
}
// Keep study locations attached to the source, never to the supplier or map.
function leadContext(p,ev){
 if(!p.lead||!ev.paragraph||!ev.url)return
 const places=new Map()
 for(const e of p.evidence){
  if(e.url!==ev.url||e.paragraph!==ev.paragraph)continue
  for(const match of e.text.matchAll(/(?:^|[，。；：,])在([\u4e00-\u9fa5]{2,6}省[\u4e00-\u9fa5]{2,8}[县市区]|[\u4e00-\u9fa5]{2,4}[县市区])[,，][“‘"']([^”’"']{1,40})[”’"']/g)){
   if(match[2]===p.name)places.set(match[1],e.text)
  }
 }
 if(places.size===1)return {place:[...places.keys()][0],text:[...places.values()][0]}
}
function leadCitation(p,ev,sources){
 const index=sources.indexOf(ev.url),context=leadContext(p,ev)
 const notes=[index>=0?'来源 '+(index+1):'',ev.source||ev.title,ev.date]
 if(ev.role?.includes('保护要求')||ev.role?.includes('颁证日'))notes.push(ev.role)
 else if(ev.role&&ev.role!=='公开资料摘项'&&p.lead.localFields?.some(k=>fieldRef(p,k)===ev))notes.push(ev.role)
 if(context)notes.push('同段提及'+context.place)
 return '<small class="lead-citation" title="'+esc(ev.title)+'">'+esc(notes.filter(Boolean).join(' · '))+'</small>'
}
function identityLinks(p){
 const m=p.lead
 const card=r=>r.id&&byId(r.id)?.goods===p.goods?btn('detail',esc(r.name),r.id,'sx-chip'):esc(r.name)
 const aliases=objects(m.nameSources).map(r=>'<p>'+esc(r.relation+'　')+card({id:r.id,name:r.alias})+'　'+link(r.url,'依据')+'<small class="lead-citation">'+esc(r.scope)+'</small></p>').join('')
 const parents=objects(m.registerLinks).map(r=>'<p>'+card(r)+'　'+esc('原文列名「'+r.raw+'」')+'　'+link(r.url,'来源')+'</p>').join('')
 const children=objects(m.varietyChildren)
 return aliases+(parents?'<div><b>关联地方商品</b>'+parents+'<small>原商品的成分、规格和产期仅适用于原商品。</small></div>':'')+
  (children.length?'<div class="sx-line wrap"><b>登记品种</b>'+children.map(card).join('')+'</div>':'')
}
function leadSummary(p){
 const trail=objects(currentRaw.nutrition?.focusLinks?.[p.id]).filter(e=>e.id===p.id&&e.goods===p.goods&&e.name===p.name&&validUrl(e.url))
 const notices=trail.map(e=>'<p class="note"><b>名录线索　</b>'+esc(e.text)+'　'+link(e.url,'来源依据')+'</p>').join('')
 const m=p.lead,keys=Object.keys(leadTitles).filter(k=>fieldValue(p,k)&&fieldRef(p,k))
 const sources=uniq(keys.map(k=>fieldRef(p,k).url))
 const rows=keys.map(k=>{
  const ev=fieldRef(p,k)
  return '<div class="lead-attribute"><span>'+esc(leadTitles[k])+'</span><div>'+esc(fieldValue(p,k).replace(/^时令 · /,''))+leadCitation(p,ev,sources)+'</div>'+
    btn('fieldQuote','依据',JSON.stringify([p.id,k]),'sx-link',leadTitles[k]+'依据 · '+(ev.date||ev.source))+'</div>'
 }).join('')
 const missing=[['taste','风味'],['origin','产地'],['season','采收月份'],['spec','规格'],['sugar','糖酸'],['shipping','储运']].filter(([k])=>!fieldValue(p,k)&&!(k==='season'&&/月/.test(fieldValue(p,'harvestNote')))).map(a=>a[1])
 const related=m.stage==='区域商品'?db.products.filter(v=>v.lead&&v.goods===p.goods&&v.sel.aliases.includes(p.name)):[]
 const more=related.length?'<div class="sx-line wrap"><b>同文品种</b>'+related.map(v=>btn('detail',esc(v.name),v.id,'sx-chip')).join('')+'</div>':''
 return '<section class="layer-summary lead-sheet"><div class="sx-line wrap"><h3>品种资料</h3>'+badge(m.stage)+
  '<span>'+esc(m.count+' 个来源网址')+'</span><span class="sx-spacer"></span>'+
  (m.otherCard&&byId(m.otherCard)?btn('detail',esc('查看 '+m.otherName),m.otherCard,'gh-refresh'):canLookup()?action('MarketRefresh',p.id,'更新行情','gh-refresh')+action('DetailSearch',p.id,'补查这个品种','gh-refresh'):'')+'</div>'+
  (m.seed?.length?'<p>本地资料库 · 本次整理 '+m.seed.length+' 项。保护要求和产季记录供选品参考，实际批次需另核。</p>':'')+
  (m.localFields?.length?'<p>'+esc('持续采集补入 '+m.localFields.map(k=>leadTitles[k]||k).join('、')+'。公告县域仅说明名录归属。')+'</p>':'')+
  (p.focusNote?'<p class="note alert">归属复核　'+esc(p.focusNote)+'</p>':'')+notices+identityLinks(p)+leadMarketHistory(p)+
  (m.detailTag?'<p>'+esc(m.detailDate+' 定向补查 · '+(m.ambiguous?'归属待核':m.supplemented?.length?'更新了 '+m.supplemented.length+' 项资料':'暂未找到新字段'))+'</p>':'')+
  (m.issue?'<p class="note alert">'+esc('待核实　'+m.issue)+'</p>':'')+
  (m.earlierYear?'<p>'+esc('已有 '+m.earlierYear+' 年的荣誉或审定记录，近期报道日期不能当作首次推出时间。')+'</p>':'')+
  (sources.length>1?'<p>下列资料来自 '+sources.length+' 篇原文，涉及的产区、年份和批次可能不同。</p>':'')+
  qualitySummary(p)+(rows?'<div class="lead-attributes">'+rows+'</div>':'')+furtherEvidence(p)+more+
  (!m.dimensions&&!fieldValue(p,'comparison')?'<p>现有资料还不能确认这个品种的具体性状。</p><p>'+esc(p.evidence[0]?.text||'')+'　'+link(p.evidence[0]?.url)+'</p>':'')+
  (missing.length?'<p>待补充　'+esc(missing.join('、'))+'</p>':'')+
  '<p>指标以原文口径为准，供货与实测需另核。</p>'+
  '<div class="sx-line wrap"><b>选测记录</b><div class="gh-periods">'+['历史未知','已选','已测','淘汰','复测'].map(t=>action('Sample',JSON.stringify([p.id,t]),t,'navbtn '+((sampleState(p)||'历史未知')===t?'on':''))).join('')+'</div></div></section>'
}
function leadMarketHistory(p){
 const log=objects(currentRaw.lookups).slice().reverse().find(r=>r.scope?.productId===p.id&&r.scope.section==='market')
 if(!log)return ''
 const refs=log.sources.filter(e=>['批发行情','行情舆情'].includes(e.role)&&/价格|报价|批发|元.公斤|元.斤/.test(e.text)&&[e.title,e.text].join(' ').includes(p.name))
 return '<details class="lead-manual"><summary>'+esc('批发行情 · '+log.date.slice(0,10)+' 更新 · '+refs.length+' 条相关资料')+'</summary>'+
  (refs.map(e=>'<p>'+esc(e.text)+'</p><small>'+esc(e.date)+'　'+link(e.url,e.title)+'</small>').join('')||'<p>本次未获得可关联该名称的批发报价。</p>')+'</details>'
}
function discoveryToolbar(all){
 const choices=[['list','全部'],['found','发现线索'],['supplemented','定向补查'],['rich','至少三项详情'],['detailed','有详情'],['pendingName','待补详情'],['fresh','近期新品报道'],['rescued','历史补回'],['mapped','有产地'],['tested','选测记录'],['reference','分区参考'],['supplier','通过核样'],['quoted','有报价']]
 if(currentRaw.catalogue.discovery.foundation)choices.splice(2,0,['foundation','本次建库'],['ready','产地口味时令齐全'])
 if(currentRaw.catalogue.discovery.monitor)choices.splice(2,0,['ongoing','持续补充'])
 if(currentRaw.catalogue.discovery.monitor?.recall)choices.splice(2,0,['recovered','补回有详情'],['linkedNames','仅登记关系'])
 if(currentRaw.nutrition?.stats?.products)choices.splice(3,0,['selling','核心卖点'],['nutrients','单品营养'])
 if(currentRaw.catalogue.discovery.arrivalTag)choices.splice(2,0,['arrivals','最新查到'])
 if(currentRaw.nutrition?.featured){
  const round=!!currentRaw.nutrition.revisitIds?.length
  const deep=!!currentRaw.nutrition.deepIds?.length
  if(deep)choices.push(['deep','深查补回'])
  choices.push(['comparable','可对照'],['focus','历次补到详情'],['focusReview','归属复核'],['spotlight','奖项与特色'])
  if(round)choices.push(['revisited','原文回查'])
  const main=['list','comparable','spotlight','selling','nutrients','pendingName']
  if(currentRaw.nutrition.integrity){
   choices.push(['complete','五项齐全'],['nearComplete','还缺一项'],['outreach','有寻访机构'])
   main.splice(1,0,'complete')
  }else if(deep)main.splice(4,0,'deep')
  if(!main.includes(seek.tab))main.push(seek.tab)
  const paint=([k,t])=>action('Tab',k,t+' '+all.filter(p=>passFilter(p,k)).length,'navbtn '+(seek.tab===k?'on':''),k==='comparable'?'至少三项详情，有风味或特色，并有成分、贮运或其他差异依据。仍需核样。':t)
  const primary=main.map(k=>choices.find(c=>c[0]===k)).filter(Boolean).map(paint).join('')
  const more=choices.filter(c=>!main.includes(c[0])).map(paint).join('')
  const sort=['fresh','supplemented'].includes(seek.tab)?'<span class="sx-muted">按资料日期</span>':selectOne('PrioritySort','排序方式',[['recommended','选品优先'],['evidence','详情数量'],['nutrient','成分项数'],['name','名称顺序']],seek.prioritySort||'recommended')
  return '<div class="layer-toolbar focus-bar"><div class="gh-periods hunt-tabs">'+primary+'</div>'+
   '<div class="focus-order">'+sort+action('PriorityInfo','',icon('CircleHelp'),'sx-link','排序依据')+'</div>'+
   '<details class="focus-more"><summary>更多筛选</summary><div class="gh-periods hunt-tabs">'+more+'</div></details></div>'
 }
 return '<div class="sx-line wrap layer-toolbar"><div class="gh-periods hunt-tabs">'+
 choices.map(([k,t])=>action('Tab',k,t+' '+all.filter(p=>passFilter(p,k)).length,'navbtn '+(seek.tab===k?'on':''))).join('')+'</div></div>'
}
function leadCell(p){
 const ev=p.evidence[0],l=p.lead
 const keys=['taste','appearance','spec','sugar','shipping','traits','registered','comparison','breeding','honor','organisation','event'].filter(k=>fieldValue(p,k))
 const metric=listingMeasure(p,seek.query)
 const features=sellingTraits(p)
 const leadFeature=features[0],feature=leadFeature?.v||''
 const first=p.composition?.specific[0]
 const registered=!l.dimensions&&l.registerLinks?.length?'登记于 '+uniq(l.registerLinks.map(r=>r.name)).join('、'):''
 const fallback=currentRaw.nutrition?.featured&&l.dimensions?'特色待核 · 已有'+l.dimensions+'项详情':fieldValue(p,keys[0])
 const top=p.focusNote||metric||feature||registered||(seek.tab==='selling'&&first?first.kind+' · '+first.items[0].join(' '):'')||fallback||p.goods+' · '+l.stage
 // One source per second line, so different test results never read as a single specification.
 const url=fieldRef(p,keys[1])?.url
 const parts=keys.slice(1).filter((k,i)=>i===0||url&&fieldRef(p,k)?.url===url)
 const secondary=features.find(r=>r.v!==top&&r.kind!==leadFeature?.kind)
 const line=leadFeature?[leadFeature.label,secondary?.v||leadFeature.e.scope||leadFeature.e.title].filter(Boolean).join(' · '):''
 const sub=(p.focusNote?'归属复核，暂不参与推荐':line)||(registered?'品种性状待核 · 点击查看登记依据':'')||uniq(parts.map(k=>fieldValue(p,k))).slice(0,2).join(' · ')||fieldRef(p,keys[0])?.text||ev?.text||'待查'
 const state=p.focusNote?'归属复核':l.ambiguous?'归属待核':l.dimensions?l.dimensions+' 项详情':registered?'查登记关系':fieldValue(p,'comparison')?'同文比较':'待补详情'
 const gap=p.focusNote||l.ambiguous||l.otherCard?null:fieldGaps(p)
 const label=gap?(gap.length?'资料 '+(5-gap.length)+'/5':'五项齐全'):state
 const tip=gap?.length?'待补或待核　'+gap.join('、'):label
 const sample=sampleState(p)
 const progress=sample||label
 const sources=esc(l.count+' 个网址')
 const sourceDate=l.date||'日期待核'
 return '<div class="layer-clip" title="'+esc(top+'　'+sub)+'"><span>'+esc(top)+'</span><small>'+esc(sub)+'</small></div>'+
 '<div class="layer-clip progress-cell">'+btn('detail',esc(progress),p.id,'sx-link'+(gap&&!sample?(gap.length?' is-partial':' is-complete'):''),p.name+' · '+(sample?sample+' · ':'')+tip)+
 '<small title="'+sources+' · '+esc(sourceDate)+'">来源 '+esc(l.count)+'<span class="source-date"> · '+esc(sourceDate)+'</span></small></div>'
}
function discoveryStatus(){
 const d=currentRaw.catalogue.discovery
 const stats=d.total+' 条名称线索 · '+(d.details??0)+' 条有详情 · '+d.latest+' 条近期新品报道'
 return '<div class="sx-line lookup-status library-bar" role="status"><b title="'+esc(stats)+'">'+esc(d.foundation?'本地资料库':d.scanned+' 分区深查')+'</b><span class="library-stats">'+esc(stats)+'</span>'+
 (canLookup()&&!window.xunxianBrowser&&d.monitor?btn('localRefresh','读取本地更新','','sx-link'):'')+
 (canLookup()&&d.foundation?action('NewOnly','','查新品','gh-refresh'):'')+'</div>'
}
