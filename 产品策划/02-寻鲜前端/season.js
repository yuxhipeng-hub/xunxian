function peakLabel(p,mo=seek.month){
 const a=p.sel
 return a.peakOk?monthText(a.peak):a.peak.length?'依据待核':'待核'
}

function renderSeason(){
 const n=pendingCount()
 head('赏味日历',seek.schedule?`截至 ${dt(db.asOf)} · 未来 7 天及逾期复核`:`${yearNow()} 年 · 按产区区分最佳赏味、采收和供应`)
 const tabs=workTabs([['taste','全年赏味'],['plan','上下架与返场',n||null]],seek.schedule?'plan':'taste','sxSchedule')
 const tools=seek.schedule?btn('timeline',seek.timeline?icon('ListChecks')+'复核清单':icon('CalendarDays')+'28 天时间轴','','gh-refresh'):action('ForMonth','',seek.month+' 月选品'+icon('ChevronRight'))
 return `${workspaceTop()}<div class="sx-line sx-tabs desk-tabs">${tabs}<span class="sx-spacer"></span>${lookupTools()}${tools}</div>
 <div id="seasonBody">${seek.schedule?scheduleTimeline():seasonMatrix()}</div>`
}
function seasonMatrix(){
 const all=findForRank()
 const fits=all.filter(p=>phase(p)==='最佳赏味')
 const only=all.filter(p=>phase(p)==='仅有供应')
 const unknown=all.filter(p=>phase(p)==='赏味待核')
 const refs=all.filter(p=>p.referenceMonths.includes(seek.month))
 const groups={all,peak:fits,supply:only,pending:unknown,reference:refs}
 const rows=groups[seek.seasonTab].slice().sort((a,b)=>Number(phase(b)==='最佳赏味')-Number(phase(a)==='最佳赏味')||Number(phase(b)==='仅有供应')-Number(phase(a)==='仅有供应'))
 const band=atlasD3.scaleBand().domain(months).range([0,100]).paddingInner(.08)
 const monthBtns=months.map(m=>action('SetMonth',m,`<b>${m} 月</b><small>${currentRaw.catalogue?all.filter(p=>p.referenceMonths.includes(m)).length+' 参考':all.filter(p=>phase(p,m)==='最佳赏味').length+' 款'}</small>`,'sx-monthbtn'+(seek.month===m?' is-on':''))).join('')
 const tab=[['all','全部记录'],['peak','最佳赏味'],['supply','仅有供应'],...(currentRaw.catalogue?[['reference','当月参考']]:[]),['pending','赏味待核']].map(([k,t])=>`<button data-a="sxSeasonTab" data-k="${k}" aria-pressed="${seek.seasonTab===k}">${t}<span>${groups[k].length}</span></button>`).join('')
 const slice=splitList(rows,'season',45)
 const chart=slice.items.map(p=>{
  const a=p.sel,ph=p.referenceMonths.includes(seek.month)?'时令参考':phase(p)
  const bars=months.map(m=>{
   const peak=a.peakOk&&a.peak.includes(m),supply=a.supply.includes(m),harvest=a.harvest.includes(m)
   const ref=p.referenceMonths.includes(m)
   const t=[ref?fieldValue(p,'season'):'',peak?'最佳赏味':'',supply?'可供':'',harvest?'采收':''].filter(Boolean).join(' · ')||'暂无记录'
   return `<button type="button" data-a="sxSetMonth" data-k="${m}" title="${m} 月 · ${esc(t)}" aria-label="${m} 月 · ${t}" class="${peak?'peak':supply?'supply':ref?'refmonth':''}${m===seek.month?' selected':''}" style="left:${band(m)}%;width:${band.bandwidth()}%">${harvest?'<i></i>':''}</button>`
  }).join('')
  return `<div class="sx-seasonrow" data-host="${esc(p.id)}">${action('Proof',p.id,product(p,place(p)),'pbtn')}<div class="sx-bars">${bars}</div>${action('Proof',p.id,tag(ph),'sx-phase')}</div>`
 }).join('')
 return `<div class="sx-monthgrid">${monthBtns}</div>
 <div class="sx-line sx-tabs"><div class="gh-modes">${tab}</div></div>
 <div class="sx-key"><span><i class="peak"></i>最佳赏味</span><span><i class="supply"></i>仅有供应</span><span><i class="harvest"></i>采收</span>${currentRaw.catalogue?'<span><i class="refmonth"></i>时令参考，未核实本年批次</span>':'<span>空格表示无对应记录</span>'}</div>
 <div class="sx-seasonrow sx-labels"><span>商品与产区</span><div class="sx-monthaxis">${months.map(m=>`<span class="${m===seek.month?'active':''}">${m}</span>`).join('')}</div><span>${seek.month} 月状态</span></div>
 ${slice.buttons}${chart||(all.length?empt('没有符合条件的商品','可以切换月份或查看全部记录。'):noProducts())}
 ${slice.buttons}<div class="sx-bottom">分区参考取自原文，可能涉及不同产地或年份。仅当年同产区已核实的最佳赏味期进入推荐。</div>`
}
function proofPhotos(p){
 return p.sel.images.map((im,i)=>`<button type="button" data-a="sxPhoto" data-k="${esc(JSON.stringify([p.id,i]))}" class="sx-photo"><img alt="${esc(im.caption||im.kind)}" src="${im.data}"><span>${esc(im.kind||'查看图片')}</span></button>`).join('')
}
function showPhoto(id,index){
 const p=byId(id),im=p?.sel.images[index]
 if(!im)return
 const ref=source(p,im.sourceId)
 pop(im.kind||'商品图片',`<img class="sx-original" alt="${esc(im.caption)}" src="${im.data}"><p>${esc(im.caption)}　${esc(im.rights)}　${link(ref?.url,'图片来源')}</p>`,reasonBtn(p.id,'返回依据'),'wide')
}
function terroirText(p){
 if(fieldRef(p,'origin'))return fieldQuote(p,'origin')
 const tr=p.sel.terroir
 return tr.length?tr.map(t=>`<p><b>${esc(t.factor)}</b>　${esc(t.detail)} ${t.ok?'':badge('待核')}</p>`).join(''):'<p>暂无该产区的禀赋依据。需核对当地条件与品种表现。</p>'
}
function profileAddition(p){
 const a=p.sel
 return `<div class="sx-profile-extra"><div class="sx-line"><h3>原生禀赋与赏味</h3><span class="sx-spacer"></span>${reasonBtn(p.id)}${action('Atlas',p.id,'产区地图'+icon('ChevronRight'))}</div>
 <div class="sx-line wrap">${badge('最佳赏味 · '+peakLabel(p),currentPhase(p)==='最佳赏味'?'positive':'')}${badge('采收 · '+monthText(a.harvest))}${badge('供应 · '+monthText(a.supply))}${esc(a.method)}</div>
 ${terroirText(p)}${a.images.length?`<div class="sx-line wrap">${proofPhotos(p)}</div>`:''}</div>`
}
function showProof(id){
 const p=byId(id),a=p.sel
 let results=rankedData([p],cvKey),entry
 if(ranking()){
  results=rankedData(findForRank(),cvKey,seek.basis)
  entry=results.ranked.find(g=>g.rows.some(r=>r.p.id===id))
 }
 if(inlinePanel?.mode==='atlas'&&seek.areaCv!=='*'){
  results=mapData().scores||results
  entry=results.ranked.find(g=>g.rows.some(r=>r.p.id===id))
 }
 const records=entry?.rows||[results.unranked.find(v=>v.p.id===id)||evaluateSelection(p,results.basis)]
 const missing=records[0].missing
 const summary=missing.length?`<div class="note alert">未入榜　${esc(missing.join(' · '))}</div>`:
  `<div class="sx-formula"><div class="spread"><h3>${entry?entry.rows.length+' 条合格记录均分':'批次得分'}</h3><strong>${(entry?.points??records[0].points).toFixed(1)}</strong></div>
   ${records.map(r=>`<div class="sx-proofrow"><b>${esc(place(r.p))} · ${r.points.toFixed(1)}</b><small>${r.parts.map((v,i)=>r.weights[i]?facs[i]+' '+round1(v)+' × '+Math.round(1000*r.weights[i]/sum(r.weights))/10+'%':'').filter(Boolean).join('　')}</small>${r.p.id!==id?action('Proof',r.p.id,'查看此批依据'):''}</div>`).join('')}</div>`
 const prefs=records.find(r=>r.p.id===p.id)?.options||[]
 const factors=(seek.tags.length?seek.tags:uniq(prefs.map(v=>v.tag)).slice(0,6)).map(t=>{
  const opts=prefs.filter(v=>v.tag===t)
  return badge(t+' '+(opts.length?round1(avg(opts.map(v=>v.value)))+' · '+sum(opts.map(v=>v.n))+' 份':'待核'))
 }).join('')
 const references=p.layers?p.evidence.map(v=>'<article><b>'+esc(v.role)+'</b>　'+esc(v.date||'日期待核')+'<p>'+esc(v.text)+'</p>'+link(v.url,v.title)+'</article>').join(''):a.sources.map(v=>`<article><div class="spread"><b>${esc(v.title)}</b><small>${esc(v.date)}</small></div><p>${esc(v.excerpt)}</p>${link(v.url,'查看原文')}</article>`).join('')
 const ph=phase(p)
 pop('选品依据',`<div class="sx-proof"><div class="sx-line">${product(p,place(p))}<span class="sx-spacer"></span>${db.demo?badge('演示数据'):''}</div>
 <p>${crumbs([...a.path,a.cv||'品种待核'])}</p>
 ${layerSummary(p)}${summary}
 <div class="sx-proofgrid"><section><h3>客群与品鉴</h3><p>${esc(seek.market)} · ${esc(seek.mode)} · ${esc(a.metrics.basis||'评测口径待核')} · ${a.metrics.n||'暂无'} 份批次样本</p><div class="sx-line wrap">${factors||'暂无客群样本'}</div><p>感知甜度 ${score(p.q.sweet)}　${p.q.brix==null?'折光值待测':p.q.brix+' °Bx'}　${esc(p.q.textures.join(' · '))}</p></section>
 <section><h3>${seek.month} 月　${tag(ph)}</h3><p>最佳赏味　${peakLabel(p)}　　采收　${monthText(a.harvest)}</p><p>供应　${monthText(a.supply)}　　${esc(a.method||'栽培方式待核')}</p><p>${esc(a.peakNote)}</p></section></div>
 <h3>原生禀赋</h3>${terroirText(p)}
 ${a.images.length?`<h3>商品与包装</h3><div class="sx-line wrap">${proofPhotos(p)}</div>`:''}
 <h3>可核查来源</h3>${references||'<p>暂无可用于排名的来源。可进入商品档案查阅原始线索。</p>'}</div>`,
 btn('detail','商品档案',id)+btn('toMarket','行情与卖点',id)+action('CalendarFor',id,'全年赏味','btn')+action('Atlas',id,'产区地图'+icon('MapPin'),'btn primary'),'wide')
}

