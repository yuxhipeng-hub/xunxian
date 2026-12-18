const action=(a,k,t,c='sx-link',title='')=>btn('sx'+a,t,k,c,title)
const selectOne=(id,title,arr,value)=>select('sx'+id,title,arr,value,false)
const yearNow=()=>db.asOf.slice(0,4)
const monthSelector=()=>selectOne('Month','赏味月',months.map(n=>[String(n),n+' 月']),String(seek.month))
const marketSelector=()=>selectOne('Market','目标市场',uniq([...markets,...db.products.flatMap(p=>p.sel.preferences.map(v=>v.market))]),seek.market)
const sourceText=(name,q)=>`<label class="sx-input">${icon('Search')}<input id="${name}" type="search" aria-label="查找食材" autocomplete="off" value="${esc(q)}" placeholder="搜商品、品种或产区"></label>`
const crumbs=path=>path.map(esc).join(icon('ChevronRight'))
const badge=(t,c='')=>`<span class="sx-badge ${c}">${esc(t)}</span>`
const reasonBtn=(id,text='查看依据')=>action('Proof',id,text)
function switchTo(view){
 go(view,true)
}
function currentRules(){
 const {tags,market,mode,month}=seek
 const requirements=Object.fromEntries(Object.keys(attrNames).filter(k=>filter[k]!=='').map(k=>[k,['texture','region','when'].includes(k)?filter[k]:Number(filter[k])]))
 return {market,tags,mode,year:yearNow(),month,requirements}
}
function buildRequest(target=null){
 const path=target?[...target.sel.path,...(target.sel.cv?[target.sel.cv]:[])]:seek.path
 const spec={schema:'xunxian-request-1',query:seek.query||path.at(-1)||'',path,...currentRules(),need:['具体品种及别名','省市县镇及位置精度','采收月、可供月和最佳赏味月','栽培方式与原生禀赋','目标市场分标签样本','同口径盲评与到货数据','获授权图片与来源'],asOf:db.asOf}
 if(target){
  spec.query=target.sel.cv||target.goods
  spec.productId=target.id
  spec.area=place(target)
  spec.need=inlinePanel?.mode==='market'?['同品种同产区同规格连续批发报价','报价日期、地区、市场与原始计价单位']:['产区行政层级与坐标精度','同品种同口径产区评价','当地禀赋和最佳赏味证据']
 }
 return spec
}
function exportRequest(target=null){
 download('检索任务.json',JSON.stringify(buildRequest(target),null,2),'application/json')
}
function tagEditor(){
 const options={...tagGroups}
 if(seek.extra.length)options['其他标签']=seek.extra
 pop('目标客群与偏好',`<div class="sx-tag-editor"><div class="spread"><b>目标市场</b>${marketSelectorForDialog()}</div><p>按目标市场实际评价筛选，标签可多选。养生关注仅表示消费诉求。</p>${Object.entries(options).map(([label,items])=>`<h3>${label}</h3><div class="sx-line wrap">${items.map(t=>`<label><input type="checkbox" value="${esc(t)}" ${seek.tags.includes(t)?'checked':''}><span>${esc(t)}</span></label>`).join('')}</div>`).join('')}<p>勾选的每个标签都须有该市场的有效样本。未选择标签时只按品鉴、禀赋与到货评分。</p></div>`,
  action('ClearTags','','清空选择','btn')+action('ApplyTags','','应用偏好','btn primary'),'smallmodal')
}
function marketSelectorForDialog(){return selectOne('EditMarket','目标市场',uniq([...markets,...db.products.flatMap(p=>p.sel.preferences.map(v=>v.market))]),seek.market)}
function rulesPanel(){
 const w=scoreModes[seek.mode]
 pop('排名规则',`<div class="sx-rules"><h3>先核对 ${seek.month} 月是否值得吃</h3><p>具体品种、产区、当年该栽培方式的最佳赏味依据和当地禀赋依据须齐全。只在售、只采收或资料缺失都不入榜。</p><h3>再按同一口径计算</h3>${Object.entries(scoreModes).map(([mode,weights])=>`<div class="sx-weights"><b>${mode}</b>${weights.map((v,i)=>`<span>${facs[i]} ${v}%</span>`).join('')}</div>`).join('')}<p>以上是可调整的试用权重。每个标签取该市场可核实记录的均值，再对已选标签等权平均。不选择标签时，后三项按比例折算。缺少任一必要指标、样本量或来源的记录单列为待核。</p><h3>品种与产区分别排名</h3><p>每个商品编号只算一次。品种榜按同一路径和具体品种的合格批次均分排序，产区榜只比较同一品种、同一行政层级。按一位小数并列排名。默认采用合格记录最多的评测口径，单一候选不代表全域最优。</p><p>评测方法与样本来源可点击分数查看。客户偏好不能用于推断营养含量或保健功效。</p></div>`,action('RulesBack','','知道了','btn primary'),'smallmodal')
}
function preferBar(){
 return `<div class="sx-audience sx-line wrap"><b>客群</b>${marketSelector()}<div class="sx-line wrap">${seek.tags.map(t=>action('Untag',t,esc(t)+icon('X'),'sx-chip','移除'+t)).join('')}${action('Tags','','＋ 偏好标签','sx-link')}</div></div>`
}

