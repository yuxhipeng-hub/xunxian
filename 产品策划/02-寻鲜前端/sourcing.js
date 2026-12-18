// 所有排名都从当前快照计算。未勾选的维度、其他地区的偏好、缺少来源的分值不充当买手证据。
const months=Array.from({length:12},(_,i)=>i+1)
const areas=['province','city','county','town','village'],areaNames=['省份','城市','区县','乡镇','村']
const markets=['江浙沪','北京','上海','广州','江苏','浙江','通用','北上广']
const tagGroups={
 '风味口感':['清甜','酸甜平衡','浓香','细腻化渣','脆爽','多汁','少籽'],
 '养生关注':['养生关注','配料简单','应季鲜食','可追溯','少加工'],
 '高端体验':['原生风味','地方特色','礼赠包装','规格均匀','稀缺品种'],
 '家庭与履约':['亲子分享','小份装','方便剥食','到货稳定','包装减量']
}
const scoreModes={'综合匹配':[40,25,25,10],'口味优先':[45,35,15,5],'禀赋优先':[30,20,40,10],'到货优先':[30,20,20,30]}
const facs=['客群偏好','批次品鉴','原生禀赋','到货表现']
const listMonths=v=>months.filter(n=>arr(v).includes(n))

function monthText(ns){
 const ranges=listMonths(ns).reduce((out,m)=>{
  if(out.at(-1)?.[1]===m-1)out.at(-1)[1]=m
  else out.push([m,m])
  return out
 },[])
 if(!ranges.length)return '待核'
 if(ranges.length===1&&ranges[0][1]-ranges[0][0]===11)return '全年'
 if(ranges.length>1&&ranges[0][0]===1&&ranges.at(-1)[1]===12)ranges[0][0]=ranges.pop()[0]
 return ranges.map(([a,b])=>a===b?String(a):a+(a>b?'–次年':'–')+b).join('、')+'月'
}
function seasonalCheck(p,day){
 const a=p.sel
 if(!a.cv)return '品种待核'
 if(!a.peakOk||day.slice(0,4)!==a.year)return '赏味期待核'
 if(!a.peak.includes(Number(day.slice(5,7))))return '不在最佳赏味期'
 if(!a.area.province||!a.terroir.some(t=>t.ok))return '原生禀赋待核'
 return ''
}
const areaParts=p=>areas.map(k=>p.sel.area[k]).filter(Boolean)
const place=p=>areaParts(p).length>1?areaParts(p).join(' · '):p.origin||p.address||p.sel.area.province||'产区待核'
const source=(p,key)=>p.sel.sources.find(s=>s.id===key)
const scoreValid=v=>num(v,100)!=null
function selectionData(p,demo,yr){
 const s=p.selection||{},a=s.area||{},m=s.metrics||{}
 const sources=objects(s.sources).map(v=>({id:asText(v.id),title:asText(v.title),date:date(v.date),excerpt:asText(v.excerpt),url:asText(v.url)}))
   .filter(v=>v.id&&v.title&&v.excerpt&&(demo||validUrl(v.url)&&v.date))
 const has=id=>sources.filter(v=>v.id===asText(id)).length===1
 const area=Object.fromEntries([...areas,'code','precision'].map(k=>[k,asText(a[k])]))

 area.province ||= asText(p.province)
 // 兼容当前桌面端已分隔的省市县名称。地址原文不参与推断乡镇和坐标。
 const parts=asText(p.origin).split('·').map(s=>s.trim())
 if(!area.city&&!area.county&&!area.town&&parts[0]===area.province&&parts.length===3&&/(市|自治州|地区|盟)$/.test(parts[1])&&/[县区旗市]$/.test(parts[2])){
  area.city=parts[1];area.county=parts[2]
 }

 const provincePoint=p.layers&&Array.isArray(a.provincePoint)&&a.provincePoint.length===2&&a.provincePoint.every(Number.isFinite)?a.provincePoint:null
 if(provincePoint)area.precision='省'
 const coord=provincePoint|| (Number.isFinite(a.lng)&&Number.isFinite(a.lat)&&a.lng>=70&&a.lng<=140&&a.lat>=3&&a.lat<=55&&area.precision?[a.lng,a.lat]:null)
 const terroir=objects(s.terroir).filter(v=>asText(v.factor)&&asText(v.detail)).map(v=>({factor:asText(v.factor),detail:asText(v.detail),sourceId:asText(v.sourceId),ok:has(v.sourceId)}))
 const prefs=objects(s.preferences).filter(v=>asText(v.tag)&&asText(v.market)).map(v=>({market:asText(v.market),tag:asText(v.tag),value:num(v.value,100),n:num(v.n),sourceId:asText(v.sourceId),ok:has(v.sourceId)&&scoreValid(v.value)&&Number.isInteger(v.n)&&v.n>0}))
 const metrics={taste:num(m.taste,100),arrival:num(m.arrival,100),fit:num(m.fit,100),n:num(m.n),basis:asText(m.basis),sourceId:asText(m.sourceId),ok:!!asText(m.basis)&&has(m.sourceId)&&Number.isInteger(m.n)&&m.n>0}
 const year=asText(s.year),method=asText(s.method),peakSourceId=asText(s.peakSourceId)
 const peak=listMonths(s.peak), peakOk=peak.length>0&&has(peakSourceId)&&year===yr&&!!method
 const images=objects(s.images).map(v=>({kind:asText(v.kind),rights:asText(v.rights),sourceId:asText(v.sourceId),caption:asText(v.caption),data:asText(v.data)}))
   .filter(v=>v.rights&&has(v.sourceId)&&v.data.length<=600000&&/^data:image\/(?:png|jpeg|webp);base64,[a-z0-9+/]+={0,2}$/i.test(v.data))
 const choices=uniq(strings(p.varieties))
 const cv=asText(s.cultivar)||(choices.length===1?choices[0]:'')
 return {path:strings(s.path),cv,cultivarAliases:strings(s.cultivarAliases),aliases:strings(s.aliases),area,coord,preferences:prefs,metrics,sources,terroir,year,method,peak,peakOk,peakSourceId,peakNote:asText(s.peakNote),
  supply:listMonths(s.supply),harvest:listMonths(s.harvest),images}
}
let seek
function newSourcing(model){
 const cv=model.products.flatMap(p=>p.sel.preferences).map(v=>v.tag)
 const sample=model.demo&&model.products.some(p=>p.id==='m1')
 return {month:Number(model.asOf.slice(5,7)),market:'江浙沪',tags:sample?['清甜','养生关注','原生风味']:[],extra:uniq(cv).filter(t=>!Object.values(tagGroups).flat().includes(t)),mode:'综合匹配',query:'',path:sample?['水果','柑橘','橘子']:[],searchBase:null,basis:'',tab:'list',seasonTab:'all',schedule:false,timeline:false,collapsed:false,areaCv:'',areaPath:[],areaLevel:3,areaId:'',scale:1,pan:[0,0]}
}
function phase(p,mo=seek.month){
 const a=p.sel
 if(a.peakOk&&a.peak.includes(mo))return '最佳赏味'
 if(a.supply.includes(mo))return '仅有供应'
 if(!a.peakOk)return '赏味待核'
 return '非最佳期'
}
function currentPhase(p){return phase(p,+db.asOf.slice(5,7))}
const avg=values=>values.length?sum(values)/values.length:null
const round1=v=>Math.round((v+1e-9)*10)/10
function evaluateSelection(p,chosenBasis=''){
 const a=p.sel,m=a.metrics,missing=[],values=[]
 const eligible=phase(p)==='最佳赏味'
 if(!a.cv)missing.push('品种待核')
 if(!eligible)missing.push(!a.peakOk?(a.year&&a.year!==db.asOf.slice(0,4)?'赏味年份待核':'赏味缺证据'):'非最佳期')
 if(!a.area.province||!a.terroir.some(v=>v.ok)||m.fit==null)missing.push('禀赋待核')
 if(!m.ok||m.taste==null||m.arrival==null)missing.push('品鉴或到货缺证据')
 if(chosenBasis&&chosenBasis!==m.basis)missing.push('不同评测口径')
 const options=a.preferences.filter(v=>v.ok&&v.market===seek.market)
 for(const name of seek.tags){
  const chosen=options.filter(v=>v.tag===name)
  if(!chosen.length)missing.push(name+'待核')
  else values.push(avg(chosen.map(v=>v.value)))
 }
 const parts=[avg(values),m.taste,m.fit,m.arrival],weights=[...scoreModes[seek.mode]]
 if(!seek.tags.length)weights[0]=0
 const points=missing.length?null:round1(sum(parts.map((v,i)=>weights[i]?v*weights[i]:0))/sum(weights))
 return {p,missing,points,weights,parts,options,eligible}
}
const cvKey=p=>JSON.stringify([...p.sel.path,p.sel.cv||''])
function nutritionQuery(q){
 return q.trim().replace(/(维生素|维)\s+([abcdek]\d*)/ig,'$1$2').split(/\s+/).map(normTerm)
}
function sourceMatches(p,q){
 return normTerm(q)===''||nutritionQuery(q).every(key=>
  /^(?:维生素[abcdek]\d*|维c|vc|抗坏血酸)$/.test(key)?!!p.sel.nutrientTerms?.some(name=>{
   return name===key||name.startsWith(key+'(')||name===key+'含量'||name===key+'总量'
  }):
  seek.tab==='nutrients'&&/^(?:钙|钾|铁|硒|锌|铜|锰|镁|磷|钠|碘|蛋白质|脂肪|膳食纤维|多酚|花青素)$/.test(key)?!!p.sel.nutrientTerms?.some(v=>v.includes(key)):
  p.sel.search.some(v=>v.includes(key))||p.q.textures.some(v=>normTerm(v).includes(key)))
}

