
function changeFocus(t){
 const k=t.id.slice(2),v=t.value
 if(k==='EditMarket')return
 if(k.startsWith('Ingredient')){
  editPath=editPath.slice(0,+k.at(-1));if(v)editPath.push(v)
  return ingredients()
 }
 if(k==='PrioritySort'){seek.prioritySort=v;slicePage=0}
 else if(k==='Market')seek.market=v
 else if(k==='Month')seek.month=+v
 else if(k==='Mode')seek.mode=v
 else if(k==='Basis')seek.basis=v
 else if(k.startsWith('Area')){
  const n=+k.at(-1)
  seek.areaPath=seek.areaPath.slice(0,n)
  if(v)seek.areaPath.push(v)
  seek.areaLevel=Math.min(3,seek.areaPath.length)
  if(seek.areaPath.length===3&&!mapData().local.some(p=>p.sel.area.town))seek.areaLevel=2
  seek.areaId='';resetZoom()
 }else if(k==='Level'){seek.areaLevel=+v;seek.areaId='';resetZoom()}
 else if(k==='MapCV'){
  if(v==='*'){seek.areaCv='*';seek.areaPath=[];seek.areaId='';resetZoom()}
  else setAtlasProduct(detailPool().find(p=>cvKey(p)===v))
 }else return
 if(['Market','Month','Mode','Basis'].includes(k)){
  inlinePanel=null
  if(seek.tab==='pending')seek.tab='rank'
 }
 render()
}
function handleSourcing(actionName,k){
 if(['RegArea','RegBack','RegRow','RegMode','RegZoom','RegLocate'].includes(actionName))return regionPick(actionName,k)
 switch(actionName){
  case 'PriorityInfo':return pop('选品排序依据','<p>优先展示有明确对照、评比获奖、非遗技艺或特色工艺依据的候选。同类依据只计算一次，随后参考可辨识的风味、成分、外观和采后表现。</p><p>同分时，详情较完整的排在前面。单果重、包装重量和价格不计入特色排序。只有名称的线索和存在归属疑问的记录靠后。</p><p>排序用于安排看样顺序。奖项以当次参评对象为准，非遗对应制作技艺。不同产地和批次的营养含量不直接比较。通过核样的商品仍按「品种榜」中的品鉴规则单独评估。</p>',btn('close','知道了'),'smallmodal')
  case 'Folder':return setCategory(JSON.parse(k))
  case 'BranchSearch':return openBranchSearch(JSON.parse(k))
  case 'BranchMode':return openBranchSearch(lookup.draft.path,k==='new',true)
  case 'BranchResults':return showBranchResults()
  case 'Feedback':return showFeedback(k)
  case 'FeedbackPage':return showFeedback(lookup.branchResult.tab,Number(k))
  case 'BranchRetry':return openBranchSearch(k?JSON.parse(k):lookup.branchResult.path,lookup.branchResult.fresh)
  case 'BranchExport':modal.close();return download('检索任务.json',JSON.stringify(lookup.draft,null,2),'application/json')
  case 'ResetPath':return setCategory([])
  case 'Request':case 'Supplement':case 'Findings':case 'StopAuto':case 'LookupRun':case 'Dismiss':
   return lookupAction(actionName,k)
  case 'DetailSearch':return startLookup(byId(k),true)
  case 'MarketRefresh':return startLookup(byId(k),false,'market')
  case 'NewOnly':return openBranchSearch(seek.path.slice(0,3),true)
  case 'Tags':return tagEditor()
  case 'Untag':seek.tags=seek.tags.filter(v=>v!==k);inlinePanel=null;seek.tab='rank';break
  case 'ClearTags':for(const el of modal.querySelectorAll('.sx-tag-editor input'))el.checked=false;return
  case 'ApplyTags':
   seek.market=$('sxEditMarket').value
   seek.tags=Array.from(modal.querySelectorAll('.sx-tag-editor input:checked'),v=>v.value)
   if(seek.tab==='pending')seek.tab='rank'
   modal.close();break
  case 'Jump':slicePage=Number(k)||0;inlinePanel=null;render();$('view').scrollTop=0;return
  case 'Sample':{
   const [id,t]=JSON.parse(k)
   if(!byId(id)?.lead)return
   local.samples||={}
   if(t==='历史未知')delete local.samples[id];else local.samples[id]=t
   persist();render();detail(id);return
  }
  case 'Tab':inlinePanel=null;seek.tab=k;break
  case 'ReviewDoc':reviewDoc=k;reviewFilter='';reviewMode='quotes';return showEvidence()
  case 'Rules':return rulesPanel()
  case 'RulesBack':return modal.close()
  case 'Proof':return showProof(k)
  case 'Photo':return showPhoto(...JSON.parse(k))
  case 'SeasonTab':inlinePanel=null;seek.seasonTab=k;break
  case 'SetMonth':inlinePanel=null;seek.month=+k;break
  case 'Schedule':
   kind='';offset=0;seek.timeline=false;seek.schedule=k==='plan';inlinePanel=null
   if(view!=='season')return switchTo('season')
   break
  case 'Calendar':seek.schedule=false;seek.seasonTab='all';return switchTo('season')
  case 'CalendarFor':{
   const p=byId(k)
   seek.path=p.sel.cv?[...p.sel.path,p.sel.cv]:p.sel.path.slice()
   seek.query='';seek.searchBase=null;seek.collapsed=false;seek.schedule=false;seek.seasonTab='all'
   if(!matchAttributes(p,filter))filter=zero()
   return switchTo('season')
  }
  case 'ForMonth':seek.tab='rank';return switchTo('pick')
  case 'HideInline':return closeInline()
  case 'SwapMarket':return showInline('market',k,true)
  case 'SwapAtlas':return showInline('atlas',k,true)
  case 'Atlas':return showInline('atlas',k)
  case 'AreaClear':seek.areaPath=[];seek.areaId='';resetZoom();break
  case 'Zoom':{
   if(+k===0)resetZoom()
   else seek.scale=Math.min(12,Math.max(.15,seek.scale*(+k>0?1.5:1/1.5)))
   $('geoBox').innerHTML=drawAtlasMap(mapData());return
  }
  case 'Cluster':{
   const p=byId(k)
   if(p.layers)return handleSourcing('Spot',k)
   const [x,y]=mapProjection(p.sel.coord)
   const factor=Math.min(3,12/seek.scale)
   seek.scale*=factor
   seek.pan=[(seek.pan[0]+290-x)*factor,(seek.pan[1]+182.5-y)*factor]
   return handleSourcing('Spot',k)
  }
  case 'Spot':{
   const top=document.querySelector('.sx-places')?.scrollTop
   seek.areaId=k
   render()
   const list=document.querySelector('.sx-places'),active=list?.querySelector('.is-on')
   if(list)list.scrollTop=top||0
   if(active&&(active.offsetTop<list.scrollTop||active.offsetTop+active.offsetHeight>list.scrollTop+list.clientHeight))list.scrollTop=active.offsetTop-10
   return
  }
 }
 render()
}
function searchUpdate(input){
 if(input.id!=='sxQuery'||input.value===seek.query)return
 const start=input.selectionStart,end=input.selectionEnd
 searchScope(input.value);render()
 const box=$('sxQuery')
 box.focus({preventScroll:true})
 box.setSelectionRange(start,end)
 $('view').scrollTop=0
}
document.addEventListener('compositionend',ev=>{if(ev.target.id==='sxQuery')searchUpdate(ev.target)})
document.addEventListener('keydown',ev=>{
 if(ev.target.closest('.sx-pin')&&['Enter',' '].includes(ev.key)){ev.preventDefault();handleSourcing(ev.target.closest('.sx-pin').dataset.a.slice(2),ev.target.closest('.sx-pin').dataset.k)}
 if(ev.key==='Escape'&&!ev.defaultPrevented&&inlinePanel&&!modal.open&&!picker&&!ev.target.closest('input,textarea,select'))closeInline()
})
