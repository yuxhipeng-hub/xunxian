
const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icon=k=>`<svg class="ic" aria-hidden="true"><use href="#i${k}"/></svg>`
const btn=(a,t,k='',cls='btn',title='')=>`<button type="button" data-a="${a}" data-k="${esc(k)}" class="${cls}" ${title?`aria-label="${esc(title)}" title="${esc(title)}"`:''}>${t}</button>`
function validUrl(url){
 try{
  const parsed=new URL(url)
  return /^https?:\/\/(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:[/?#]|$)/i.test(url)&&url.length<=1500&&
   !/\.(internal|local|localhost|lan|test)$/i.test(parsed.hostname)&&!/[\s\\<>"\x00-\x1f]|sk-[A-Za-z0-9_-]{16,}/.test(url)
 }catch{return false}
}
const link=(url,title='查看原文')=>validUrl(url)?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(title)}${icon('ArrowUpRight')}</a>`:''
const opt=(k,label,sel)=>`<option value="${esc(k)}" ${String(k)===String(sel)?'selected':''}>${esc(label)}</option>`
const money=v=>v==null?'待询价':'¥'+v.toFixed(2)
const score=v=>v==null?'待测':v.toFixed(1)
const variety=p=>p.varieties.join('、')||'品种待核'
const dt=d=>d?d.replaceAll('-','.'): '待核'
const empt=(s,t='',a='')=>`<div class="empty">${icon('Inbox')}<b>${s}</b>${t?`<p>${t}</p>`:''}${a}</div>`
const latest=p=>p.market.series.at(-1)?.price
const stamp=p=>windowState(p,db.asOf)
const reminder=p=>['即将上市','即将下市','返场复核'].includes(stamp(p).type)
const tint=t=>({'最佳赏味':'green','仅有供应':'blue','赏味待核':'orange','即将上市':'green','计划在售':'green','窗口内':'green','即将下市':'orange','返场复核':'violet','已下市':'gray','待上市':'blue'})[t]||'gray'
const tag=t=>`<span class="tag ${tint(t)}">${esc(t)}</span>`
const byId=id=>db.products.find(p=>p.id===id)
const modal=$('modal')
modal.addEventListener('close',()=>{if($('toast'))document.body.appendChild($('toast'))})
const pages=[['pick','Sprout','时令选品'],['season','CalendarDays','赏味日历'],['mix','Layers','商品组合']]
const zero=()=>({region:'',sweet:'',brix:'',texture:'',acid:'',aroma:'',juice:'',cost:'',when:'',sort:''})
let inlinePanel=null,editPath=[]
let db,currentRaw,view='pick',filter=zero(),comp=new Set(),local,key,period=7,offset=0,kind='',mixId,edit,toastTimer,firstData,volatile=false,unsaved=false
const ids=()=>db.products.map(p=>p.id)
function notify(t){const toast=$('toast');(modal.open?modal:document.body).appendChild(toast);$('toast').textContent=t;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').textContent='',2800)}
function markUnsaved(dirty){
 unsaved=dirty
 $('tempBackup').hidden=!dirty
}
function canLeave(){
 return !unsaved||confirm('本窗口无法自动保留记录，离开将丢失修改。若还没有备份，请取消并先导出买手记录。仍要继续吗？')
}
function persist(){
 try{localStorage.setItem(key,JSON.stringify(local));volatile=false}catch{volatile=true}
 markUnsaved(volatile)
}
function cleanMix(b){
 const lines=objects(b.items).filter(v=>asText(v.id)&&num(v.kg,10000)>0).map(v=>({id:asText(v.id),kg:v.kg}))
 return {id:asText(b.id),name:asText(b.name),items:lines,target:date(b.target),budget:num(b.budget)}
}
const boardKey=model=>!model.demo&&model.products.some(p=>p.lead)?'xunxian.discovery.v1':'xunxian.v2.'+hash(JSON.stringify([model.demo,model.asOf,model.version,model.products.map(p=>[p.id,p.ref])]))
function openData(raw){
 lookup.auto=false;lookup.error='';clearTimeout(lookup.timer)
 const model=normalize(raw)
 const storageKey=boardKey(model)
 let history
 try{history=JSON.parse(localStorage.getItem(storageKey));volatile=false}catch{volatile=true}
 const plans=objects(history?.bundles??model.bundles).map(cleanMix).filter(b=>b.id&&b.name)
 db=model;currentRaw=raw;key=storageKey;markUnsaved(false);noteDrafts.clear()
 local={samples:history?.samples||{},bundles:plans,stars:strings(history?.stars),done:strings(history?.done),notes:objects(history?.notes),todos:objects(history?.todos),entries:[]}
 local.entries=validateEntries(history?.entries);applyEntries()
 seek=newSourcing(db);inlinePanel=null
 comp=new Set();view='pick';filter=zero();offset=0;kind='';mixId=plans[0]?.id;period=7
 resetPositions();$('view').scrollTop=0
 render()
}
function pop(title,body,footer='',type='side',tools=''){
 document.body.appendChild($('toast'));closePicker(false);modal.className=type
 modal.innerHTML=`<div class="dh"><h2 id="dialogTitle">${esc(title)}</h2>${tools}${btn('close',icon('X'),'','square','关闭')}</div><div class="db">${body}</div>${footer?`<div class="df">${footer}</div>`:''}`
 if(type==='profile')modal.querySelector('[data-a="close"]').autofocus=true
 if(!modal.open)modal.showModal()
 modal.querySelector('.db').scrollTop=0
}
function product(p,minor,showGoods=false){
 const goods=showGoods&&p.goods&&!p.name.includes(p.goods)?'<span class="product-goods">'+esc(p.goods)+'</span>':''
 return `<div class="product"><div><strong>${esc(p.name)}${goods}</strong><small>${esc(minor??(p.origin||p.owner||'产地待查'))}</small></div></div>`
}
function spark(series,large=false){
 if(series.length<2)return ''
 const prices=series.map(x=>x.price)
 const a=Math.min(...prices),b=Math.max(...prices),w=large?560:83,h=large?147:27,dx=large?15:2,dy=large?12:4
 const points=series.map(v=>[dx+gap(v.date,series[0].date)/gap(series.at(-1).date,series[0].date)*(w-2*dx),b===a?h/2:h-dy-(v.price-a)/(b-a)*(h-2*dy)])
 const path=points.map(([x,y])=>x.toFixed(2)+','+y.toFixed(2)).join(' ')
 return `<svg viewBox="0 0 ${w} ${h}" class="${large?'trend':'spark'}" role="img" aria-label="最低 ${money(a)}，最高 ${money(b)}"><path d="M${dx},${h} L${path} L${w-dx},${h}Z" fill="var(--accent)" opacity=".08"/><polyline points="${path}" fill="none" stroke="var(--accent)" stroke-linejoin="round" stroke-linecap="round" stroke-width="${large?2.4:1.7}"/>${large?points.map(([x,y],i)=>`<circle fill="var(--accent)" cx="${x}" cy="${y}" r="3"><title>${series[i].date}　${money(prices[i])}/kg</title></circle>`).join(''):''}</svg>`
}
function seriesFor(p,n=7){
 const last=p.market.series.at(-1)?.date
 return last?p.market.series.filter(v=>gap(last,v.date)<n):[]
}
function density(q){return q.sweet==null?'<span class="soft">待测</span>':`<span class="score">${score(q.sweet)}<i><em style="width:${20*q.sweet}%"></em></i></span>`}

function matchAttributes(p,f){
 const q=p.q
 const meets=(v,k)=>f[k]===''||(v!=null&&v>=+f[k])
 return (!f.region||p.sel.area.province===f.region)&&meets(q.sweet,'sweet')&&meets(q.brix,'brix')&&meets(q.aroma,'aroma')&&meets(q.juice,'juice')
 &&(!f.acid||q.acid!=null&&q.acid<=+f.acid)&&(!f.cost||p.cost!=null&&p.cost<=+f.cost)
 &&(!f.texture||q.textures.includes(f.texture)||p.lead&&fieldValue(p,'taste').includes(f.texture))&&(!f.when||p.w.start&&p.w.end&&p.w.start<=f.when&&p.w.end>=f.when&&!seasonalCheck(p,f.when))
}
function matched(){
 const list=findForRank().filter(p=>seek.tab!=='saved'||local.stars.includes(p.id))
 if(currentRaw.catalogue?.discovery&&[...discoveryTabs,'reference','supplier','quoted'].includes(seek.tab))return visibleDiscovery(list,seek.tab)
 if(seek.tab==='supplier')return list.filter(p=>!p.layers)
 if(seek.tab==='reference')return list.filter(p=>p.layers)
 if(seek.tab==='quoted')return list.filter(p=>latest(p)!=null)
 const k=filter.sort
 if(!k&&currentRaw.catalogue?.discovery&&currentRaw.nutrition?.featured&&['list','saved'].includes(seek.tab))return orderGoods(list)
 if(k)list.sort((p,q)=>k==='cost'?(p.cost??Infinity)-(q.cost??Infinity):k==='close'?(p.w.end||'9999').localeCompare(q.w.end||'9999'):(q.q[k]??-1)-(p.q[k]??-1))
 else list.sort((a,b)=>Number(phase(b)==='最佳赏味')-Number(phase(a)==='最佳赏味'))
 return list
}
const attrNames={sweet:'甜度 ≥ ',brix:'可溶性固形物 ≥ ',acid:'酸度 ≤ ',juice:'汁水 ≥ ',aroma:'香气 ≥ ',texture:'',region:'',cost:'到货价 ≤ ¥',when:'适售日期 '}
const attrs=()=>Object.keys(attrNames).filter(k=>filter[k]!=='')
function productList(rows){
 if(currentRaw.catalogue&&rows.some(p=>p.layers))return layerProductList(rows)
 const quality=rows.some(p=>p.q.sweet!=null||p.q.brix!=null)
 const costs=rows.some(p=>p.cost!=null)
 const order=(label,k)=>btn('sort',label+icon(filter.sort===k?'ChevronDown':'ArrowUpDown'),k,'order '+(filter.sort===k?'on':''))
 return `<div class="columns labels"><div></div><div>商品与产区</div><div>${quality?order('感知甜度 / 5','sweet'):'具体品种'}</div>
 <div>${costs?order('到货价 / kg','cost'):'跟进建议'}</div><div>${seek.month} 月赏味</div><div>选品参考</div></div>`+
 rows.map(p=>`<div class="columns item" data-row="${esc(p.id)}" data-host="${esc(p.id)}">
 <label class="tick"><input aria-label="对比${esc(p.name)} · ${esc(place(p))}" type="checkbox" data-check="${esc(p.id)}" ${comp.has(p.id)?'checked':''}></label>
 <button type="button" data-a="detail" data-k="${esc(p.id)}" class="pbtn" title="${esc([...p.sel.path,variety(p),place(p),p.owner].filter(Boolean).join(' / '))}">${product(p,place(p))}</button>
 <div class="sugar">${quality?`${density(p.q)}<small>${p.q.brix!=null?p.q.brix.toFixed(1)+' °Bx':'折光值待测'}</small>`:esc(variety(p))}</div>
 <div class="price">${costs?`<b>${money(p.cost)}</b><small>${esc(p.q.textures.slice(0,2).join(' · ')||p.owner||'口感待核')}</small>`:`<small title="${esc(p.advice)}">${esc(p.stage||'待核实')}</small>`}</div>
 <div>${btn('sxProof',tag(phase(p)),p.id,'sx-phase','查看赏味和禀赋依据')}<small>${p.sel.peakOk?peakLabel(p):esc(p.owner||'待补资料')}</small></div>
 ${inspectTools(p,true)}</div>`).join('')+
 `<div class="sx-bottom"><span>${esc(db.label)}　·　${rows.length} 条记录</span>${action('Calendar','','查看全年赏味'+icon('ChevronRight'))}</div>`
}
function starButton(p){const on=local.stars.includes(p.id);return btn('star',icon(on?'BookmarkCheck':'Bookmark'),p.id,'square '+(on?'on':''),(on?'取消关注':'关注')+p.name)}
function filters(){
 const f=filter,all=scopedProducts()
 const field=(k,t,max,unit='分',step='.1')=>`<label>${t}<span class="inputunit"><input name="${k}" type="number" min="0" max="${max}" step="${step}" value="${esc(f[k])}" placeholder="不限"><small>${unit}</small></span></label>`
 const drop=(k,t,values)=>`<div>${t}${select('f-'+k,'不限',uniq(values),f[k])}</div>`
 pop('选品条件',`<form id="attrs"><h3>风味与口感</h3><p class="help">感官评分为 0–5 分。折光仪读数单独筛选。</p>
 <div class="formgrid">${field('sweet','最低感知甜度',5)}${field('acid','最高酸度',5)}${field('aroma','最低香气',5)}${field('juice','最低汁水感',5)}${field('brix','最低可溶性固形物',100,'°Bx')}${drop('texture','口感特征',[f.texture,...all.flatMap(p=>[...p.q.textures,...(p.lead?fieldValue(p,'taste').match(/香甜|酸甜|清甜|甘甜|酥脆|清脆|脆嫩|爽脆|脆甜|软糯|细腻|化渣|多汁|少籽|清香|浓香|蜜香|果香/g)||[]:[])])])}</div>
 <h3>采购要求</h3><div class="formgrid">${drop('region','产地',[f.region,...all.map(p=>p.sel.area.province)])}${field('cost','最高到货价',1000000,'元/kg','.01')}<label>目标上架日<input type="date" name="when" value="${f.when}"></label></div><p class="help">设定门槛后，缺少对应数据的商品会暂时隐藏。目标上架日须同时满足上架排期、最佳赏味月和产区禀赋要求。</p></form>`,
 btn('clearFilters','重置条件')+'<button type="submit" form="attrs" class="btn primary" id="apply">查看结果</button>')
 countFilter()
}
function readFilter(){
 const obj=Object.fromEntries(new FormData($('attrs')))
 for(const k of ['texture','region'])if($('f-'+k))obj[k]=$('f-'+k).value
 return obj
}
function countFilter(){

 const f={...filter,...readFilter()}
 const count=findForRank(f).filter(p=>view!=='pick'||seek.tab!=='saved'||local.stars.includes(p.id)).length
 $('apply').textContent='查看 '+count+' 条记录'

}


const eventId=p=>[p.id,stamp(p).type,stamp(p).due].join('|')
const taskName=p=>local.done.includes(eventId(p))?'已复核':stamp(p).type

const noteDrafts=new Map()
let profileIds=[]
function profileOrder(id){
 // Keep the order that brought the buyer here, even when a review hides a row.
 if(modal.open&&modal.classList.contains('profile')&&profileIds.includes(id))return profileIds
 let list
 if(inlinePanel?.mode==='atlas'&&mapData().local.some(p=>p.id===id))list=mapData().local.map(p=>p.id)
 else if(ranking())list=findForRank().map(p=>p.id)
 else list=Array.from($('main').querySelectorAll('[data-host]'),r=>r.dataset.host)
 return list.includes(id)?uniq(list):[id]
}
function profilePager(id){
 const idx=profileIds.indexOf(id)
 if(profileIds.length<2)return ''
 const arrow=(delta,side,name)=>`<button class="square" type="button" data-a="profileStep" data-k="${delta}" title="${name}（${delta===1?'→':'←'}）" aria-label="${name}" ${profileIds[idx+delta]?'':'disabled'}>${icon('Chevron'+side)}</button>`
 return `<div class="profile-pager">${arrow(-1,'Left','上一款')}<span>${idx+1} / ${profileIds.length}</span>${arrow(1,'Right','下一款')}</div>`
}
function stepProfile(delta){
 const id=profileIds[profileIds.indexOf(modal.dataset.id)+delta]
 if(!id)return
 detail(id)
 const active=modal.querySelector(`[data-a="profileStep"][data-k="${delta}"]:enabled`)||modal.querySelector('[data-a="profileStep"]:enabled')
 active?.focus({preventScroll:true})
}
function profileSummary(p){
 const price=(title,val,trailing='')=>`<div class="profile-price"><small>${title}</small><strong class="${val==null?'missing':''}">${money(val)}${val!=null?'<span> /kg</span>':''}</strong>${trailing}</div>`
 const nameExtras=p.lead?[]:[p.goods&&!p.name.includes(p.goods)?p.goods:'',p.alias&&!p.name.includes(p.alias)&&!p.varieties.includes(p.alias)?p.alias:''].filter(Boolean)
 const places=uniq([areaParts(p).length>1?place(p):p.origin,p.owner,p.address]).map(esc).join('<i></i>')
 const gaps=p.lead&&!p.focusNote&&!p.lead.ambiguous&&!p.lead.otherCard?fieldGaps(p):null
 const state=gaps?(gaps.length?'选品资料 '+(5-gaps.length)+'/5':'五项齐全'):(p.lead?.dimensions?p.lead.dimensions+' 项详情':'待补详情')
 return `<header class="profile-summary">
  <div class="profile-identity">
   <div class="profile-name"><h3>${esc(p.name)}</h3>${p.lead?badge(state):tag(stamp(p).type)}</div>
   <div class="profile-context">
    <div class="profile-path">${uniq([...p.sel.path,variety(p)!==p.name?variety(p):''].filter(Boolean)).map(esc).join(icon('ChevronRight'))}${nameExtras.length?'　·　'+esc(uniq(nameExtras).join(' / ')):''}</div>
    <div class="profile-where">${icon('MapPin')}${places||'产地待核'}</div>
   </div>
  </div>
  ${p.lead?'':`<div class="profile-prices">${price('到货价',p.cost)}${price('批发价'+(latest(p)==null?'':' · '+md(p.market.series.at(-1).date)),latest(p),spark(seriesFor(p)))}</div>`}
 </header>`
}
function profileQuality(p){
 const q=p.q
 const fields=[['sweet','感知甜度'],['acid','酸度'],['aroma','香气'],['juice','汁水感']]
 const rows=fields.map(([k,label])=>`<div><span>${label}</span><span class="meter"><i style="width:${20*(q[k]??0)}%"></i></span><b>${score(q[k])}</b></div>`).join('')
 return `<section class="profile-quality">
  <div class="spread"><h3>选品属性<small>满分 5 分</small></h3>${btn('quality',icon('Pencil')+'记录品鉴',p.id,'text')}</div>
  <div class="rating">${rows}</div>
  <div class="profile-taste"><span>可溶性固形物 <b>${q.brix==null?'待测':q.brix+' °Bx'}</b></span><span>口感 <b>${esc(q.textures.join(' · ')||'待核')}</b></span></div>
  <small>${esc([q.basis,q.batch,q.date].filter(Boolean).join(' · ')||'暂无实测数据。品鉴时分别记录感官分和折光读数。')}</small>
 </section>`
}
function profileSchedule(p){
 const w=p.w,st=stamp(p),done=local.done.includes(eventId(p))
 const events=[['计划上市',w.start],['计划下市',w.end],['返场复核',w.review]]
 const dates=events.map(([label,d])=>`<div class="${d&&st.due===d&&reminder(p)?'due '+tint(st.type):''}"><small>${label}</small><b title="${d||'日期待核'}" class="${d?'':'pending'}">${!d&&label==='返场复核'?'未安排':md(d)}</b></div>`).join('')
 const event=reminder(p)?btn('review',icon(done?'RotateCcw':'CircleCheck')+(done?'撤回复核':'标记已复核'),p.id,'text'):''
 return `<section class="profile-schedule">
  <div class="spread"><h3>上架排期</h3>${btn('windowEdit',icon('CalendarDays')+'编辑排期',p.id,'text')}</div>
  <div class="profile-dates">${dates}</div>
  <small>${esc([w.source,w.start&&w.end?(w.confirmed?'已确认':'计划日期'):'日期待补'].filter(Boolean).join(' · '))}</small>
  ${w.reason?`<div class="profile-reason"><span>上次退出</span>${esc(w.reason)}</div>`:''}
  <div class="profile-next"><div class="spread"><b>${done?'已复核':p.stage?esc(p.stage):'下一步'}</b>${event}</div><p>${esc(w.check||p.advice||st.desc)}</p></div>
 </section>`
}
function profileEvidence(p){
 if(!p.evidence.length)return db.demo?'':'<div class="profile-source">来源依据　暂无关联原文</div>'
 return `<details class="profile-source" open><summary>来源依据 · ${p.evidence.length} ${icon('ChevronDown')}</summary>${p.evidence.map(v=>`<article><small>${esc([v.role,v.source,v.date,v.paragraph?(p.layers?'原文行 '+v.paragraph:'第 '+v.paragraph+' 段'):''].filter(Boolean).join(' · '))}</small><p>${esc(v.text)}</p>${link(v.url,v.title||'查看原文')}</article>`).join('')}</details>`
}
function detail(id){
 const p=byId(id)
 if(!p)return
 profileIds=profileOrder(id)
 const same=modal.open&&modal.classList.contains('profile')&&modal.dataset.id===id
 const scroll=same?modal.querySelector('.db').scrollTop:0
 const focus=same?document.activeElement?.dataset.a:''
 const on=local.stars.includes(id)
 const note=noteDrafts.get(id)??local.notes.find(v=>v.id===id)?.text??''
 const titleTools=(db.demo?'<span class="preview-badge">演示数据</span>':'')+profilePager(id)
 const records=`<div class="profile-grid">
  ${profileQuality(p)}${profileSchedule(p)}
  <section class="profile-notes">
   <div class="spread"><h3>买手备注<small id="draftState">${noteDrafts.has(id)?'未保存':''}</small></h3>${btn('note','保存备注',id,'text')}</div>
   <textarea id="note" aria-label="买手备注" placeholder="记录寄样、批次或返场条件" maxlength="2000">${esc(note)}</textarea>
  </section>
 </div>${profileAddition(p)}`
 const body=profileSummary(p)+coreSelling(p)+layerSummary(p)+(p.lead?
  '<details class="lead-manual" '+(note||p.q.batch||p.w.start?'open':'')+'><summary>品鉴、排期与买手备注</summary>'+records+'</details>':records)+profileEvidence(p)
 const footer=btn('star',icon(on?'BookmarkCheck':'Bookmark')+(on?'已关注':'关注商品'),id,'profile-star text'+(on?' on':''),on?'取消关注':'关注商品')+
 btn('toggle',comp.has(id)?'移出对比':'加入对比',id)+btn('addMix',icon('Layers')+'加入组合',id,'btn primary')
 pop('商品档案',body,footer,'profile',titleTools)
 modal.dataset.id=id
 $('dialogTitle').setAttribute('aria-label','商品档案 · '+p.name)
 modal.querySelector('.db').scrollTop=scroll
 if(['toggle','review','star'].includes(focus))modal.querySelector(`[data-a="${focus}"]`)?.focus({preventScroll:true})
}
function compare(){
 const list=[...comp].map(byId)
 if(!list.length)return pop('商品对比',empt('请先勾选商品','在商品左侧勾选 2–3 款，可跨品类选择。'),btn('close','返回选品','','btn primary'),'smallmodal')
 const fields=[['感知甜度',p=>score(p.q.sweet)],['可溶性固形物',p=>p.q.brix==null?'待测':p.q.brix+' °Bx'],['酸度 / 香气 / 汁水',p=>[p.q.acid,p.q.aroma,p.q.juice].map(score).join(' / ')],['口感',p=>p.q.textures.join('、')],['品种',variety],['生产主体',p=>p.owner],['评分依据',p=>[p.q.basis,p.q.batch,p.q.date].filter(Boolean).join(' · ')],['到货价（元/kg）',p=>money(p.cost)],['上架排期',p=>span(p.w.start,p.w.end)],['待核事项',p=>p.advice||stamp(p).desc]]
 if(list.some(p=>p.lead))fields.unshift(...Object.entries(leadTitles).filter(([k])=>list.some(p=>p.lead&&fieldValue(p,k))).map(([k,t])=>[t+' · 资料',p=>p.lead?fieldValue(p,k):'']))
 fields.unshift(...compositionCompare(list))
 pop('商品对比',`<div class="scroll"><table><thead><tr><th>选品属性</th>${list.map(p=>`<td>${product(p)}${btn('removeComp','移除',p.id,'text')}</td>`).join('')}</tr></thead><tbody>${fields.map(([label,fn])=>`<tr><th>${label}</th>${list.map(p=>`<td>${esc(fn(p)||'待核')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`,btn('clearComp','清空对比')+btn('close','继续选品','','btn primary')+btn('newMix','创建组合','comparison','btn primary'),'wide')
}
function scheduleTimeline(){
 const ps=findForRank(),from=day(db.asOf,offset-7),to=day(from,27),days=Array.from({length:28},(_,i)=>day(from,i))
 const tasks=ps.filter(reminder).sort((a,b)=>stamp(a).due.localeCompare(stamp(b).due))
 const pending=tasks.filter(p=>!local.done.includes(eventId(p)))
 const list=ps.filter(p=>!kind||kind==='待复核'&&pending.includes(p)||kind===stamp(p).type)
 list.sort((p,q)=>Number(pending.includes(q))-Number(pending.includes(p))||Number(reminder(q))-Number(reminder(p))||(stamp(p).due||'9999').localeCompare(stamp(q).due||'9999'))
 const segment=(p,i)=>{
  const w=p.w,st=stamp(p),l=w.start?Math.max(0,gap(w.start,from)):28,r=w.end?Math.min(28,gap(w.end,from)+1):0
  const marker=w.review?gap(w.review,from):-1
  return `<div class="timeRow" data-host="${esc(p.id)}" data-row="${esc(p.id)}">${btn('detail',product(p,place(p)),p.id,'pbtn')}
   <div class="track">${r>l?`<span class="bar ${tint(st.type)}" style="left:${100*l/28}%;width:${100*(r-l)/28}%">${r-l>=7?span(w.start,w.end):''}</span>`:`<span class="quiet">${st.type==='窗口待核'?'日期待补':marker>=0&&marker<28?'':'本期无在售计划'}</span>`}
   ${marker>=0&&marker<28?`<span title="返场复核 ${w.review}" class="diamond" style="left:${(marker+.5)/28*100}%"></span>`:''}</div>
   ${st.type==='窗口待核'?btn('windowEdit','录入排期',p.id,'text'):btn('detail',tag(taskName(p)==='已复核'?'已复核':st.type)+icon('ChevronRight'),p.id,'tail')}</div>`
 }
 const nav=btn('shift',icon('ChevronLeft'),'-28','btn sm','上一周期')+btn('shift','本期','0','btn small')+btn('shift',icon('ChevronRight'),'28','btn sm','下一周期')
 return `<section class="panel schedule"><div class="gh-navigation"><div class="gh-periods">${['','待复核','即将上市','即将下市','返场复核','窗口待核'].map(k=>btn('kind',(k==='窗口待核'?'待排期':k||'全部')+' '+(k==='待复核'?pending.length:ps.filter(p=>!k||stamp(p).type===k).length),k,'navbtn '+(kind===k?'on':''))).join('')}</div>${seek.timeline?`<div class="row">${nav}</div>`:''}</div>
 ${seek.timeline?`<div class="scroll"><div class="timeline"><div class="timeRow dates"><span>${md(from)} – ${md(to)}<span class="planLabel"> · 上架计划</span></span><div class="axis">${days.map((d,i)=>`<span class="${d===db.asOf?'today':''}" title="${d}">${d.endsWith('-01')?Number(d.slice(5,7))+'月':d.slice(-2)}</span>`).join('')}</div><span>当前状态</span></div>
 ${offset===0?'<div class="todayLine"></div>':''}${list.map(segment).join('')}</div></div>`:reviewQueue(list)}
 ${!list.length?ps.length?empt('当前分类没有这类排期'):noProducts():''}${seek.timeline?`<div class="foot"><span>${from} 至 ${to}　·　色条为上架计划，◆ 为返场复核日</span><span>状态以数据日为准</span></div>`:''}</section>`
}

function reviewQueue(list){
 if(!list.length)return ''
 return `<div class="review-row labels"><span>商品与产区</span><span>排期状态</span><span>跟进事项</span><span></span></div>`+list.map(p=>{
  const st=stamp(p),done=taskName(p)==='已复核',due=reminder(p),unplanned=st.type==='窗口待核'
  const status=unplanned?'待排期':st.type==='窗口内'?'计划在售':st.type
  const date=st.due?(st.type==='返场复核'?'复核 ':['待上市','即将上市'].includes(st.type)?'上市 ':['即将下市','窗口内'].includes(st.type)?'下市 ':'')+md(st.due):''
  return `<div class="review-row" data-host="${esc(p.id)}">
   ${btn('detail',product(p,place(p)),p.id,'pbtn')}<div>${tag(status)}<small>${date||span(p.w.start,p.w.end)}</small></div>
   <div class="review-action">${esc([st.type==='返场复核'?p.w.reason:'',st.desc].filter(Boolean).join(' · '))}</div>
   <div class="review-controls">${due?btn('reviewList',done?'撤回复核':'标记已复核',p.id,done?'text':'btn small'):''}${btn('windowEdit',unplanned?'录入排期':'编辑排期',p.id,'text')}${canLookup()?action('Supplement',p.id,'查供应'):''}</div>
  </div>`
 }).join('')
}


function actionsFor(p){
 const series=seriesFor(p,period),first=series[0],last=series.at(-1)
 const delta=series.length>1?last.price-first.price:null
 const price=delta==null?'':delta>0?'批发价走高，复询同规格到货价与报价有效期':delta<0?'批发价回落，向主供和备选产地分别询价':'区间首尾价格持平，核对可供数量和规格'
 return price
}

function market(p){
 const supplement=coreSelling(p,true)
 const base=latest(p)==null&&p.lead?db.products.find(x=>x.layers&&!x.lead&&x.goods===p.goods&&x.category===p.category&&latest(x)!=null):null
 const subject=base||p
 const m=subject.market,points=seriesFor(subject,period),price=latest(subject),change=points.length>1&&points[0].price?(price/points[0].price-1)*100:null
 if(price==null||!points.length){
  const raw=fieldRef(p,'price')
  const quote=raw?fieldQuote(p,'price')+'<small>原始报价的规格或计量口径待核。</small>':'<div class="sx-line wrap"><small>暂无同规格批发报价</small>'+(canLookup()?'':action('Supplement',p.id,'导出补查任务','btn small'))+'</div>'
  return '<div class="panel market-compact">'+supplement+quote+'</div>'
 }
 const note=base?'<p class="help">'+esc(p.goods)+'分区参考，不能作为'+esc(p.name)+'的采购价。</p>':''
 const ticks=points.map(t=>t.price), hi=Math.max(...ticks),lo=Math.min(...ticks)
 const detailRows=points.map(pt=>`<tr><td>${dt(pt.date)}</td><td>${money(pt.price)}/kg</td>${pt.url?'<td>'+link(pt.url,'当日报价')+'</td>':''}</tr>`).reverse().join('')
 const recommendation=base?'':actionsFor(p)
 return `<section class="panel"><div class="analysis market-data${supplement?'':' quote-only'}">
 <section><div class="spread"><h3>批发价走势</h3><div class="gh-periods">${[7,14,30].map(k=>btn('period',k+' 天',k,'navbtn '+(period===k?'on':''))).join('')}</div></div>
 ${note}<div class="metric">${money(price)} <small>元/kg</small></div>
 <p>${change!==null?'较区间首日 '+(change>0?'+':'')+change.toFixed(1)+'%':'缺少可比基期'}　·　末次报价 ${dt(points.at(-1)?.date)}</p>
 <div class="plotarea">${hi>lo?`<div class="ticks"><span>${hi.toFixed(2)}</span><span>${((hi+lo)/2).toFixed(2)}</span><span>${lo.toFixed(2)}</span></div>`:''}<div class="plot">${spark(points,true)||'<small>仅有一个报价日</small>'}</div></div>
 <div class="spread soft"><span>${md(points[0]?.date)}</span><span>${points.length} 个报价日</span><span>${md(points.at(-1)?.date)}</span></div>
 <p class="help">${esc(m.source)}　${link(m.url,'原始报价')}<br>${esc(m.spec)}</p>
 <details><summary>逐日报价 ${icon('ChevronDown')}</summary><table>${detailRows}</table></details></section>
 ${supplement}</div>
 ${recommendation?`<div class="actionline"><span><b>买手跟进</b>　${esc(recommendation)}</span>${btn('follow',local.todos.some(v=>v.id===p.id&&v.text===recommendation)?'已记录 · 查看备注':'加入跟进',p.id,'btn primary')}</div>`:''}</section>`
}


function checkPanel(b){
 const {start,end,total,errors}=bundleCheck(b,byId)
 return `<div class="totals"><div><small>共同上架期</small><strong>${start&&start>end?'无交集':span(start,end)}</strong></div><div><small>单套食材成本</small><strong>${total==null?'待询价':money(total)}</strong></div><div><small>单套预算</small><strong>${b.budget==null?'不限':money(b.budget)}</strong></div></div>
 <div class="note ${errors.length?'alert':''}">${errors.length?'<b>需要核对</b><ul>'+errors.map(t=>`<li>${esc(t)}</li>`).join('')+'</ul>':'日期、预算与温区符合已填条件，实际交付仍需向供方确认。'}</div>`
}
function mixes(){

 const plans=local.bundles.filter(b=>!seek.path.length||b.items.some(i=>byId(i.id)&&inCategory(byId(i.id))))
 const active=plans.find(b=>b.id===mixId)||plans[0]
 head('商品组合',`当前分类包含 ${plans.length} 个组合 · 金额按完整组合计算`)
 const title=workspaceTop(lookupTools()+btn('newMix','＋ 新建组合','','btn primary small'))
 if(!active)return title+empt('当前分类暂无商品组合','可以选取该分类下的商品创建组合。',btn('go','去选品','pick','btn primary')+(seek.path.length?action('ResetPath','','全部食材','btn'):''))
 return title+`<div class="mixlayout"><div class="panel mixnav">${plans.map(b=>btn('plan',`<strong>${esc(b.name)}</strong><small>${b.items.length} 款 · ${b.target||'日期待定'}</small>`,b.id,'mixbutton '+(b.id===active.id?'on':''))).join('')}</div>
 <section class="panel mixbody"><div class="spread"><div><h2>${esc(active.name)}</h2><small>目标上架日　${active.target||'待定'}</small></div><div class="row">${btn('mixCsv',icon('Download')+'导出',active.id)}${btn('editMix',icon('Pencil')+'编辑',active.id)}</div></div>
 ${active.items.map(v=>{const p=byId(v.id);return p?`<div class="mixrow" data-host="${esc(p.id)}">${btn('detail',product(p,(inCategory(p)?'':'其他分类 · ')+(p.sel.area.town||p.origin||place(p))+' · '+p.sel.path[2]),p.id,'pbtn')}<div>${span(p.w.start,p.w.end)}<small>${esc([p.city,p.temp].filter(Boolean).join(' · ')||'配送条件待核')}</small></div><div>${v.kg} kg<small>${money(p.cost)}${p.cost==null?'':'/kg'}</small></div><div><b>${p.cost==null?'待核':money(p.cost*v.kg)}</b>${canLookup()?action('Supplement',p.id,'补查供货'):''}</div></div>`:'<p>该商品需替换</p>'}).join('')}
 ${active.items.map(v=>byId(v.id)?fieldQuote(byId(v.id),'shipping'):'').join('')}${checkPanel(active)}<small>按到货成本与净重计算，未计包装和额外配送费。</small></section></div>`
}
function editPlan(plan,add=[]){
 editPath=seek.path.slice()
 edit=plan?JSON.parse(JSON.stringify(plan)):{id:'bundle-'+Date.now(),name:'',items:[],target:db.asOf,budget:null}
 for(const id of add)if(!edit.items.some(v=>v.id===id))edit.items.push({id,kg:1})
 pop(plan?'编辑组合':'新建组合',`<form id="editPlan">
 <label>组合名称<input id="planName" required maxlength="40" value="${esc(edit.name)}" placeholder="例如 周末尝鲜装"></label>
 <div class="formgrid"><label>目标上架日<input type="date" id="target" required value="${edit.target}"></label><label>单套预算（元）<input type="number" min="0" step="0.01" max="10000000" id="budget" placeholder="不限" value="${edit.budget??''}"></label></div>
 <h3>商品与净重</h3><div id="ingredients"></div><div id="check"></div></form>`,btn('close','取消')+'<button type="submit" form="editPlan" class="btn primary">保存组合</button>','smallmodal')
 ingredients()
}
function ingredients(){
 const available=db.products.filter(p=>inCategory(p,editPath)&&!edit.items.some(v=>v.id===p.id))
 $('ingredients').innerHTML=edit.items.map((v,i)=>`<div class="ingredient"><div>${esc(byId(v.id)?.name||'失效商品')}<small>${esc(byId(v.id)?.origin)}</small></div><label class="inputunit"><input type="number" min="0.01" max="10000" step=".01" aria-label="第 ${i+1} 项净重" required data-kg="${i}" value="${v.kg}"><span>kg</span></label>${btn('dropItem',icon('X'),i,'square','移除商品')}</div>`).join('')+pickerForBundle()+select('addItem',available.length?'＋ 添加商品':'当前分类暂无可添加商品',available.map(p=>[p.id,[p.name,p.origin,p.owner,p.layers?'分区参考':''].filter(Boolean).join(' · ')]))
 updateCheck()
}
function updateCheck(){
 edit.name=$('planName').value.trim()
 edit.target=$('target').value;edit.budget=$('budget').value===''?null:+$('budget').value
 $('check').innerHTML=checkPanel(edit)
}
function dataPanel(){
 const sample=db.demo?'示例中所有价格、感官分与日期均为合成数据，不能据此采购。':'未填写的指标会显示待核。原始提取字段可在档案中查看。'
 const bridge=typeof window.openPanel==='function'
 pop('数据与工作台',`<h3>${esc(db.label)} · ${db.products.length} 条</h3><p class="help">数据日 ${db.asOf}。${sample}</p>
 ${btn('load',icon('FolderOpen')+'导入 JSON','','btn primary')} ${btn('restore','恢复打开时的数据')}
 <p class="help">支持工作台产品数据、本轮结果、DeepSeek 结果及同版本买手记录。导入只在本页面生效，未向网络发送资料。</p>
 <h3>买手记录</h3><p>${local.stars.length} 条关注 · ${local.notes.length} 条备注 · ${local.entries.length} 份品鉴或排期记录 · ${local.bundles.length} 个组合。</p><p class="help">${volatile?'当前环境仅保留本次会话，切换页面前请导出。':'记录保存在本机当前数据版本下，关闭前建议导出备份。'}</p>
 ${btn('backup','导出买手记录')}${bridge?'<h3>桌面工具</h3><div class="row">'+(canLookup()&&currentRaw.lookups?.length?action('Findings','','检索资料','btn'):'')+btn('bridge','设置','settings')+'</div>':''}`,'','smallmodal')
}

const themeQuery=matchMedia('(prefers-color-scheme: dark)')
let mode='system'
try{mode=localStorage.getItem('xunxian.theme')||'system'}catch{}
function applyTheme(){
 const body=document.body,next=mode==='system'?(themeQuery.matches?'dark':'light'):mode
 if(body.dataset.theme===next)return
 // Commit the shell and any open dialogs together, before restoring hover transitions.
 body.classList.add('switching-theme')
 body.dataset.theme=next
 void body.offsetHeight
 body.classList.remove('switching-theme')
}
applyTheme()
themeQuery.onchange=applyTheme
const clockFormatter=new Intl.DateTimeFormat('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})
function tick(){ $('localTime').textContent=clockFormatter.format(new Date()) }
tick();setInterval(tick,10000)
function nav(){
 const row=(k,i,t)=>btn('go',icon(i)+'<span>'+t+'</span>',k,'nav-item'+(view===k?' active':''),t)
 const sys=typeof window.openPanel==='function'?btn('bridge',icon('Settings')+'<span>设置</span>','settings','nav-item','设置'):''
 const treeTop=$('treeScope')?.scrollTop||0
 const prev=$('treeScope')?.querySelector('.selected')?.dataset.k
 $('nav').innerHTML=`<div class="nav-section nav-work">${pages.map(v=>row(...v)).join('')}</div>${directoryNav()}<div class="nav-section nav-section-system"><p class="nav-label">系统</p>${sys}${btn('data',icon('Database')+'<span>数据管理</span>','','nav-item','数据管理')}</div>`
 const tree=$('treeScope'),selected=tree.querySelector('.selected')
 tree.scrollTop=treeTop
 if(selected&&prev!==selected.dataset.k){
  const r=selected.getBoundingClientRect(),box=tree.getBoundingClientRect()
  if(r.top<box.top||r.bottom+60>box.bottom)tree.scrollTop+=r.top-box.top-50
 }
 $('nav').querySelector('.active')?.setAttribute('aria-current','page')
 $('previewBadge').hidden=!db.demo
 $('view').dataset.page=view
}
function head(title,sub){
 $('pageTitle').textContent=title
 $('pageSummary').innerHTML=sub
}
function select(id,label,opts,value='',all=true){
 const items=opts.map(v=>Array.isArray(v)?v:[v,v])
 if(all)items.unshift(['',label])
 const current=items.find(v=>String(v[0])===String(value))||items[0]
 const full=current?.[1]||label
 return `<div class="gh-language"><select id="${id}" hidden aria-label="${label}">${items.map(v=>opt(...v,value)).join('')}</select><button type="button" data-picker="${id}" aria-label="${esc(label+'，'+full)}" class="gh-language-trigger" aria-haspopup="listbox" aria-expanded="false" title="${esc(full)}"><span>${esc(full)}</span>${icon('ChevronDown')}</button></div>`
}
let picker=null
function closePicker(restore=true){
 if(!picker)return
 const {trigger,popup}=picker
 picker=null;trigger.setAttribute('aria-expanded','false')
 if(popup.matches(':popover-open'))popup.hidePopover()
 popup.remove()
 if(restore)trigger.focus({preventScroll:true})
}
function showPicker(trigger){
 const same=picker?.trigger===trigger
 closePicker(false)
 if(same)return
 const control=$(trigger.dataset.picker),popup=document.createElement('div')
 popup.className='gh-language-menu';popup.setAttribute('popover','manual');popup.setAttribute('role','listbox')
 popup.setAttribute('aria-label',control.getAttribute('aria-label'))
 popup.innerHTML=Array.from(control.options).map((v,i)=>`<button data-choice="${i}" role="option" type="button" tabindex="-1" aria-selected="${v.selected}"><span>${esc(v.text)}</span>${v.selected?icon('Check'):'<span></span>'}</button>`).join('')
 ;(modal.open?modal:document.body).appendChild(popup)
 picker={trigger,popup,control,scroll:$('view').scrollTop}
 const rect=trigger.getBoundingClientRect(),space=Math.max(rect.top,innerHeight-rect.bottom)
 popup.style.maxHeight=Math.max(70,Math.min(280,space-24))+'px'
 popup.showPopover()
 const {width,height}=popup.getBoundingClientRect()
 popup.style.left=Math.max(16,Math.min(innerWidth-width-16,rect.left))+'px'
 popup.style.top=Math.max(16,innerHeight-rect.bottom-24>=height?rect.bottom+8:rect.top-height-8)+'px'
 trigger.setAttribute('aria-expanded','true')
 const item=popup.querySelector('[aria-selected=true]')||popup.firstElementChild
 focusChoice(item)
}
function focusChoice(item){
 if(!item)return
 item.focus({preventScroll:true})
 const menu=picker.popup,t=item.getBoundingClientRect(),r=menu.getBoundingClientRect()
 if(t.top<r.top+6)menu.scrollTop+=t.top-r.top-6
 else if(t.bottom>r.bottom-6)menu.scrollTop+=t.bottom-r.bottom+6
}
function choose(i){
 const {trigger,control}=picker
 control.selectedIndex=i
 const text=control.options[i].text
 trigger.firstElementChild.textContent=text
 trigger.title=text;trigger.setAttribute('aria-label',control.getAttribute('aria-label')+'，'+text)
 closePicker()
 control.dispatchEvent(new Event('input',{bubbles:true}))
 control.dispatchEvent(new Event('change',{bubbles:true}))
 document.querySelector('[data-picker="'+control.id+'"]')?.focus({preventScroll:true})
}
document.addEventListener('pointerdown',ev=>{if(picker&&!picker.popup.contains(ev.target)&&!picker.trigger.contains(ev.target))closePicker(false)},true)
modal.addEventListener('click',ev=>{
 if(ev.target!==modal||!modal.classList.contains('profile'))return
 const r=modal.getBoundingClientRect()
 if(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom)modal.close()
})
document.addEventListener('keydown',ev=>{
 if(!picker){
  if(modal.open&&modal.classList.contains('profile')&&!ev.target.closest('input,textarea,select,[contenteditable]')&&!ev.altKey&&!ev.metaKey&&!ev.ctrlKey&&!ev.isComposing&&['ArrowLeft','ArrowRight'].includes(ev.key)){
   ev.preventDefault();stepProfile(ev.key==='ArrowLeft'?-1:1);return
  }
  const trigger=ev.target.closest('[data-picker]')
  if(trigger&&['ArrowUp','ArrowDown'].includes(ev.key)){ev.preventDefault();showPicker(trigger)}
  return
 }
 const items=Array.from(picker.popup.children),i=items.indexOf(document.activeElement)
 const j={ArrowUp:(i-1+items.length)%items.length,ArrowDown:(i+1)%items.length,Home:0,End:items.length-1}[ev.key]
 if(j!==undefined){ev.preventDefault();focusChoice(items[j])}
 if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();closePicker()}
 if(ev.key==='Tab')closePicker()
 if(ev.key==='Enter'&&i>=0){ev.preventDefault();choose(i)}
},true)
window.addEventListener('resize',()=>closePicker(false))
$('view').addEventListener('scroll',()=>{if(picker&&!modal.open&&picker.scroll!==$('view').scrollTop)closePicker(false)})
function render(){
 closePicker(false)
 nav()
 $('main').innerHTML='<section class="github-discovery">'+ (canLookup()?'<div id="lookupRail"></div>':currentRaw.catalogue?.discovery&&view==='pick'&&seek.tab!=='evidence'?discoveryStatus():'')+({pick:catalog,mix:mixes,season:renderSeason})[view]()+'</section>'
 mountInline()
 paintLookup()
 for(const b of document.querySelectorAll('.gh-periods button'))b.setAttribute('aria-pressed',b.classList.contains('on'))
}

const scrollByPage=Object.create(null)
function resetPositions(){for(const key of Object.keys(scrollByPage))scrollByPage[key]=0}
function go(t,top=false){
 modal.close()
 scrollByPage[view]=inlinePanel?.scroll??$('view').scrollTop
 inlinePanel=null;view=t;render()
 $('view').scrollTop=top?0:scrollByPage[t]||0
}
function download(name,value,type){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([value],{type}));a.download='寻鲜_'+(db.demo?'演示_':'')+name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function csv(title,rows){
 const file=rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^\s*[=+\-@]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\r\n')
 download(title+'_'+db.asOf+'.csv','\ufeff'+file,'text/csv;charset=utf-8')
}
function exportPick(){
 csv('选品',[['编号','商品','食材大类','二级分类','商品分区','品种','产地','主体','甜度/5','酸度/5','香气/5','汁水/5','°Bx','口感','批次','品质依据','批发元/kg','报价日','报价规格','到货元/kg','上市','下市','返场复核','状态','跟进','备注','原文','数据来源','线索类型','相关角色','时令参考','选测记录',...Object.values(leadTitles).map(t=>t+' · 资料')],...matched().map(p=>[p.id,p.name,...p.sel.path,variety(p),place(p),p.owner,p.q.sweet,p.q.acid,p.q.aroma,p.q.juice,p.q.brix,p.q.textures.join('、'),p.q.batch,p.q.basis,latest(p),p.market.series.at(-1)?.date,p.market.spec,p.cost,p.w.start,p.w.end,p.w.review,stamp(p).type,taskName(p),local.notes.find(v=>v.id===p.id)?.text,p.evidence[0]?.url,db.label,p.stage,fieldValue(p,'organisation'),fieldValue(p,'season'),sampleState(p)||'历史未知',...Object.keys(leadTitles).map(k=>p.lead?fieldValue(p,k):'')])])
}
function toggleComp(id){
 if(comp.has(id))comp.delete(id)
 else if(comp.size===3){notify('最多对比三款商品');return false}
 else comp.add(id)
 return true
}
function handle(a,k){
 if(a.startsWith('sx'))return handleSourcing(a.slice(2),k)
 const p=byId(k)
 switch(a){
 case 'fieldQuote':return layerDialog(...JSON.parse(k))
 case 'reviewSwitch':reviewMode=k;reviewDoc='';reviewFilter='';return showEvidence()
 case 'localRefresh':return readLocalDelta()
 case 'go':if(k==='pick'&&view==='mix')seek.tab='list';return go(k)
 case 'data':return dataPanel()
 case 'bridge':if(lookup.running)return notify('检索期间请留在工作台，可继续浏览其他板块。')
  if(k==='settings'){clearTimeout(lookup.timer);closePicker(false);window.openPanel?.(k)}return
 case 'load':if(lookup.running)return notify('请等待检索完成后再切换数据。')
  return $('file').click()
 case 'restore':if(lookup.running)return notify('请等待检索完成。');if(canLeave()){modal.close();openData(firstData)}return
 case 'close':return modal.close()
 case 'backup':return download('买手记录_'+db.asOf+'.json',JSON.stringify({schema:'xunxian-notes-1',key,asOf:db.asOf,records:local},null,2),'application/json')
 case 'theme':mode=document.body.dataset.theme==='dark'?'light':'dark';applyTheme();try{localStorage.setItem('xunxian.theme',mode)}catch{};return
 case 'sort':inlinePanel=null;filter.sort=filter.sort===k?'':k;break
 case 'filters':return filters()
 case 'clearFilters':for(const key in attrNames)filter[key]='';inlinePanel=null;modal.close();break
 case 'clearAttr':filter[k]='';inlinePanel=null;break
 case 'compare':return compare()
 case 'toggle':if(!toggleComp(k))return;render();return detail(k)
 case 'removeComp':comp.delete(k);render();return compare()
 case 'clearComp':comp.clear();modal.close();break
 case 'csv':return exportPick()
 case 'profileStep':return stepProfile(+k)
 case 'detail':return detail(k)
 case 'quality':return editRecord(p,'quality')
 case 'windowEdit':return editRecord(p,'window')
 case 'star':{
  const had=local.stars.includes(k)
  local.stars=had?local.stars.filter(v=>v!==k):[...local.stars,k]
  persist();render();if(modal.open)detail(k)
  notify(had?'已取消关注':'已加入关注');return
 }
 case 'note':{
  const text=$('note').value.trim()
  local.notes=local.notes.filter(v=>v.id!==k)
  if(text)local.notes.push({id:k,text})
  noteDrafts.delete(k);$('draftState').textContent=''
  persist();notify(volatile?'已保存到本次会话':'已保存备注');return
 }
 case 'kind':inlinePanel=null;kind=k;break
 case 'shift':offset=+k?offset+Number(k):0;break
 case 'timeline':inlinePanel=null;seek.timeline=!seek.timeline;offset=0;break
 case 'review':case 'reviewList':{
  const ev=eventId(p)
  local.done=local.done.includes(ev)?local.done.filter(v=>v!==ev):[...local.done,ev]
  persist();render()
  if(a==='review')return detail(k)
  notify(local.done.includes(ev)?'已复核，排期保持不变':'已撤回复核');return
 }
 case 'toMarket':return showInline('market',k)
 case 'period':period=+k;break
 case 'follow':{
  const text=actionsFor(p)
  if(!local.todos.some(t=>t.id===k&&t.text===text)){
   local.todos.push({id:k,text});if(!local.stars.includes(k))local.stars.push(k)
   const note=local.notes.find(t=>t.id===k)
   if(note)note.text+='\n'+text;else local.notes.push({id:k,text})
   if(noteDrafts.has(k))noteDrafts.set(k,[noteDrafts.get(k),text].filter(Boolean).join('\n'))
   persist();render();notify('已加入关注与备注')
  }
  detail(k);if($('note').closest('details'))$('note').closest('details').open=true;$('note').scrollIntoView({block:'center'});return
 }
 case 'plan':inlinePanel=null;mixId=k;break
 case 'newMix':return editPlan(null,k==='comparison'?[...comp]:[])
 case 'editMix':return editPlan(local.bundles.find(b=>b.id===k))
 case 'addMix':return pop('加入商品组合',local.bundles.map(b=>btn('append',esc(b.name),JSON.stringify([b.id,k]),'mixbutton')).join(''),btn('append','＋ 新建组合',JSON.stringify(['',k]),'btn primary'),'smallmodal')
 case 'append':{const [plan,id]=JSON.parse(k);return editPlan(local.bundles.find(b=>b.id===plan),[id])}
 case 'dropItem':edit.items.splice(+k,1);return ingredients()
 case 'mixCsv':{
  const b=local.bundles.find(b=>b.id===k),check=bundleCheck(b,byId)
  return csv('商品组合',[['组合','目标日','预算','商品','编号','净重kg','单价元/kg','起始','截止','共同区间','总成本','待核','来源'],...b.items.map(i=>{const r=byId(i.id);return [b.name,b.target,b.budget,r?.name,i.id,i.kg,r?.cost,r?.w.start,r?.w.end,check.start>check.end?'无交集':span(check.start,check.end),check.total?.toFixed(2),check.errors.join('，'),db.label]})])
 }
 }
 render()
}
document.addEventListener('click',ev=>{
 const opt=ev.target.closest('[data-choice]')
 if(opt&&picker)return choose(+opt.dataset.choice)
 const trigger=ev.target.closest('[data-picker]')
 if(trigger)return showPicker(trigger)
 const button=ev.target.closest('[data-a]')
 if(button)return handle(button.dataset.a,button.dataset.k)
 if(ev.target.closest('label,select,input,textarea,a'))return
 const row=ev.target.closest('[data-row]')
 if(row)detail(row.dataset.row)
})
document.addEventListener('input',ev=>{
 const t=ev.target
 if(t.id?.startsWith('sx')&&!ev.isComposing)searchUpdate(t)
 if(t.id==='note'){
  const id=modal.dataset.id
  if(t.value===(local.notes.find(r=>r.id===id)?.text||''))noteDrafts.delete(id)
  else noteDrafts.set(id,t.value)
  $('draftState').textContent=noteDrafts.has(id)?'未保存':''
 }
 if(t.closest('#attrs'))countFilter()
 if(t.closest('#editPlan')){
  if(t.dataset.kg!=null)edit.items[+t.dataset.kg].kg=Number(t.value)
  updateCheck()
 }
})
document.addEventListener('change',ev=>{
 const t=ev.target,k=t.value
 if(t.id.startsWith('sx'))return changeFocus(t)
 if(t.dataset.check){toggleComp(t.dataset.check);render();return}
 if(t.id==='marketId'&&inlinePanel){inlinePanel.id=k;render()}
 if(t.id==='addItem'&&k){edit.items.push({id:k,kg:1});ingredients()}
})
document.addEventListener('submit',ev=>{
 ev.preventDefault()
 if(ev.target.id==='sxFind'){
  searchScope($('sxQuery').value);render();$('view').scrollTop=0
  if(canLookup()&&seek.query.trim())lookup.auto?queueLookup():startLookup()
  return
 }
 if(ev.target.id==='record')return saveEntry(ev.target)
 if(ev.target.id==='attrs'){Object.assign(filter,readFilter());inlinePanel=null;modal.close();render()}
 if(ev.target.id==='editPlan'){
  updateCheck()
  if(!edit.name||!edit.items.length){notify('请填写名称并添加商品');return}
  const i=local.bundles.findIndex(b=>b.id===edit.id)
  if(i===-1)local.bundles.push(edit);else local.bundles[i]=edit
  mixId=edit.id;if(!edit.items.some(i=>byId(i.id)&&inCategory(byId(i.id)))){seek.path=[];seek.query='';seek.searchBase=null}persist();go('mix');notify(volatile?'已保存到本次会话':'已保存组合')
 }
})
$('file').addEventListener('change',async ev=>{
 const file=ev.target.files[0];ev.target.value=''
 if(!file)return
 try{
  const raw=JSON.parse((await file.text()).replace(/^\uFEFF/,''))
  if(raw?.schema==='xunxian-notes-1'){
   if(raw.key!==key||!raw.records)throw Error('记录与数据版本不匹配，请先导入对应数据。')
   if(!confirm('要用备份替换当前版本的关注、备注、复核进度和组合吗？'))return
   const r=raw.records
   const entries=validateEntries(r.entries)
   db=normalize(currentRaw);noteDrafts.clear()
   local={entries,samples:r.samples||{},stars:strings(r.stars).filter(byId),done:strings(r.done),notes:objects(r.notes).filter(n=>byId(n.id)&&typeof n.text==='string'),todos:objects(r.todos).filter(n=>byId(n.id)),bundles:objects(r.bundles).map(cleanMix).filter(b=>b.name&&b.id)}
   applyEntries();persist();mixId=local.bundles[0]?.id;go('pick');notify('已导入买手记录');return
  }
  if(!canLeave())return
  openData(raw);modal.close();notify('已载入 '+db.products.length+' 条商品记录')
 }catch(err){notify('无法导入 · '+err.message)}
})

// 手工录入保留在本机数据版本内。重用 normalize 校验覆盖数据，避免覆盖原始快照。
function applyEntries(){
 for(const p of db.products){
  const entry=local.entries.find(v=>v.id===p.id)
  if(!entry)continue
  if(entry.quality)p.q=entry.quality
  if(entry.window)p.w=entry.window
 }
}
function validateEntries(items){
 return objects(items).filter(t=>byId(t.id)).map(t=>{
  const v=normalize({products:[{id:t.id,name:'核验',quality:t.quality,window:t.window}]}).products[0]
  return {id:t.id,quality:t.quality?v.q:null,window:t.window?v.w:null}
 })
}
function editRecord(p,what){
 const tasting=what==='quality',q=p.q,w=p.w
 const field=(k,t,val,type='text',params='')=>`<label>${t}<input name="${k}" type="${type}" value="${esc(val??'')}" ${params}></label>`
 const points=(k,t)=>field(k,t,q[k],'number','min="0" max="5" step="0.1" placeholder="未测"')
 const body=tasting?`<p class="help">记录同一批次。感官分为 0–5，未测项目留空。</p>
 <div class="formgrid">${field('batch','样品批次',q.batch,'text','maxlength="60" required')}${field('date','品鉴日',q.date||db.asOf,'date','required')}
 ${points('sweet','感知甜度')}${points('acid','酸度')}${points('aroma','香气')}${points('juice','汁水感')}
 ${field('brix','可溶性固形物（°Bx）',q.brix,'number','step="0.1" min="0" max="100" placeholder="未测"')}${field('textures','口感（顿号隔开）',q.textures.join('、'),'text','maxlength="100"')}</div>
 ${field('basis','依据或测量方法',q.basis,'text','maxlength="160" required placeholder="例如 到货盲评，手持折光仪"')}`:
 `<p class="help">填写计划在售区间。返场复核日用于提醒买手复查，不会自动恢复销售。</p>
 <div class="formgrid">${field('start','计划上市日',w.start,'date')}${field('end','计划下市日',w.end,'date')}${field('review','返场复核日',w.review,'date')}${field('reason','退出原因',w.reason,'text','maxlength="120" placeholder="例如 尾批品质波动"')}</div>
 ${field('check','下一步核对事项',w.check,'text','maxlength="200"')}${field('source','日期依据',w.source,'text','maxlength="160" required placeholder="例如 买手排期，尚待确认"')}
 <label class="check"><input type="checkbox" name="confirmed" ${w.confirmed?'checked':''}>已核准上架排期</label>`
 pop(tasting?'记录品鉴':'编辑上架排期',`${product(p)}<form id="record" data-p="${esc(p.id)}" data-type="${what}">${body}<p class="help">仅在当前数据版本保留最近一次填写。原始文件保持不变。</p><p class="formerror" role="alert" id="error"></p></form>`,btn('detail','取消',p.id)+'<button type="submit" form="record" class="btn primary">保存并更新</button>','smallmodal')
}
function saveEntry(form){
 const input=Object.fromEntries(new FormData(form)),id=form.dataset.p,type=form.dataset.type
 if(type==='quality'){
  if(!input.batch.trim()||!input.basis.trim())return $('error').textContent='请填写样品批次和测量依据。'
  for(const k of ['sweet','acid','aroma','juice','brix'])input[k]=input[k]===''?null:Number(input[k])
  input.textures=uniq(input.textures.split(/[,，、]/).map(x=>x.trim()))
 }else{
  if(!input.source.trim())return $('error').textContent='请写明日期依据。'
  if(!!input.start!==!!input.end||input.start>input.end)return $('error').textContent='请填写完整的上市与下市日期，下市日不能早于上市日。'
  if(input.review&&input.end&&input.review<=input.end)return $('error').textContent='返场复核日应晚于本次计划下市日。'
  if(!input.start&&!input.review)return $('error').textContent='请填写计划区间或返场复核日。'
  input.confirmed=!!input.start&&input.confirmed==='on'
 }
 const entry=local.entries.find(v=>v.id===id)||{id}
 try{
  const [validated]=validateEntries([{...entry,[type]:input}])
  if(type==='window')local.done=local.done.filter(v=>v!==eventId(byId(id)))
  local.entries=local.entries.filter(v=>v.id!==id).concat(validated)
  applyEntries();persist();render();modal.close();notify('已更新'+(type==='window'?'上架排期':'品鉴记录')+(volatile?' · 当前会话有效':''))
 }catch(error){$('error').textContent=error.message}
}

try{
 firstData=initialData;openData(initialData)
 const [section,id]=location.hash.split('/')
 if(section==='#review'&&latestReview()?.pages)showEvidence()
 else if(section==='#seed'&&currentRaw.catalogue?.discovery?.foundation){
  setCategory([]);handleSourcing('Tab','foundation')
  if(id&&byId(id)?.lead?.seed?.length)detail(id)
 }
 else if(section==='#regions'&&currentRaw.regional){
  setCategory(matchPath(decodeURIComponent(id||'杨梅')).slice(0,3))
  const p=matched().find(x=>x.layers&&x.sel.regions.length>=2)||matched().find(x=>x.layers)
  if(p)showInline('atlas',p.id)
 }
 else if(section==='#focus'&&currentRaw.nutrition?.featured){
  if(id)setCategory(matchPath(decodeURIComponent(id)))
  else{setCategory([]);handleSourcing('Tab','focus')}
 }
 else if(section==='#varieties'&&currentRaw.catalogue?.discovery?.monitor?.recall){
  setCategory([]);handleSourcing('Tab','recovered')
 }
 else if(section==='#cultivar'&&id&&currentRaw.catalogue?.discovery){
  const path=matchPath(decodeURIComponent(id))
  if(path.length)setCategory(path)
 }
 else if(['#nutrients','#selling'].includes(section)&&currentRaw.nutrition?.stats?.products){
  setCategory([]);handleSourcing('Tab',section.slice(1))
  if(id&&byId(id)?.lead&&matched().some(p=>p.id===id))detail(id)
 }
 else if(['#fruit','#details'].includes(section)&&currentRaw.catalogue?.discovery){
  setCategory(['水果']);handleSourcing('Tab',section==='#details'?'supplemented':'found')
  if(id&&byId(id)?.lead&&matched().some(p=>p.id===id))detail(id)
 }
}catch(err){
 $('main').innerHTML=empt('数据读取失败',esc(err.message),btn('load','选择其他文件'))
}

