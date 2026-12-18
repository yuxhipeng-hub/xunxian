// 数据适配与业务规则。纯函数，不依赖页面。
const asText=v=>typeof v==='string'||typeof v==='number'?String(v).trim():''
const arr=v=>Array.isArray(v)?v:[]
const objects=v=>arr(v).filter(o=>o&&typeof o==='object')
const strings=v=>arr(v).map(asText).filter(Boolean)
const num=(v,max=1e7)=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=max?v:null
const validDate=d=>typeof d==='string'&&/^\d{4}-\d\d-\d\d$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d
const date=v=>validDate(asText(v).slice(0,10))?asText(v).slice(0,10):''
const day=(d,n)=>new Date(Date.parse(d)+n*86400000).toISOString().slice(0,10)
const gap=(a,b)=>Math.round((Date.parse(a)-Date.parse(b))/86400000)
const today=()=>new Date(Date.now()+8*3600000).toISOString().slice(0,10)
const md=d=>d?d.slice(5).replace('-','/'):'待核'
const span=(a,b)=>a&&b?md(a)+' – '+md(b):'日期待补'
const uniq=a=>[...new Set(a.filter(Boolean))]
const sum=a=>a.reduce((s,n)=>s+n,0)
const hash=s=>{let h=2166136261;for(const c of s){h=Math.imul(h^c.charCodeAt(0),16777619)}return (h>>>0).toString(36)}
function legacy(raw){
 const ai=Array.isArray(raw.docs)
 const docs=new Map(objects(ai?raw.docs:raw.items).map(p=>[p.id,p]))
 return objects(raw.targets).map((t,i)=>{
  const doc=docs.get(ai?t.id:t.articles?.[0])||{}
  const product=asText(t.product)||'待归类',label=asText(t.variety)
  const citrus=/柑|橙|橘|桔|柚|柠檬|红美人|爱媛|金柑/.test(product)
  const sub=citrus?'柑橘':product
  const goods=(product==='柑橘'&&label==='红美人')?'红美人':product
  const evidence=objects(t.proofs).map(p=>{
    const src=docs.get(p.source)||doc
    return {title:src.title,source:src.site,date:src.published||src.stamp,url:src.url,paragraph:p.paragraph,text:p.text,role:p.role}
  })
  let varieties=product==='草莓'?label.split(/[、,，]/).filter(Boolean):label==='卡拉红肉脐橙'?[label]:[]
  // 只有同一来源、同一段明确提及该主体且给出主栽品种的记录才补入。
  const named=evidence.find(p=>p.url&&p.paragraph&&p.text?.includes('品种以爱媛28号为主')&&
    t.owner&&evidence.some(v=>v.url===p.url&&v.paragraph===p.paragraph&&v.text?.includes(t.owner)))
  if(goods==='红美人'&&named)varieties=['爱媛28号']
  return {id:ai?'web-'+hash(JSON.stringify([doc.url,t.product,t.owner,t.district,t.town,t.village,i])):asText(t.id),
    name:goods,sub,goods,varieties,alias:label,category:'水果',origin:[t.province,t.district].filter(Boolean).join(' · '),
    address:t.geo?.address||t.address||t.location,province:t.province,owner:t.owner,advice:t.warning||strings(t.reasons).join('，'),stage:t.stage,evidence,
    ref:t.fingerprint||doc.url}
 })
}
function normalize(raw){
 if(!raw||(!Array.isArray(raw.products)&&!Array.isArray(raw.targets)))throw Error('需要包含 products 或 targets 数组的 JSON 文件。')
 const native=Array.isArray(raw.products)
 const asOf=date(raw.asOf)||date(raw.referenceDate)||date(raw.generated)||today()
 const seen=new Set(),focusIds=new Set(arr(raw.nutrition?.focusIds)),revisitIds=new Set(arr(raw.nutrition?.revisitIds))
 const deepIds=new Set(arr(raw.nutrition?.deepIds))
 const products=(native?raw.products:legacy(raw)).map((p,i)=>{
  const id=asText(p?.id),name=asText(p?.name)
  if(!id||!name||seen.has(id))throw Error('第 '+(i+1)+' 项缺少商品名称、编号或编号重复。')
  seen.add(id)
  const q=p.quality||{},m=p.market||{},w=p.window||{},s=m.sentiment||{}
  const from=date(w.start),to=date(w.end),review=date(w.review)
  if((w.start&&!from)||(w.end&&!to)||(w.review&&!review)||(from&&to&&from>to))throw Error(name+' 的上架排期有误，请按年-月-日填写。')
  const series=objects(m.series).map(v=>({date:date(v.date),price:num(v.price),url:asText(v.url)})).filter(v=>v.date&&v.price!==null).sort((a,b)=>a.date.localeCompare(b.date))
  if(uniq(series.map(x=>x.date)).length!==series.length)throw Error(name+' 的同口径报价日期重复。')
  const poll=['positive','neutral','negative'].map(k=>num(s[k]))
  const evidence=objects(p.evidence).filter(v=>asText(v.text)).map(v=>({title:asText(v.title),source:asText(v.source),date:date(v.date),url:asText(v.url),paragraph:asText(v.paragraph),text:asText(v.text),role:asText(v.role)}))
  const hasBasis=!!(asText(m.spec)&&asText(m.source))
  const sel=selectionData(p,native&&raw.demo===true,asOf.slice(0,4))
  sel.regions=strings(p.regionalPath).filter(s=>/^\d{6}$/.test(s))
  sel.moreRegions=(Array.isArray(p.regionalAlternates)?p.regionalAlternates:[]).filter(t=>Array.isArray(t)&&t.length>0&&t.length<=3&&t.every(s=>/^\d{6}$/.test(s)))
  sel.revisited=revisitIds.has(id)
  sel.deep=deepIds.has(id)
  const mask=raw.nutrition?.integrity?.[id]
  if(p.lead&&Number.isInteger(mask)&&mask>=0&&mask<=31)sel.integrity=mask
  sel.depth=(Array.isArray(raw.nutrition?.depth?.[id])?raw.nutrition.depth[id]:[]).filter(r=>Array.isArray(r)&&r.length===5&&validUrl(r[4]))
  sel.institutions=sel.depth.filter(r=>['生产经营单位','申请机构','名录经营单位'].includes(r[0])).map(r=>r[1])
  const rel=raw.nutrition?.verifiedAliases?.[id]
  if(rel&&p.lead&&rel.name===name&&rel.goods===p.goods&&!p.lead.ambiguous&&!p.lead.otherCard){
   const links=objects(rel.items).filter(r=>r.alias&&validUrl(r.url))
   sel.aliases=uniq([...sel.aliases,...links.map(r=>r.alias)])
   p={...p,lead:{...p.lead,nameSources:[...objects(p.lead.nameSources),...links]}}
  }
  const composition=typeof nutritionRows==='function'?nutritionRows(raw,{id,name,goods:asText(p.goods)||name}):null
  if(composition?.specific.length){
   const tags=nutrientNames({composition}).map(nutrientIndexTerm)
   if(tags.includes('维生素c'))tags.push('维c','vc','抗坏血酸')
   sel.nutrientTerms=tags
  }
  const feature=raw.nutrition?.featured?.[id]
  const featured=feature&&feature.name===name&&feature.goods===p.goods?feature:null
  return {id,name,sel,composition,featured,focusNote:asText(raw.nutrition?.focusNotes?.[id]),focusId:focusIds.has(id),lead:p.lead||null,layers:p.layers||null,referenceMonths:listMonths(p.referenceMonths),category:asText(p.category)||'待归类',sub:asText(p.sub)||'待归类',goods:asText(p.goods)||name,alias:asText(p.alias),
   varieties:uniq([sel.cv,...strings(p.varieties)]),origin:asText(p.origin),province:asText(p.province),owner:asText(p.owner),address:asText(p.address),ref:asText(p.ref),
   stage:asText(p.stage),advice:asText(p.advice),evidence,
   q:{sweet:num(q.sweet,5),acid:num(q.acid,5),aroma:num(q.aroma,5),juice:num(q.juice,5),brix:num(q.brix,100),textures:strings(q.textures),basis:asText(q.basis),batch:asText(q.batch),date:date(q.date)},
   w:{start:from,end:to,review,reason:asText(w.reason),check:asText(w.check),source:asText(w.source),confirmed:w.confirmed===true},
   market:{spec:asText(m.spec),source:asText(m.source),series:hasBasis?series:[],url:asText(m.url),
    sentiment:poll.every(v=>Number.isInteger(v))&&sum(poll)>0&&asText(s.source)?{counts:poll,source:asText(s.source),url:asText(s.url),from:date(s.from),to:date(s.to),
      topics:objects(s.topics).filter(t=>asText(t.name)&&num(t.count)!==null&&t.count<=sum(poll)).map(t=>({name:asText(t.name),count:t.count,tone:asText(t.tone),review:asText(t.review),action:asText(t.action)}))}:null},
   cost:num(p.cost),temp:asText(p.temp),city:asText(p.city)}
 })
 return {asOf,directory:buildDirectory(products,raw.catalog),demo:native&&raw.demo===true,products,
  label:native?asText(raw.label)||'导入数据':raw.docs?'DeepSeek 线索':'栏目采集线索',
  version:asText(raw.version)||asText(raw.generated),bundles:native?objects(raw.bundles):[]}
}
function windowState(p,d){
 const w=p.w
 if(w.review&&(!w.end||w.end<d)&&gap(w.review,d)<=7)return {type:'返场复核',due:w.review,desc:w.check||'复查上次退出原因，确认新批样品'}
 if(!w.start||!w.end)return {type:'窗口待核',due:'',desc:'补齐计划上市与下市日期'}
 if(w.start>d)return {type:gap(w.start,d)<=7?'即将上市':'待上市',due:w.start,desc:w.check||'联系产地，确认普通批次与寄样时间'}
 if(w.end<d)return {type:'已下市',due:w.review,desc:w.check||'补充下市原因与下次复核日期'}
 if(gap(w.end,d)<=7)return {type:'即将下市',due:w.end,desc:w.check||'核实尾批品质、余量和替代品'}
 return {type:'窗口内',due:w.end,desc:w.check||'核实可发量与批次口感'}
}
function bundleCheck(b,get){
 const entries=b.items.map(i=>({p:get(i.id),kg:i.kg})), ps=entries.map(x=>x.p)
 const unknown=ps.some(p=>!p?.w.start||!p?.w.end)
 const start=unknown?'':ps.map(p=>p.w.start).sort().at(-1)
 const end=unknown?'':ps.map(p=>p.w.end).sort()[0]
 const total=entries.length&&entries.every(x=>x.p?.cost!=null)?sum(entries.map(x=>x.p.cost*x.kg)):null
 const errors=[]
 if(ps.length<2)errors.push('至少选择两款商品')
 if(ps.some(p=>!p))errors.push('有商品已不在当前数据中，请替换')
 if(unknown)errors.push('有商品未填完整的上下架日期')
 else if(start>end)errors.push('商品的上架日期没有交集')
 else if(b.target&&(b.target<start||b.target>end))errors.push('目标日期不在共同上架期内')

 if(!b.target)errors.push('选择目标日期后核对最佳赏味期')
 else for(const p of ps.filter(Boolean)){
  const issue=seasonalCheck(p,b.target)
  if(issue)errors.push(p.name+' · '+issue)
 }
 if(uniq(ps.map(p=>p?.city)).length>1)errors.push('到货城市不一致')
 if(uniq(ps.map(p=>p?.temp)).length>1)errors.push('温区不同，需确认分装或换品')
 if(ps.some(p=>!p?.city||!p?.temp))errors.push('到货城市或温区待核')
 if(total==null)errors.push('有商品缺到货成本')
 else if(b.budget!=null&&total>b.budget+1e-6)errors.push('超出预算 ¥'+(total-b.budget).toFixed(2))
 if(ps.some(p=>!p?.w.confirmed))errors.push('部分日期为计划，需复核实际供货')
 return {start,end,total,errors}
}

