// Specific product evidence and generic reference foods must never share a measurement.
function nutritionRows(raw,p){
 const exact=objects(raw.nutrition?.products?.[p.id]).filter(r=>r.id===p.id&&r.name===p.name&&r.goods===p.goods&&['实测','标准','研究','品种资料','包装标示'].includes(r.kind))
 const reference=objects(raw.nutrition?.groups?.[p.goods]).filter(r=>!r.id&&r.goods===p.goods&&r.kind==='品类参考')
 const checked=rows=>rows.filter(r=>validUrl(r.url)&&asText(r.scope)&&asText(r.title)&&Array.isArray(r.items)&&r.items.length&&r.items.every(t=>Array.isArray(t)&&t.length===2&&t.every(x=>typeof x==='string'&&x.trim())))
 return {specific:checked(exact),reference:checked(reference)}
}
function nutrientIndexTerm(name){
 // Keep the sample description in the displayed metric. Only the search key
 // treats a tissue-specific assay as a match for the corresponding vitamin.
 const key=normTerm(name).replace(/^(?:(?:对照组|果肉|果汁|果皮|鲜样|干样|冻干样品|冻干粉|还原型|还原性|总))+(?=维生素|抗坏血酸)/,'')
 // A test report may prefix its metric with the variety or sample form.
 // Keep the full label on screen and normalize the chemical name for lookup.
 return /(?:维生素c|抗坏血酸|^(?:维c|vc))(?:$|[（(]|含量$|总量$)/.test(key)?'维生素c':key
}
function nutOrder(k){
 if(nutrientIndexTerm(k)==='维生素c')return 0
 const keys=['维生素C','蛋白质','膳食纤维','钙','钾','维生素A','铁','硒','维生素E','花青素','β-胡萝卜素','锌','多酚','能量（千卡）','碳水化合物','脂肪']
 const i=keys.findIndex(name=>k===name||k.startsWith(name+'（')||k===name+'总量')
 return i<0?keys.length:i
}
function nutrientNames(p){
 return uniq((p.composition?.specific||[]).flatMap(r=>r.items.map(x=>x[0])))
}
function nutrientList(items){
 return '<dl class="nutrition-values">'+items.map(([k,v])=>'<div><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>').join('')+'</dl>'
}
function nutrientPanel(row,compact=false){
 const names=row.items.slice().sort(([a],[b])=>nutOrder(a)-nutOrder(b))
 const kind=({实测:'样品实测',标准:'标准要求',研究:'研究数据',品种资料:'品种资料',包装标示:'包装标示',品类参考:'品类参考'})[row.kind]
 const category=row.kind==='品类参考'
 const n=compact?4:6,rest=names.slice(n)
 const dateLabel=row.scope.includes('营养品质鉴定报告')?'报告日期 ':'资料日期 '
 const source='<div class="nutrition-source">'+[esc(row.scope),category?esc(row.title):'',row.date?esc(dateLabel+row.date):'',link(row.url,'来源依据')].filter(Boolean).join('　')+'</div>'
 const group=k=>/维生素|抗坏血酸|叶酸|生育酚|烟酸|烟酰胺|核黄素|硫胺素|泛酸|胆碱|类胡萝卜素/.test(k)?'维生素及相关成分':
   /^(钙|钾|铁|钠|磷|镁|锌|铜|锰|硒|碘|氟|铬|钼)([（(]|$)/.test(k)?'矿物质':
   /氨酸|色氨|氨基酸|胱氨|酪氨/.test(k)?'氨基酸':
   /脂肪酸|脂类|脂肪|胆固醇|油酸|亚麻酸|EPA|DHA|酸（|:\d/.test(k)?'脂类及脂肪酸':'其他成分'
 const extra=rest.length?'<details class="nutrition-more"><summary>其余 '+rest.length+' 项成分</summary>'+
  uniq(rest.map(([k])=>group(k))).map(g=>'<h5>'+g+'</h5>'+nutrientList(rest.filter(([k])=>group(k)===g))).join('')+'</details>':''
 return '<div class="nutrition-report"><div class="nutrition-title"><b>'+kind+'</b><span title="'+esc(row.title)+'">'+esc(category?row.name:row.title)+'</span></div>'+
   source+nutrientList(names.slice(0,n))+extra+'</div>'
}
function listingMeasure(p,q){
 const records=p.composition?.specific
 if(!records?.length)return ''
 const tokens=nutritionQuery(q).map(nutrientIndexTerm)
 const display=(r,t)=>r.kind+' · '+t.join(' ')
 for(const r of records){
  const t=r.items.find(([k])=>tokens.includes(nutrientIndexTerm(k)))||
   r.items.find(([k])=>tokens.some(term=>term&&normTerm(k).includes(term)))
  if(t)return display(r,t)
 }
 if(seek.tab!=='nutrients')return ''
 return display(records[0],records[0].items.slice().sort(([a],[b])=>nutOrder(a)-nutOrder(b))[0])
}
const sellingCache=new WeakMap()
const evidenceKinds={award:'获奖记录',heritage:'非遗技艺',comparison:'同项对照',craft:'特色工艺',trait:'品种特色',taste:'风味质地',appearance:'辨识特征',sugar:'糖酸指标',shipping:'采后表现',nutrition:'成分指标'}
function sellingTraits(p){
 if(sellingCache.has(p))return sellingCache.get(p)
 if(p.lead?.ambiguous||p.lead?.otherCard||p.focusNote)return []
 const rows=[]
 const sources=p.featured?objects(p.featured.rows):currentRaw.nutrition?.featured?[]:['taste','sugar'].map(key=>({kind:key,field:key}))
 for(const r of sources){
  const label=evidenceKinds[r.kind]
  if(!label)continue
  const key=r.field
  if(key&&!['taste','appearance','sugar','shipping'].includes(key))continue
  const e=key?fieldRef(p,key):r.kind==='nutrition'?p.composition?.specific[r.panel]:r
  const pair=r.kind==='nutrition'?e?.items?.[r.item]:null
  const v=key?fieldValue(p,key):pair?e.kind+' · '+pair.join(' '):asText(r.text)
  if(!v||!e||!validUrl(e.url)||/单[果球瓜粒穗]重|待核|预防疾病|治疗|抗癌|增强免疫|降血/.test(v))continue
  rows.push({key,kind:r.kind,label,v,e})
 }
 sellingCache.set(p,rows)
 return rows
}
function priority(p){
 if(p.focusNote||p.lead?.ambiguous||p.lead?.otherCard)return -3
 if(!p.lead)return p.layers?-2:0
 return num(p.featured?.priority)??(p.lead.dimensions?0:-1)
}
function orderGoods(items){
 if(!currentRaw.nutrition?.featured)return items
 const by=seek.prioritySort||'recommended'
 const tie=(a,b)=>priority(b)-priority(a)||(b.lead?.dimensions||0)-(a.lead?.dimensions||0)
 if(by==='name')return items.sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true}))
 if(by==='evidence')return items.sort((a,b)=>(b.lead?.dimensions||0)-(a.lead?.dimensions||0)||tie(a,b))
 if(by==='nutrient')return items.sort((a,b)=>nutrientNames(b).length-nutrientNames(a).length||tie(a,b))
 return items.sort(tie)
}
function coreSelling(p,compact=false){
 const facts=sellingTraits(p)
 const records=p.composition?.specific||[]
 const refs=p.composition?.reference||[]
 if(!records.length&&!facts.length&&!refs.length)return ''
 const limit=compact?2:3
 const lines=facts.map(({key,kind,label,v,e})=>{
  const note=!key&&e.scope?'<small class="feature-scope">'+esc(e.scope+(e.date?' · '+e.date:''))+'</small>':''
  const proof=key?btn('fieldQuote','依据',JSON.stringify([p.id,key]),'sx-link',label+' · '+(e.title||e.source)):link(e.url,'依据')
  return '<div class="selling-line"><span>'+esc(label)+'</span><span>'+esc(v)+note+'</span>'+proof+'</div>'
 })
 const highlights=lines.slice(0,limit).join('')+(lines.length>limit?'<details class="nutrition-more"><summary>更多卖点 · '+(lines.length-limit)+'</summary>'+lines.slice(limit).join('')+'</details>':'')
 const differs=records.length>1&&nutrientNames(p).some(k=>new Set(records.flatMap(r=>r.items.filter(([key])=>k===key).map(t=>t[1]))).size>1)
 const reports=records.length?nutrientPanel(records[0],compact)+(records.length>1?
   '<details class="nutrition-more"><summary>其他来源与批次 · '+(records.length-1)+(differs?'　同项数值有差异':'')+'</summary>'+records.slice(1).map(r=>nutrientPanel(r,compact)).join('')+'</details>':''):''
 const compare=refs.length?'<details class="nutrition-reference"><summary>品类营养参考　'+esc(refs[0].name)+' · '+refs[0].items.length+' 项</summary><p>以下数值只适用于所列参考食物，不能代表本品种或到货批次。</p>'+refs.map(r=>nutrientPanel(r,compact)).join('')+'</details>':''
 if(!compact&&highlights&&records.length){
  return '<section class="core-selling core-columns">'+
   '<div class="core-highlights"><h3>核心卖点</h3>'+highlights+'</div>'+
   '<div class="core-nutrients"><h3>成分与营养<small>'+nutrientNames(p).length+' 项</small></h3>'+reports+compare+'</div></section>'
 }
 return '<section class="core-selling'+(compact?' core-inline':'')+'"><div class="spread"><h3>'+(highlights?'核心卖点':'成分资料')+'</h3>'+
 (records.length?'<small>成分与营养 · '+nutrientNames(p).length+' 项</small>':'')+'</div>'+highlights+reports+compare+'</section>'
}
function compositionCompare(list){
 const nutrients=uniq(list.flatMap(nutrientNames)).sort((a,b)=>nutOrder(a)-nutOrder(b))
 return nutrients.map(k=>[k,p=>uniq((p.composition?.specific||[]).flatMap(r=>r.items.filter(pair=>pair[0]===k).map(pair=>pair[1]+'（'+r.kind+' · '+r.scope+(r.date?' · '+r.date:'')+'）'))).join(' / ')])
}