function workspaceTop(extra=''){
 const active=attrs()
 const chips=active.length?`<div class="sx-line wrap sx-limits">${active.map(k=>btn('clearAttr',esc(attrNames[k]+filter[k]+(k==='brix'?' °Bx':''))+icon('X'),k,'sx-chip')).join('')}${btn('clearFilters','重置条件','','sx-link')}</div>`:''
 return `<div class="work-scope"><div class="sx-line wrap"><div class="scope-leading">${scopeCrumbs()}</div>
 ${view==='mix'?extra:`<form id="sxFind" class="sx-line">${sourceText('sxQuery',seek.query)}
 ${btn('filters',icon('SlidersHorizontal')+'选品条件'+(active.length?' '+active.length:''),'','btn small')}</form>`}</div>${view==='mix'?'':chips}</div>`
}
function workTabs(items,active,handler){
 return `<div class="gh-modes">${items.map(([k,t,n])=>`<button type="button" data-a="${handler}" data-k="${k}" aria-pressed="${k===active}">${esc(t)}${n==null?'':`<span>${n}</span>`}</button>`).join('')}</div>`
}
function noProducts(){
 const active=attrs().length
 if(canLookup())return empt(active?'没有符合选品条件的商品':'当前范围暂无核样商品',
  '可按当前条件自动查找原文。证据不足的资料会单独保留，供买手核对。',
  action('Request','','自动检索','btn primary')+(active?btn('clearFilters','清除选品条件'):action('ResetPath','','全部食材','btn')))
 return empt(active?'没有符合选品条件的商品':seek.query&&!seek.path.length?'没有找到相关商品':'当前分类还没有商品记录',
  active?'可放宽筛选门槛，或导出当前检索条件。':seek.path.length?esc(seek.path.join(' / '))+'　·　可导出任务补充资料。':'可以尝试其他关键词，或从左侧选择食材。',
  action('Request','','导出检索任务','btn primary')+(active?btn('clearFilters','清除选品条件'):action('ResetPath','','全部食材','btn')))
}
function catalog(){
 const all=findForRank(),saved=all.filter(p=>local.stars.includes(p.id))
 const rs=rankedData(all,cvKey,seek.basis),n=pendingCount()
 head('时令选品',`<span>${dt(db.asOf)}</span>${n?'<i></i>'+btn('sxSchedule',n+' 项排期待复核 '+icon('ChevronRight'),'plan','text'):''}`)
 const review=latestReview(),reviewing=seek.tab==='evidence'&&review?.pages
 const tabs=workTabs([['list','商品列表',all.length],['rank','品种榜',rs.ranked.length],['saved','我的关注',saved.length],
  ...(review?.pages?[['evidence','检索资料',review.sources.length]]:[])],ranking()?'rank':['reference','supplier','quoted',...discoveryTabs].includes(seek.tab)?'list':seek.tab,'sxTab')
 if(reviewing)return `<div class="sx-line sx-tabs desk-tabs">${tabs}<span class="sx-spacer"></span>${action('Tab','list','查看商品'+icon('ChevronRight'))}</div>${reviewView()}`
 const tools=`<div class="sx-line desk-tools"><div class="sx-line sx-month">${icon('CalendarDays')}${monthSelector()}</div>
 ${btn('compare',icon('Layers')+'对比'+(comp.size?' '+comp.size:''),'','gh-refresh')}
 ${btn('csv',icon('Download')+'导出','','gh-refresh','导出符合条件的商品')}
 ${lookupTools()||action('Request','',icon('FileSearch')+'检索任务','gh-refresh','导出当前分类的检索任务')}</div>`
 const subset=matched()
 const content=ranking()?rankView(all,rs):seek.tab==='saved'&&!saved.length?
  empt('当前分类暂无关注','点击商品右侧的书签即可收藏。',action('Tab','list','查看商品列表','btn primary')):
  subset.length?productList(subset):all.length?empt("当前筛选暂无记录","可以切换到全部记录。"):noProducts()
 return `${workspaceTop()}<div class="sx-line sx-tabs desk-tabs">${tabs}<span class="sx-spacer"></span>${tools}</div>${layerToolbar(all)}${content}`
}
function rankView(items,rs){
 const showPending=seek.tab==='pending'||!rs.ranked.length
 const rules=`<div class="rank-options sx-line wrap">${preferBar()}${currentRaw.catalogue?btn('reviewSwitch','客群原文','audience','sx-link'):''}<span class="sx-spacer"></span>${selectOne('Mode','评分方案',Object.keys(scoreModes),seek.mode)}${action('Rules','',icon('CircleHelp')+'规则','gh-refresh')}</div>`
 const status=`<div class="sx-line wrap rank-context"><span>${esc(rs.basis||'评测依据待补')}　·　${items.length} 条记录${rs.ranked.length===1?' · 仅 1 个合格品种':''}</span>
 ${rs.bases.length>1?selectOne('Basis','评测口径',rs.bases,rs.basis):''}<span class="sx-spacer"></span>
 ${showPending&&rs.ranked.length?action('Tab','rank',icon('ArrowLeft')+'返回品种榜'):rs.unranked.length?showPending?'<b>未入榜 '+rs.unranked.length+'</b>':action('Tab','pending','未入榜 '+rs.unranked.length+icon('ChevronRight')):''}</div>`
 const slice=splitList(rs.unranked,'rank')
 const leadCount=items.filter(p=>p.lead).length
 const leadNote=showPending&&leadCount?'<div class="layer-summary"><b>待核品种线索 '+leadCount+'</b><p>按原文信息完整度排列。没有同批品鉴和当季赏味依据的线索不计分。</p></div>':''
 const grid=!items.length?noProducts():showPending?`<div class="sx-list">${slice.items.map(v=>`<div class="sx-miss" data-host="${esc(v.p.id)}">${btn('detail',product(v.p,place(v.p)),v.p.id,'pbtn')}<div class="sx-muted">${v.p.layers?'<b>'+esc([fieldValue(v.p,'variety'),fieldValue(v.p,'taste')].filter(Boolean).join(' · '))+'</b>　':''}${esc(v.missing.join(' · '))}</div>${reasonBtn(v.p.id,'查缺项')}</div>`).join('')}</div>`:
  `<div class="sx-list"><div class="sx-rankrow sx-labels"><span>排名</span><span>具体品种 · 产区</span><span>${seek.tags.length?'偏好得分':'口感标签'}</span><span title="合格批次的赏味月并集">最佳赏味期</span><span>匹配分</span><span></span></div>${rs.ranked.map(r=>rankRow(r,rs.ranked.length)).join('')}</div>`
 return `${rules}${leadNote}${items.length?status:''}${grid}${showPending?slice.buttons:''}
  <div class="sx-bottom"><span>仅当月最佳赏味且禀赋有据的批次可入榜</span>${action('Calendar','','查看全年赏味'+icon('ChevronRight'))}</div>`
}
function rankRow(r,count){
 const p=r.p,a=p.sel,regions=uniq(r.rows.map(v=>place(v.p)))
 const county=a.area.county,province=a.area.province
 const shared=county&&r.rows.every(v=>v.p.sel.area.county===county&&v.p.sel.area.province===province)
 const info=regions.length===1?uniq([province,county||a.area.city,a.area.town||a.area.village]).join(' · ')||p.origin:
  shared?`${province} · ${county} · ${regions.length} 个产区`:`${regions.length} 个产区 · ${r.rows.length} 条样本`
 const labels=seek.tags.length?seek.tags.map(t=>[t,round1(avg(r.rows.map(v=>avg(v.options.filter(opt=>opt.tag===t).map(opt=>opt.value)))))])
  .sort((a,b)=>b[1]-a[1]).slice(0,2).map(([t,n])=>t+' '+n):p.q.textures.slice(0,2)

 const photo=a.images.find(im=>im.kind==='果品')||a.images[0]
 const graphic=photo?`<img class="sx-thumb" src="${photo.data}" alt="${esc(photo.kind)}">`:''
 const monthsInGroup=months.filter(m=>r.rows.some(v=>v.p.sel.peak.includes(m)))
 const tagList=labels.map(t=>badge(t)).join('')||'<small>标签待核</small>'
 return `<div class="sx-rankrow" data-host="${esc(p.id)}"><span class="sx-index ${r.rank<4?'top':''}">${count===1?'—':String(r.rank).padStart(2,'0')}</span>
 ${action('Proof',p.id,`<div><b>${esc(a.cv)}</b><small>${esc(info)}</small></div>${graphic}`,'sx-product')}
 <div class="sx-marks">${tagList}</div><span class="sx-peak">${monthText(monthsInGroup)}</span>
 ${action('Proof',p.id,`<b>${r.points.toFixed(1)}</b><i><em style="width:${r.points}%"></em></i>`,'sx-score','查看评分依据')}
 ${inspectTools(p,false)}</div>`
}


