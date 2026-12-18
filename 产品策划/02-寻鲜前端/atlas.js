// Local physical basemap from Natural Earth. D3 projects only supplied WGS84 coordinates.
let geographyCache

function primaryCv(all){
 const towns=new Map()
 for(const p of all){
  const key=cvKey(p)
  if(!p.sel.cv)continue
  if(!towns.has(key))towns.set(key,new Set())
  if(p.sel.area.town)towns.get(key).add(place(p))
 }
 return [...towns.keys()].sort((a,b)=>towns.get(b).size-towns.get(a).size)[0]||(all.length?cvKey(all[0]):'')
}
function mapData(){
 if(regionalMapAvailable())return regionalData()
 const all=detailPool()
 const keys=uniq(all.map(p=>cvKey(p)))
 const cv=seek.areaCv==='*'?'*':keys.includes(seek.areaCv)?seek.areaCv:primaryCv(all)
 const family=all.filter(p=>cv==='*'||cvKey(p)===cv)
 const local=family.filter(p=>seek.areaPath.every((v,i)=>v===p.sel.area[areas[i]]))

 if(cv==='*'){
  const groups=local.map(p=>({key:p.id,rows:[],name:p.sel.area.county||p.sel.area.city||p.sel.area.province||'产区待核',p}))
  const current=groups.find(g=>g.p.id===seek.areaId)||groups[0]
  return {all,keys,cv,family,local,level:0,groups,current,overview:true}
 }
 const level=seek.areaLevel
 const areaKey=p=>p.sel.area[areas[level]]?JSON.stringify(areas.slice(0,level+1).map(k=>p.sel.area[k])):''
 const scores=rankedData(local,areaKey,seek.basis)
 const groups=scores.ranked.map(r=>({...r,name:r.p.sel.area[areas[level]]}))
 for(const r of scores.unranked){
  const k=areaKey(r.p)
  if(k&&groups.some(g=>g.key===k))continue
  groups.push({key:k,rows:[r],p:r.p,points:null,name:r.p.sel.area[areas[level]]||areaParts(r.p).at(-1)||'产区待核'})
 }
 const current=groups.find(g=>g.p.id===seek.areaId)||groups[0]
 return {all,keys,cv,family,local,level,scores,groups,current}
}
function setAtlasProduct(p){
 seek.regMode='goods';seek.regTrail=[]
 seek.areaCv=p?.sel.cv||p?.layers?cvKey(p):'*'
 seek.areaId=p?.id||'';seek.areaPath=[]
 const records=detailPool().filter(v=>cvKey(v)===seek.areaCv)
 seek.areaLevel=p?.layers?0:[3,2,1,0].find(i=>records.some(v=>v.sel.area[areas[i]]))??0
 resetZoom()
}
function resetZoom(){seek.scale=1;seek.pan=[0,0]}
function baseVectors(){
 if(!geographyCache)geographyCache=baseGeography.map(layer=>layer.map(seq=>{
  const points=[]
  let x=0,y=0
  for(let i=0;i<seq.length;i+=2){
   x+=seq[i];y+=seq[i+1]
   points.push([x/1000,y/1000])
  }
  return points
 }))
 return geographyCache
}
function precisionOf(p){
 return ['省','市','县','乡镇','村','基地'].indexOf(p.sel.area.precision)
}
function drawAtlasMap(m){
 const w=580,h=365,cx=w/2,cy=h/2
 const pins=m.groups.filter(g=>g.p.sel.coord&&precisionOf(g.p)>=m.level&&g.key)
 const coords=pins.map(g=>g.p.sel.coord)
 const extent=coords.length?coords:[[86,21],[125,48]]
 const xs=extent.map(c=>c[0]),ys=extent.map(c=>c[1])
 const pad=coords.length===1?[6,2,0.45,0.16,.05][m.level]:.04
 const projection=atlasD3.geoMercator().fitExtent([[85,65],[w-85,h-65]],{type:'MultiPoint',coordinates:[[Math.min(...xs)-pad,Math.min(...ys)-pad],[Math.max(...xs)+pad,Math.max(...ys)+pad]]})
 const t=projection.translate()
 projection.translate([cx+(t[0]-cx)*seek.scale+seek.pan[0],cy+(t[1]-cy)*seek.scale+seek.pan[1]]).scale(projection.scale()*seek.scale)
 mapProjection=projection
 const path=atlasD3.geoPath(projection.clipExtent([[-400,-280],[w+400,h+280]])).digits(1)
 const vectors=baseVectors().map((layer,i)=>{
  const g=i===2?{type:'MultiLineString',coordinates:layer}:{type:'MultiPolygon',coordinates:layer.map(r=>[r])}
  return `<path class="sx-geo-${i}" d="${path(g)||''}"/>`
 }).join('')

 const center=projection.invert([cx,cy])
 const terrain=projection.scale()>12500&&center[0]>121&&center[0]<122&&center[1]>28&&center[1]<29
 const relief=terrain?terrainZJ.map(layer=>`<path class="sx-relief" d="${path({type:'MultiPolygon',coordinates:layer})||''}"/>`).join(''):''
 const taken=[]

 const displayed=[]
 const sorted=pins.slice().sort((a,b)=>Number(b===m.current)-Number(a===m.current))
 for(const g of sorted){
  const [x,y]=projection(g.p.sel.coord)
  if(x<0||y<0||x>w||y>h)continue
  const sibling=m.overview&&displayed.find(c=>Math.hypot(c.x-x,c.y-y)<39)
  if(sibling)sibling.items.push(g)
  else displayed.push({x,y,items:[g]})
 }
 const labels=displayed.map(({x,y,items})=>{
  const g=items[0],p=g.p
  const name=items.length===1?(p.layers?p.province+' · 省级':g.name):(uniq(items.map(it=>it.p.sel.area.province)).join(' / ')||'附近')+' · '+items.length+' 条'
  if(x<0||y<0||x>w||y>h)return ''
  const width=Math.min(160,Math.max(66,name.length*13+24))
  let a,b,ok=false
  for(let dy of [-48,16,-82,50,-116,84,118,-150])for(let dx of [0,-width/2-14,width/2+14]){
   if(ok)break
   a=Math.max(8,Math.min(w-width-8,x-width/2+dx));b=y+dy
   if(b<7||b>h-37||a+width>w-54&&b<122)continue
   ok=!displayed.some(pt=>pt.x>a-11&&pt.x<a+width+11&&pt.y>b-10&&pt.y<b+38)&&!taken.some(([u,v,z])=>Math.abs(b-v)<34&&a<u+z+5&&a+width+5>u)
  }
  if(ok)taken.push([a,b,width])
  return `<g class="sx-pin ${g===m.current?'active':''} ${!m.overview&&g.points==null?'muted':''}" data-a="${items.length>1?'sxCluster':'sxSpot'}" data-k="${esc(p.id)}" role="button" tabindex="0" aria-label="${esc(name)}，${m.overview?esc(p.sel.cv):g.points??'未入榜'}"><title>${items.length>1?'放大查看 · ':''}${esc(items.slice(0,10).map(it=>place(it.p)+' · '+it.p.sel.area.precision+'精度').join(' / '))}</title>
   ${ok?`<path d="M${x} ${y}L${a+width/2} ${b+14}"/><rect x="${a}" y="${b}" width="${width}" height="28" rx="8"/><text x="${a+width/2}" y="${b+18}" text-anchor="middle">${esc(name.length>10?name.slice(0,9)+'…':name)}</text>`:''}
   <circle cx="${x}" cy="${y}" r="12" opacity=".2"/><circle class="sx-dot" cx="${x}" cy="${y}" r="6"/></g>`
 }).join('')
 const kmPerPixel=111.32*Math.cos(projection.invert([cx,cy])[1]*Math.PI/180)*180/Math.PI/projection.scale()
 const length=[2000,1000,500,200,100,50,20,10,5,2,1,.5,.2,.1].find(n=>n/kmPerPixel<=97)||.1
 const grid=Array.from({length:32},(_,i)=>`M${(i-9)*44},-280v925M-400,${(i-9)*44}h1380`).join('')
 return `<div class="sx-map"><svg id="geoSurface" viewBox="0 0 580 365" aria-label="区域点位图" role="group">${vectors}${relief}<path class="sx-graticule" d="${grid}"/>
 <text class="sx-north" x="26" y="25">N</text><path class="sx-compass" d="M30 30l-6 18 6-4 6 4z"/>
 <path class="sx-ruler" d="M20 340v5h${length/kmPerPixel}v-5"/><text class="sx-north" x="20" y="336">${length} km</text>${labels}</svg>
 <div class="sx-maptools">${action('Zoom','1','＋','square','放大')}${action('Zoom','-1','−','square','缩小')}${action('Zoom','0',icon('ScanSearch'),'square','复位')}</div>
 ${!pins.length?'<div class="sx-nomap">缺少该层级坐标，保留产区名单</div>':''}
 <div class="sx-attribution">Natural Earth${terrain?' / Mapzen · USGS 地形':''} · ${db.demo?'模拟点位':'区域参考'} · ${pins.length} 条定位记录${pins.some(v=>v.p.layers)?' · DataV 省级示意，非基地位置':''}</div></div>`
}
function renderAtlas(){
 const m=mapData()
 if(m.regional)return renderRegional(m)
 const opts=m.keys.map(k=>{
  const s=JSON.parse(k)
  return [k,[s[2],s[3]||'品种待核'].join(' · ')]
 })
 opts.unshift(['*','全部品种'])
 const selectors=[0,1,2,3].map(i=>{
  const rows=m.family.filter(p=>seek.areaPath.slice(0,i).every((v,j)=>v===p.sel.area[areas[j]]))
  const options=uniq(rows.map(p=>p.sel.area[areas[i]]))
  if(i>seek.areaPath.length||!options.length)return ''
  return select('sxArea'+i,'全部'+areaNames[i],options,seek.areaPath[i]||'')
 }).join('')
 const chosen=m.current,p=chosen?.p
 const picks=m.overview?m.groups.map(g=>action('Spot',g.p.id,`<span>${icon('MapPin')}</span><div><b>${esc(g.p.sel.cv||g.p.name)}</b><small>${esc(place(g.p))}</small></div>${icon('ChevronRight')}`,'sx-localrow'+(g===chosen?' is-on':''))).join(''):m.groups.map(g=>action('Spot',g.p.id,`<span class="sx-index ${g.rank?'top':''}">${m.scores.ranked.length>1?g.rank||'—':'—'}</span><div><b>${esc(g.name)}</b><small>${esc(place(g.p))}</small></div><strong>${g.points!=null?g.points.toFixed(1):'待核'}</strong>`,'sx-localrow'+(g===chosen?' is-on':''))).join('')
 return `<div class="sx-line wrap sx-mapfilter">${selectOne('MapCV','选择品种',opts,m.cv)}${selectors||'<span class="sx-muted">区划待补</span>'}${seek.areaPath.length?action('AreaClear','','清除地区'):''}<span class="sx-spacer"></span><span class="sx-muted">${seek.month} 月</span>${action('Tags','',esc(seek.market)+' · 客群偏好')}</div>
 <div class="sx-atlas"><div id="geoBox">${drawAtlasMap(m)}</div>
 <aside>${m.overview?`<div class="spread"><h3>产地分布</h3><small>${m.local.length} 条记录</small></div>`:`<div class="spread"><h3>产区榜</h3>${selectOne('Level','比较层级',areaNames.map((t,i)=>[String(i),'按'+t]),String(seek.areaLevel))}</div>`}
 <div class="sx-places">${picks||'<p>没有匹配产区</p>'}</div>
 <div class="sx-muted">${m.overview?'选择一个品种，查看同品种产区榜':`${m.scores.ranked.length===1?'仅 1 个合格产区':m.scores.ranked.length+' 个产区入榜'} · ${m.scores.unranked.length} 条未入榜　${action('Rules','','规则')}`}</div></aside></div>
 ${p?`<div class="sx-inspect"><div class="sx-line wrap"><b>${esc(place(p))}</b>${badge(p.sel.cv||'品种待核')}${badge('最佳赏味 · '+peakLabel(p),phase(p)==='最佳赏味'?'positive':'')}<span class="sx-spacer"></span>${m.overview&&p.sel.cv?action('SwapAtlas',p.id,'对比产区','btn primary small'):''}${!canLookup()&&(!p.sel.coord||precisionOf(p)<m.level)?action('Supplement',p.id,'导出补查任务','btn small'):''}${reasonBtn(p.id)}</div>
 <div class="sx-geodetail"><div><h3>原生禀赋</h3>${terroirText(p)}</div><div><h3>区划与样本</h3>${p.address?`<p>${esc(p.address)}</p>`:''}<p>${esc([p.sel.area.code,p.sel.area.precision?p.sel.area.precision+'级位置':'位置待核',p.owner].filter(Boolean).join(' · '))}</p><p>${m.overview?esc(phase(p)+' · '+p.sel.method):chosen.points==null?esc(chosen.rows[0].missing.join(' · ')):esc([m.scores.basis,seek.mode,seek.market,seek.tags.join('、')].filter(Boolean).join(' · '))}</p></div></div></div>`:empt('暂无可比较的产区','可以查商品或补充产地信息。')}
 ${m.scores?.unranked.length?`<details><summary>未入榜批次 · ${m.scores.unranked.length}${icon('ChevronDown')}</summary>${m.scores.unranked.map(r=>`<div class="sx-miss"><span>${esc(place(r.p))}</span><small>${esc(r.missing.join(' · '))}</small>${reasonBtn(r.p.id)}</div>`).join('')}</details>`:''}`
}
let dragMap,mapProjection
document.addEventListener('pointerdown',e=>{
 if(!e.target.closest('#geoSurface')||e.target.closest('.sx-pin')||e.button!==0)return
 const el=$('geoSurface')
 el.setPointerCapture(e.pointerId)
 dragMap={el,x:e.clientX,y:e.clientY,ratio:580/el.clientWidth}
})
document.addEventListener('pointermove',e=>{
 if(dragMap)dragMap.el.style.transform=`translate(${e.clientX-dragMap.x}px,${e.clientY-dragMap.y}px)`
})
function endMapDrag(e){
 if(!dragMap)return
 const {x,y,ratio}=dragMap;dragMap=null
 seek.pan[0]+=(e.clientX-x)*ratio;seek.pan[1]+=(e.clientY-y)*ratio
 if($('geoBox'))$('geoBox').innerHTML=drawAtlasMap(mapData())
}
document.addEventListener('pointerup',endMapDrag)
document.addEventListener('pointercancel',endMapDrag)