function inCategory(p,path=seek.path){
 return samePath(p.sel.path,path.slice(0,3))&&(!path[3]||p.sel.cultivarAliases?.includes(path[3])||(p.sel.cv?p.sel.cv===path[3]:p.varieties.includes(path[3])))
}
function scopedProducts(){
 return db.products.filter(p=>inCategory(p)&&sourceMatches(p,seek.query))
}
function findForRank(f=filter){
 return scopedProducts().filter(p=>matchAttributes(p,f))
}
function inScope(p){
 return inCategory(p)&&sourceMatches(p,seek.query)&&matchAttributes(p,filter)
}
const ranking=()=>view==='pick'&&['rank','pending'].includes(seek.tab)
const reviewItems=()=>findForRank().filter(reminder).sort((a,b)=>stamp(a).due.localeCompare(stamp(b).due))
const pendingCount=()=>reviewItems().filter(p=>!local.done.includes(eventId(p))).length

function rankedData(products,group,forceBasis=''){
 const candidates=products.map(p=>evaluateSelection(p))
 const bases=uniq(candidates.filter(v=>v.points!==null).map(v=>v.p.sel.metrics.basis))
 const basis=bases.includes(forceBasis)?forceBasis:bases.sort((a,b)=>candidates.filter(v=>v.points!==null&&v.p.sel.metrics.basis===b).length-candidates.filter(v=>v.points!==null&&v.p.sel.metrics.basis===a).length)[0]||''
 const buckets=new Map(),unranked=[]
 for(const p of products){
  const row=evaluateSelection(p,basis),k=group(p)
  if(!k)row.missing.push('区划待补')
  if(row.missing.length){unranked.push(row);continue}
  if(!buckets.has(k))buckets.set(k,[])
  buckets.get(k).push(row)
 }
 const ranked=[...buckets.entries()].map(([k,rows])=>{
  rows.sort((a,b)=>b.points-a.points)
  return {key:k,rows,p:rows[0].p,points:round1(avg(rows.map(v=>v.points)))}
 }).sort((a,b)=>b.points-a.points)
 let position=0
 ranked.forEach((r,i)=>{if(!i||ranked[i-1].points!==r.points)position=i+1;r.rank=position})
 return {ranked,unranked,basis,bases}
}