function inspectTools(p,star){
 const control=(type,label,i)=>`<button type="button" data-a="${type}" data-k="${esc(p.id)}" class="row-inspect" aria-expanded="false" title="${esc(p.name+' · '+label)}">${icon(i)}${label}</button>`
 return `<div class="row-tools">${control('toMarket','行情与卖点','LineChart')}${control('sxAtlas','产区地图','MapPin')}${star?starButton(p):''}</div>`
}
function detailPool(){
 if(view==='mix')return db.products.filter(p=>inCategory(p)||p.id===inlinePanel?.id)
 const rows=findForRank()
 if(view==='pick'&&seek.tab==='saved')return rows.filter(p=>local.stars.includes(p.id))
 return rows
}
function hostRows(){
 return Array.from($('main').querySelectorAll('[data-host]'))
}
function showInline(mode,id,fromPanel=false){
 const p=byId(id)
 if(!p)return
 const fromDialog=modal.open
 if(fromDialog)modal.close()
 if(!fromDialog&&!fromPanel&&inlinePanel?.anchor===id&&inlinePanel.mode===mode)return closeInline()
 const hosts=hostRows()
 let host=hosts.find(el=>el.dataset.host===id)
 if(!host&&ranking())host=hosts.find(el=>cvKey(byId(el.dataset.host))===cvKey(p))
 if(fromPanel||!host)host=hosts.find(el=>el.dataset.host===inlinePanel?.anchor)||host
 if(!host){
  // A review can disappear after being marked complete. Open its item in the same catalogue.
  view='pick';seek.tab='list'
  if(!inScope(p)){seek.path=p.sel.path.slice();seek.query='';seek.searchBase=null;filter=zero()}
  // After enrichment the target can move beyond the first page of results.
  splitList(matched(),'products',60,id)
  render()
  host=hostRows().find(el=>el.dataset.host===id)
 }
 if(!host)return
 inlinePanel={id,mode,anchor:host.dataset.host,scroll:inlinePanel?.scroll??$('view').scrollTop}
 if(mode==='atlas')setAtlasProduct(p)
 render()
 const pane=$('inlineInfo')
 if(!pane)return
 const anchor=pane.previousElementSibling
 const top=anchor.getBoundingClientRect().top,frame=$('view').getBoundingClientRect()
 if(top<frame.top||pane.getBoundingClientRect().bottom>frame.bottom)$('view').scrollTop+=top-frame.top-10
}
function closeInline(){
 if(!inlinePanel)return
 const {anchor,mode,scroll}=inlinePanel
 inlinePanel=null
 render()
 $('view').scrollTop=scroll
 const el=hostRows().find(el=>el.dataset.host===anchor)
 el?.querySelector(mode==='atlas'?'[data-a="sxAtlas"]':'[data-a="toMarket"]')?.focus({preventScroll:true})
 if(el&&el.getBoundingClientRect().top<$('view').getBoundingClientRect().top)el.scrollIntoView({block:'nearest'})
}
function mountInline(){
 if(!inlinePanel)return
 const {id,mode,anchor}=inlinePanel,p=byId(id),row=hostRows().find(el=>el.dataset.host===anchor)
 if(!row||!p){inlinePanel=null;return}
 row.classList.add('inspecting')
 const control=row.querySelector(mode==='atlas'?'[data-a="sxAtlas"]':'[data-a="toMarket"]')
 control?.setAttribute('aria-expanded','true')
 control?.setAttribute('aria-controls','inlineInfo')
 const peers=detailPool().filter(v=>v.id===id||p.sel.cv&&cvKey(v)===cvKey(p))
 const sample=mode==='market'&&peers.length>1?select('marketId','产区批次',peers.map(v=>[v.id,[v.sel.area.town||v.sel.area.county||v.origin,v.owner].filter(Boolean).join(' · ')||v.name]),id,false):''
 const region=mode==='atlas'
 const heading=region?'产区地图':'行情与卖点'
 const swap=region&&!regionalMapAvailable()?mapData().current?.p||p:p
 const targets=region?action('SwapMarket',swap.id,'看行情与卖点','text'):action('SwapAtlas',p.id,'看产区地图','text')
 const supplement=canLookup()?action('Supplement',swap.id,region?'补查产区':'补查行情'):''
 const header=`<div class="sx-line wrap inline-title"><h3>${icon(region?'MapPin':'LineChart')}${heading}</h3><span>${esc(swap.name)}</span>${sample}<span class="sx-spacer"></span>${supplement}${targets}${btn('detail','商品档案',swap.id,'text')}${action('HideInline','',icon('X'),'square','收起'+heading)}</div>`
 row.insertAdjacentHTML('afterend',`<section id="inlineInfo" aria-label="${heading}">${header}${region?renderAtlas():market(p)}</section>`)
}
