// Geographic reference areas stay separate from field coordinates and tasting scores.
const mapNames=new WeakMap()
function namesOf(frames){
 if(!mapNames.has(frames)){
  const names={}
  for(const group of Object.values(frames))for(const [id,name] of group)names[id]=name
  mapNames.set(frames,names)
 }
 return mapNames.get(frames)
}
const mapShort=s=>s.replace(/壮族自治区|维吾尔自治区|回族自治区|特别行政区|自治区|省$|市$/,'')
function regionalMapAvailable(){
 return !!(currentRaw?.regional?.frames&&byId(inlinePanel?.id)?.layers)
}
function regionalData(){
 const p=byId(inlinePanel.id)
 const all=db.products.filter(x=>x.goods===p.goods&&x.layers&&x.category===p.category)
 const frames=currentRaw.regional.frames,names=namesOf(frames)
 const eligible=x=>x&&!x.focusNote&&!x.lead?.ambiguous&&!x.lead?.otherCard
 const trail=seek.regTrail||[]
 const options=x=>eligible(x)&&x.sel.regions?.length?[x.sel.regions,...(x.sel.moreRegions||[])]:[]
 const paths=x=>{const a=options(x);return a.find(v=>samePath(v,trail))||a[0]||[]}
 const direct=all.filter(x=>paths(x).length)
 const related=objects(p.lead?.registerLinks).map(r=>({p:byId(r.id),r})).filter(a=>a.p&&a.p.goods===p.goods&&paths(a.p).length&&eligible(p))
 const mode=seek.regMode||'goods'
 const family=mode==='one'?[p]:mode==='related'?Array.from(new Set(related.map(a=>a.p))):direct
 const located=family.filter(v=>paths(v).length)
 const local=located.filter(x=>samePath(paths(x),trail))
 const parent=trail.at(-1)||'100000'
 const layer=frames[parent]?parent:trail.at(-2)||'100000'
 const depth=layer==='100000'?0:trail.indexOf(layer)+1
 const regions=frames[layer]||[]
 const count=new Map()
 for(const x of located){
  const unique=new Set(options(x).filter(a=>samePath(a,trail.slice(0,depth))).map(a=>a[depth]).filter(Boolean))
  for(const k of unique)count.set(k,1+(count.get(k)||0))
 }
 const groups=regions.filter(([k])=>count.has(k)).map(([k,name])=>({key:k,name,n:count.get(k)})).sort((a,b)=>b.n-a.n||a.name.localeCompare(b.name,'zh-CN'))
 const selected=local.find(x=>x.id===seek.areaId)||local.find(x=>x.id===p.id)||local[0]
 const focusId=paths(selected)[depth]
 return {regional:true,p,all,keys:[],cv:'*',frames,names,paths,options,local,mode,related,direct,located,regions,layer,depth,parent,trail,groups,count,focusId,current:{p:selected||p},selected,overview:true}
}
function regionZoom(delta,x=335,y=225){
 const prev=seek.scale
 const z=delta===0?1:Math.max(1,Math.min(6,prev*(delta>0?1.38:1/1.38)))
 const ratio=z/prev
 seek.pan=[x-335+(seek.pan[0]+335-x)*ratio,y-225+(seek.pan[1]+225-y)*ratio]
 seek.scale=z;regionTransform()
}
function regionTransform(){
 const pane=$('regCanvas')
 if(!pane)return
 const z=seek.scale
 seek.pan=seek.pan.map((v,j)=>Math.max(-(z-1)*(j?225:335),Math.min((z-1)*(j?225:335),v)))
 pane.setAttribute('transform','translate('+(335+seek.pan[0])+' '+(225+seek.pan[1])+') scale('+z+') translate(-335 -225)')
 const t=$('regScale');if(t)t.textContent=Math.round(z*100)+'%'
}
function regionPick(a,key){
 if(!regionalMapAvailable())return
 const m=regionalData()
 if(a==='RegZoom')return regionZoom(+key)
 if(a==='RegMode'){seek.regMode=key;seek.regTrail=[];seek.areaId=m.p.id}
 if(a==='RegBack'){seek.regTrail=m.trail.slice(0,+key);seek.areaId=''}
 if(a==='RegArea'){
  seek.regTrail=[...m.trail.slice(0,m.depth),key]
  seek.areaId=m.local.some(x=>x.id===seek.areaId&&m.options(x).some(v=>samePath(v,seek.regTrail)))?seek.areaId:''
 }
 if(a==='RegRow'){
  const rec=byId(key);if(!rec)return
  seek.areaId=key;seek.regTrail=m.paths(rec).slice()
 }
 if(a==='RegLocate'){
  const point=m.paths(m.p)
  if(!point.length)return
  const multi=m.options(m.p).length>1
  seek.regMode=multi?'one':'goods';seek.regTrail=multi?[]:point.slice();seek.areaId=m.p.id
 }
 resetZoom();render()
}
function drawDistricts(m){
 const max=Math.max(1,...m.count.values())
 const taken=[],labels=[],surfaces=[]
 const ordered=m.regions.slice().sort((a,b)=>Number(b[0]===m.focusId)-Number(a[0]===m.focusId)||(m.count.get(b[0])||0)-(m.count.get(a[0])||0))
 for(const [id,name,x,y,path] of ordered){
  const count=m.count.get(id)||0
  const current=id===m.focusId
  const level=count?Math.max(1,Math.ceil(Math.sqrt(count/max)*4)):0
  const desc=esc(name+' · '+count+' 条产地记录')
  const props=count?' data-a="sxRegArea" data-k="'+id+'" role="button" tabindex="0" aria-label="'+desc+'"':''
  const cls='reg-land r'+level+(current?' here':'')+(count?' filled':'')
  const short=mapShort(name)
  surfaces.unshift('<path class="'+cls+'" d="'+path+'" fill-rule="evenodd"'+props+'><title>'+desc+'</title></path>')
  if(!name)continue
  if(!count&&(!m.trail.length&&!['新疆','西藏','内蒙古','黑龙江','青海','四川','台湾','云南','海南','北京','广东','上海'].includes(short)||m.regions.length>50))continue
  const label=short.length>6?short.slice(0,5)+'…':short
  const w=label.length*14+(count?String(count).length*9+21:1),h=count?24:17
  let pos=null
  for(const [dx,dy] of (count?[[0,0],[0,-25],[0,25],[40,0],[-40,0],[38,23],[-38,-23],[65,-21],[-65,26]]:[[0,0]])){
   const u=Math.min(658-w,Math.max(6,x-w/2+dx)),v=y-h/2+dy
   if(v<5||v+h>438||v<128&&u+w>608||taken.some(([a,b,c,d])=>u<a+c+4&&u+w>a-4&&v<b+d+3&&v+h>b-3))continue
   pos=[u,v,w,h];break
  }
  if(!pos)continue
  const [u,v]=pos;taken.push(pos)
  labels.push('<g class="reg-lab'+(current?' here':'')+(count?' filled':'')+'" '+(count?'data-a="sxRegArea" data-k="'+id+'"':'')+'><title>'+desc+'</title>'+
  (count?'<path d="M'+x+' '+y+'L'+(u+w/2)+' '+(v+h/2)+'"/><rect x="'+u+'" y="'+v+'" width="'+w+'" height="'+h+'" rx="6"/>':'')+
  '<text x="'+(u+w/2)+'" y="'+(v+h/2+5)+'" text-anchor="middle">'+esc(label)+(count?' '+count:'')+'</text></g>')
 }
 return '<div class="reg-map"><svg id="regMap" viewBox="0 0 670 450" role="group" aria-label="行政区产地分布"><g id="regCanvas">'+surfaces.join('')+labels.join('')+'</g></svg>'+
 '<div class="reg-tools">'+action('RegZoom','1','＋','square','放大')+action('RegZoom','-1','−','square','缩小')+action('RegZoom','0',icon('ScanSearch'),'square','恢复缩放')+'<small id="regScale">100%</small></div>'+
 '<div class="reg-key"><span>记录少</span><i></i><i></i><i></i><i></i><span>多</span></div><small class="reg-credit">DataV · 区域示意</small></div>'
}
function renderRegional(m){
 const {p,trail,mode,groups,selected,local}=m
 const crumb=['全国',...trail.map(k=>m.names[k])].map((v,i)=>i===trail.length?'<strong>'+esc(v)+'</strong>':action('RegBack',String(i),esc(v),'text')).join(icon('ChevronRight'))
 const modeButton=(k,label)=>action('RegMode',k,esc(label),'reg-tab'+(mode===k?' active':''))
 const location=m.paths(p)
 const head=modeButton('goods',p.goods+'全分区')+modeButton('one','仅当前品种')+(m.related.length?modeButton('related','关联地标'):'')
 const selectedCodes=m.paths(selected)
 const multi=m.options(selected).length>1
 const named=multi&&!trail.length?m.options(selected).length+' 个产区':selectedCodes.map(x=>m.names[x]).join(' · ')
 const summary=mode==='related'?'地标文件列明可用的品种。范围仅代表相关地标，供货主体和用标资格须另核。':!location.length?'「'+p.name+'」尚无可定位的产地。'+(mode==='goods'?'下图仅展示同一商品分区的其他记录。':'可切换到全分区查看已有产区。'):''
 const hierarchy=m.frames[m.parent]&&groups.length&&m.located.length
 const list=hierarchy?groups.map(g=>action('RegArea',g.key,'<b>'+esc(g.name)+'</b><span>'+g.n+' 条</span>'+icon('ChevronRight'),'reg-row'+(g.key===m.focusId?' current':''))).join(''):''
 const rows=(hierarchy?local.filter(x=>m.paths(x).length===trail.length):local).map(r=>action('RegRow',r.id,'<b>'+esc(r.name)+'</b><span>查看</span>'+icon('ChevronRight'),'reg-row'+(r===selected?' current':''))).join('')
 const linkRecord=m.related.find(a=>a.p===selected)?.r
 const source=selected&&fieldRef(selected,'origin')
 const reason=selected&&sellingTraits(selected)[0]
 const spot=selected?'<div class="reg-card"><div class="sx-line wrap"><strong>'+esc(selected.name)+'</strong><span>'+esc(named)+'</span><span class="sx-spacer"></span>'+btn('detail','商品档案',selected.id,'sx-link')+'</div><p>产地记录　'+esc(selected.origin)+(source?.role&&source.role!=='品种原文'?' · '+esc(source.role):'')+'　'+(source?.url?link(source.url,'原文依据'):'')+(mode==='related'&&linkRecord?.url?'　'+link(linkRecord.url,'用种文件'):'')+'</p>'+(reason?'<p>'+esc(reason.label)+'　'+esc(reason.v)+'</p>':'')+'</div>':''
 const misses=m.all.length-m.direct.length
 return '<div class="reg-shell"><div class="reg-line"><div class="reg-tabs">'+head+'</div><span class="sx-spacer"></span>'+(location.length?action('RegLocate','','定位当前产区','sx-link'):'')+'<span class="reg-muted">'+(mode==='goods'?'可定位 '+m.direct.length+' · 未定位 '+misses:'可定位 '+m.located.length)+'</span></div>'+
 (summary?'<p class="reg-note">'+esc(summary)+'</p>':'')+'<div class="reg-line reg-crumbs">'+crumb+'<span class="sx-spacer"></span>'+(trail.length?action('RegBack',String(trail.length-1),'返回上一级','sx-link'):'')+'</div>'+
 '<div class="reg-grid">'+drawDistricts(m)+'<aside><div class="spread"><b>'+(hierarchy?'产区分布':'产地记录')+'</b><small>'+local.length+' 条</small></div><div class="reg-list">'+(list+rows||'<p>当前范围暂无可定位的产地。</p>')+'</div><p class="reg-muted">同一档案可分布于多省，总数去重。含试验地和种质来源，不能据此确认供货基地。</p></aside></div>'+spot+'</div>'
}
let regionDrag=null
document.addEventListener('wheel',e=>{
 const svg=e.target.closest('#regMap')
 if(!svg||!e.deltaY||e.ctrlKey)return
 e.preventDefault()
 const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse())
 regionZoom(-Math.sign(e.deltaY),p.x,p.y)
},{passive:false})
document.addEventListener('pointerdown',e=>{
 const svg=e.target.closest('#regMap')
 if(!svg||e.button!==0||seek.scale<=1)return
 regionDrag={x:e.clientX,y:e.clientY,id:e.pointerId,svg,pan:seek.pan.slice(),ratio:1/svg.getScreenCTM().a}
})
document.addEventListener('pointermove',e=>{
 const d=regionDrag;if(!d||e.pointerId!==d.id)return
 const x=e.clientX-d.x,y=e.clientY-d.y
 if(Math.hypot(x,y)<4&&!d.moved)return
 d.moved=true;d.svg.setPointerCapture(d.id)
 seek.pan=[d.pan[0]+x*d.ratio,d.pan[1]+y*d.ratio];regionTransform()
})
for(const e of ['pointerup','pointercancel'])document.addEventListener(e,()=>regionDrag=null)
document.addEventListener('keydown',e=>{
 const k=e.target.closest('#regMap [data-a]')
 if(k&&['Enter',' '].includes(e.key)){e.preventDefault();regionPick('RegArea',k.dataset.k)}
})
