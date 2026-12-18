const layerTitles={event:'动态',organisation:'相关单位',base:'基础资料',origin:'产区',variety:'品种线索',taste:'风味',season:'时令',price:'行情',shipping:'储运'}
const leadTitles={taste:'口感与香气',appearance:'外观与果肉',sugar:'糖酸指标',spec:'规格',origin:'产地',season:'采收与上市',maturity:'熟期描述',harvestNote:'采收特点',shipping:'储运',comparison:'同文比较',breeding:'选育与试种',cultivation:'栽培特点',production:'基地与规模',honor:'荣誉与认证',organisation:'相关单位',event:'动态',context:'相关报道'}
Object.assign(leadTitles,{registered:'品种与原料',traits:'产品特征',regionalRef:'关联产区',registry:'公告名录'})
const titleFor=(p,k)=>p.lead&&leadTitles[k]||layerTitles[k]||k
const fieldValue=(p,k)=>asText(p.layers?.[k]?.value)
const fieldRef=(p,k)=>p.evidence[p.layers?.[k]?.index]
const fullLookup=spec=>spec.section==='pick'&&!spec.productId&&((!spec.path.length&&spec.query==='全部食材')||(spec.path.length>0&&spec.path.length<=3&&(!spec.query||spec.query===spec.path.at(-1))))
function fieldQuote(p,k){
 const v=fieldRef(p,k)
 if(!v)return ''
 const context=leadContext(p,v)
 const extra=context&&!v.text.includes(context.place)?'<p>同段摘录　'+esc(context.text)+'</p>':''
 return '<article class="layer-text"><b>'+esc(titleFor(p,k))+'　'+esc(fieldValue(p,k))+'</b><p>'+esc(v.text)+'</p>'+extra+'<small>'+esc([v.role,v.source,v.date||'发布日期待核',v.paragraph&&v.paragraph!=='0'&&'原文行 '+v.paragraph].filter(Boolean).join(' · '))+'　'+link(v.url,v.title)+'</small></article>'
}
function layerSummary(p){
 if(!p.layers)return ''
 if(p.lead)return leadSummary(p)
 return '<section class="layer-summary"><div class="sx-line wrap"><b>分区参考</b><span>各字段可以来自不同品种、产区或年份。采购前需另核实同一批次。</span></div><div class="sx-line wrap">'+
 Object.entries(layerTitles).filter(([k])=>k!=='base').map(([k,t])=>{
  const value=fieldValue(p,k)
  return value?btn('fieldQuote',esc(t+'　'+value),JSON.stringify([p.id,k]),'sx-chip'):badge(t+'待补')
 }).join('')+'</div></section>'
}
function layerDialog(id,k){
 const p=byId(id)
 if(!p||!fieldRef(p,k))return
 pop(p.name+' · '+titleFor(p,k),'<div class="sx-proof">'+fieldQuote(p,k)+'</div>',btn('detail','返回商品档案',id)+btn('close','完成','','btn primary'),'wide')
}
function layerToolbar(all){
 if(!currentRaw.catalogue||!['list','reference','supplier','quoted',...discoveryTabs].includes(seek.tab))return ''
 if(currentRaw.catalogue.discovery)return discoveryToolbar(all)
 const base=all.filter(p=>p.layers)
 const choices=[['list','全部',all.length],['reference','基础资料',base.length],['supplier','通过核样',all.length-base.length],['quoted','有报价',all.filter(p=>latest(p)!=null).length]]
 return '<div class="sx-line wrap layer-toolbar"><div class="gh-periods">'+choices.map(([k,t,n])=>action('Tab',k,t+' '+n,'navbtn '+(seek.tab===k?'on':''))).join('')+'</div></div>'
}
function seasonCell(p,term,meta){
 const maturity=fieldValue(p,'maturity')
 const text=term?term.replace(/^时令\s*·\s*/,''):maturity
 const field=p.lead&&text
 const value=field?text:term?text:p.layers?'待补':phase(p)
 const title=[p.name,text||meta].filter(Boolean).join(' · ')
 const button=field?btn('fieldQuote',esc(value),JSON.stringify([p.id,term?'season':'maturity']),'sx-link',title):btn('sxProof',esc(value),p.id,'sx-link',title)
 const note=term?'':p.lead?(maturity?'熟期参考':p.lead.archive?'历史补回':'未核样'):meta
 return '<div class="layer-clip season-cell">'+button+(note?'<small>'+esc(note)+'</small>':'')+'</div>'
}
function layerProductList(rows){
 const slice=splitList(rows,'products')
 const focus=!!currentRaw.nutrition?.featured&&!!currentRaw.catalogue.discovery
 const ranked=focus&&seek.path.length===3&&(!seek.prioritySort||seek.prioritySort==='recommended')&&!filter.sort&&!['fresh','supplemented'].includes(seek.tab)
 const data=slice.items.map((p,i)=>{
  const price=latest(p),spec=p.market.spec
  const taste=fieldValue(p,'taste')||p.q.textures.join('、')
  const term=fieldValue(p,'season')
  const meta=p.lead?p.lead.stage:p.layers?'分区参考':'通过核样'
  return '<div class="columns item layered" data-row="'+esc(p.id)+'" data-host="'+esc(p.id)+'">'+
   '<label class="tick"><input aria-label="对比'+esc(p.name)+'" type="checkbox" data-check="'+esc(p.id)+'" '+(comp.has(p.id)?'checked':'')+'></label>'+
   btn('detail',(ranked?'<span class="feature-number">'+(priority(p)>0?String(slicePage*60+i+1).padStart(2,'0'):'')+'</span>':'')+product(p,place(p),focus&&seek.path.length<3),p.id,'pbtn',uniq([p.name,p.goods,place(p),meta].filter(Boolean)).join(' · '))+
   (p.lead?leadCell(p):'<div class="layer-clip" title="'+esc([variety(p),taste].filter(Boolean).join(' · '))+'"><span>'+esc(fieldValue(p,'variety')||p.owner||'品种待补')+'</span><small>'+esc(taste||'风味待补')+'</small></div>'+
   '<div class="layer-clip">'+(price==null?'<span class="sx-muted">'+(fieldValue(p,'price')?'口径待核':'待补')+'</span>':btn('toMarket',money(price),p.id,'sx-link',spec))+'<small>'+esc(price!=null?md(p.market.series.at(-1).date)+' · '+p.market.series.length+' 天':meta)+'</small></div>')+
   seasonCell(p,term,meta)+inspectTools(p,true)+'</div>'
 }).join('')
 const nameLabel=ranked?'<span class="rank-heading">顺位</span>品种与产地':'商品与产地'
 const progress=slice.items.every(p=>p.lead)?'资料进度':'进度 / 批发价'
 return (focus?'<div class="feature-table">':'')+'<div class="columns labels"><div></div><div>'+nameLabel+'</div><div>'+(focus?'选品理由与依据':'品种 / 风味与依据')+'</div><div>'+progress+'</div><div>时令参考</div><div>操作</div></div>'+data+slice.buttons+(focus?'</div>':'')+
 '<div class="sx-bottom">共 '+rows.length+' 条　·　线索按分区和名称归并，品种别名可能重复。批发市场均价不计入到货成本。</div>'
}
function coverageTable(match){
 const c=currentRaw.catalogue
 if(!c)return ''
 const rows=c.coverage.filter(v=>match(...v.path,v.query))
 return '<p class="sx-muted">已检索 '+c.counts.searched+' / '+c.coverage.length+' 个分区。候选按分区内名称去重。后六列为分区参考，不能直接用于具体品种。点击蓝色项目查看原文。</p>'+
 '<table class="layer-table"><thead><tr><th>分区 · '+rows.length+'</th><th>候选</th><th>搜索命中</th><th>摘录</th><th>品种</th><th>产地</th><th>风味</th><th>时令</th><th>行情</th><th>储运</th></tr></thead><tbody>'+
 rows.map(v=>'<tr><td>'+ (v.id?btn('detail',esc(v.path[2]),v.id,'sx-link'):esc(v.path[2]))+'<small>'+esc(v.path.slice(0,2).join(' / '))+'</small></td><td>'+esc(v.candidates??'—')+'</td><td title="'+esc(v.query)+'">'+esc(v.error||v.hits)+'</td><td>'+v.sources+'</td>'+
 ['variety','origin','taste','season','price','shipping'].map(k=>'<td>'+(v.fields.includes(k)?btn('fieldQuote',k==='price'&&latest(byId(v.id))==null?'线索':'有',JSON.stringify([v.id,k]),'sx-link',v.path[2]+' · '+layerTitles[k]):'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
function audienceRows(match){
 const list=objects(currentRaw.catalogue?.audience).filter(r=>match(r.market,r.category,r.text,r.title))
 return '<p class="sx-muted">城市与品类的公开报道按原文列出。缺少同口径样本的报道不会生成偏好分。</p>'+list.map(v=>
  '<article class="review-doc"><b>'+esc(v.market+' · '+v.category)+'　'+link(v.url,v.title)+'</b><small>'+esc([v.site,v.date].filter(Boolean).join('　'))+'</small><p>'+esc(v.text)+'</p></article>').join('')
}
function layerStatus(){
 const c=currentRaw.catalogue?.counts
 if(!c)return ''
 return '<div class="sx-line wrap lookup-status" role="status"><span>全局检索完成　'+c.items+' 个分区有资料 · '+c.season+' 个有时令参考 · '+c.weeklyPrices+' 个有批发报价</span></div>'
}
