// 买手经营目录，允许无商品的分支。商品大类和品种候选不构成产地、产期或品种认定。
const departmentLines={
 水果:`柑橘 橘子 橙子 杂柑 柚子 金桔 柠檬 青柠 佛手
苹果梨 苹果 梨 海棠果
桃李杏 桃 油桃 蟠桃 李子 杏 青梅 西梅
浆果 草莓 蓝莓 树莓 桑葚 黑莓 蔓越莓
葡萄 葡萄 提子
瓜果 西瓜 甜瓜 哈密瓜
樱桃 樱桃 车厘子
热带水果 芒果 菠萝 香蕉 榴莲 菠萝蜜 火龙果 百香果 番石榴 释迦 木瓜 山竹 椰子 牛油果 莲雾
南方时果 荔枝 龙眼 杨梅 枇杷 黄皮 橄榄
特色鲜果 猕猴桃 软枣猕猴桃 无花果 石榴 柿子 鲜枣 山楂 人参果 刺梨 冬枣`,
 蔬菜:`叶菜 青菜 生菜 菜心 菠菜 油麦菜 芥菜 茼蒿 甜菜叶
白菜甘蓝 大白菜 娃娃菜 甘蓝 紫甘蓝 芥蓝
根茎 萝卜 胡萝卜 土豆 山药 芋头 红薯 莴笋 百合
茄果 番茄 茄子 甜椒 辣椒 秋葵
瓜菜 黄瓜 南瓜 冬瓜 丝瓜 苦瓜 西葫芦
花菜 西兰花 花椰菜 黄花菜 食用花
豆荚 毛豆 豌豆 豇豆 四季豆 蚕豆
水生菜 莲藕 茭白 荸荠 水芹 菱角 莼菜
笋芽 春笋 冬笋 芦笋 豆芽 香椿
辛香菜 葱 姜 蒜 韭菜 香菜 芹菜
时令野菜 荠菜 马兰头 蕨菜 枸杞头`,
 食用菌:`鲜菇 香菇 平菇 杏鲍菇 金针菇 双孢菇 海鲜菇 口蘑
山珍 松茸 牛肝菌 羊肚菌 鸡枞菌 竹荪 松露
耳类 木耳 银耳
干制菌 干香菇 干羊肚菌 干牛肝菌`,
 水产海鲜:`淡水鱼 鲈鱼 鳜鱼 鲫鱼 青鱼 鲢鱼 鳙鱼 黑鱼 鮰鱼
海水鱼 大黄鱼 带鱼 鲳鱼 石斑鱼 鲅鱼 鳕鱼 三文鱼
虾类 河虾 对虾 甜虾 龙虾 小龙虾
蟹类 大闸蟹 梭子蟹 青蟹 帝王蟹
贝类 鲍鱼 生蚝 蛤蜊 扇贝 蛏子 贻贝
头足类 鱿鱼 章鱼 墨鱼
海珍海藻 海参 海胆 海带 紫菜 海葡萄
其他水产 甲鱼 黄鳝 泥鳅`,
 肉禽蛋:`猪肉 黑猪肉 白猪肉 土猪肉
牛肉 黄牛肉 牦牛肉 和牛肉
羊肉 绵羊肉 山羊肉
禽肉 鸡肉 鸭肉 鹅肉 乳鸽
鲜蛋 鸡蛋 鸭蛋 鹅蛋 鹌鹑蛋
肉蛋制品 火腿 腊肉 香肠 咸鸭蛋 松花蛋`,
 粮油杂豆:`大米 粳米 籼米 糯米 黑米 香米
面粉 小麦粉 荞麦粉 全麦粉
杂粮 小米 玉米 燕麦 藜麦 高粱 荞麦
干豆 黄豆 黑豆 红豆 绿豆 鹰嘴豆
食用油 花生油 菜籽油 山茶油 橄榄油 亚麻籽油 芝麻油`,
 乳品豆品:`鲜奶 牛奶 羊奶 水牛奶
发酵乳 酸奶 奶酪
乳制品 奶油 黄油 奶粉
豆制品 豆腐 豆干 豆皮 腐竹 豆浆`,
 坚果干果:`坚果 核桃 山核桃 榛子 巴旦木 松子 腰果 板栗 开心果
籽仁 瓜子 花生 芝麻 南瓜籽
果干 葡萄干 枣干 桂圆干 柿饼 杏干 芒果干`,
 茶饮:`绿茶 龙井 碧螺春 毛峰
红茶 工夫红茶 小种红茶
乌龙茶 岩茶 铁观音 单丛
白茶 白毫银针 白牡丹 寿眉
黑茶 普洱熟茶 茯砖茶
黄茶 黄芽茶 黄小茶
花草茶 茉莉花茶 菊花茶 桂花茶
果蔬饮 果汁 蔬菜汁 椰子水`,
 滋补食材:`草本 枸杞 黄精 人参 陈皮 茯苓
干货 莲子 芡实 淮山干 桂圆肉
蜂产品 蜂蜜 蜂巢蜜
特色食材 燕窝 花胶`,
 调味品:`基础调味 盐 糖 酱油 醋 料酒
香辛料 花椒 胡椒 八角 桂皮 香叶
酱料 豆瓣酱 芝麻酱 辣椒酱 菌菇酱
特色调味 蚝油 鱼露 虾酱`,
 地方风物:`米面点心 年糕 米糕 粽子 馄饨 汤圆 面条
传统糕点 酥饼 绿豆糕 鲜花饼 桂花糕
地方小食 果脯 蜜饯 炒货
发酵腌制 泡菜 榨菜 腐乳 酒酿`
}
const varietySeeds={
 橘子:'宫川早生 兴津早生 日南一号 砂糖橘 南丰蜜橘 朱橘',橙子:'纽荷尔 卡拉红肉脐橙 伦晚 血橙 夏橙',
 杂柑:'爱媛28号 春见 不知火 沃柑 明日见 甘平',柚子:'琯溪蜜柚 沙田柚 文旦柚',金桔:'脆蜜 滑皮金桔',柠檬:'尤力克 香水柠檬',
 苹果:'红富士 嘎啦 金冠 秦脆',梨:'翠冠 丰水 秋月 黄冠',桃:'湖景蜜露 白凤',西瓜:'8424 美都 小兰 早春红玉',甜瓜:'羊角蜜 东方蜜',草莓:'红颜 章姬 建德粉霞 甜查理',
 蓝莓:'奥尼尔 莱克西 蓝丰',葡萄:'巨峰 阳光玫瑰 夏黑 玫瑰香',猕猴桃:'徐香 红阳 翠香',荔枝:'妃子笑 桂味 糯米糍',杨梅:'荸荠种 东魁',枇杷:'白沙 大五星',
 番茄:'粉贝贝 釜山88',番石榴:'珍珠芭乐',芒果:'台农1号 金煌 贵妃',榴莲:'金枕 猫山王',菠萝:'金钻',樱桃:'美早 红灯',粳米:'南粳46 稻花香2号',鸡蛋:''
}
const alternateGoods={
 橘子:['橘','桔子','桔','蜜桔','蜜橘','温州蜜柑'],
 橙子:['橙','脐橙','甜橙'],杂柑:['红美人','耙耙柑','丑橘'],金桔:['金柑','金橘'],柚子:['柚','蜜柚'],猕猴桃:['奇异果'],菠萝:['凤梨'],番茄:['西红柿'],土豆:['马铃薯'],桂圆干:['龙眼干'],释迦:['番荔枝']
}
const catalogueKey=path=>JSON.stringify(path)
function cultivarNumber(s){
 const numbers='零一二三四五六七八九'
 if(!s.includes('十'))return String(numbers.indexOf(s))
 const [a,b]=s.split('十')
 return String((a?numbers.indexOf(a):1)*10+(b?numbers.indexOf(b):0))
}
const normTerm=s=>asText(s).normalize('NFKC').toLowerCase().replace(/(?<![一二三四五六七八九十])(?:[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九])(?=号)/g,cultivarNumber).replaceAll('桔','橘').replaceAll('沙糖','砂糖').replace(/\s+/g,'')
const samePath=(path,prefix)=>prefix.every((v,i)=>v===path[i])
function baseDirectory(extra){
 const map=new Map()
 const add=(path,cultivars=[],aliases=[])=>{
  if(path.length!==3)return
  const k=catalogueKey(path)
  const row=map.get(k)||{path,cultivars:[],aliases:[]}
  row.cultivars=uniq([...row.cultivars,...cultivars])
  row.aliases=uniq([...row.aliases,...aliases])
  map.set(k,row)
 }
 for(const [dept,lines] of Object.entries(departmentLines))for(const line of lines.split('\n')){
  const [sub,...goods]=line.split(' ')
  for(const g of goods)add([dept,sub,g],strings((varietySeeds[g]||'').split(' ')),alternateGoods[g]||[])
 }
 for(const item of objects(extra))add(strings(item.path),strings(item.cultivars),strings(item.aliases))
 return {map,add}
}
function pathFor(p,rows){
 if(p.sel.path.length===3)return p.sel.path
 const group=rows.filter(r=>r.path[0]===p.category)
 const exact=group.find(r=>[r.path[2],...r.aliases].includes(p.goods))
 if(exact)return exact.path
 const named=group.find(r=>r.cultivars.some(v=>p.varieties.includes(v)))
 if(named)return named.path
 return [p.category,p.sub,p.goods===p.sub?p.goods+'（商品待核）':p.goods]
}
function buildDirectory(products,extra){
 const dir=baseDirectory(extra),rows=[...dir.map.values()]
 for(const p of products){
  const a=p.sel
  a.path=pathFor(p,rows)
  // Keep all series members. For a proven synonym already in the tree use the existing leaf.
  const label=objects(p.lead?.nameSources).find(r=>r.relation!=='系列'&&strings((varietySeeds[a.path[2]]||'').split(' ')).includes(r.alias))
  dir.add(a.path,a.cv?[label?.alias||a.cv]:p.varieties)
 }
 for(const p of products){
  const a=p.sel
  const info=dir.map.get(catalogueKey(a.path))
  a.search=[...objects(p.featured?.rows).flatMap(r=>[r.text,r.scope,r.title,({award:'获奖 评比',heritage:'非遗 制作技艺',comparison:'同项对照',craft:'特色工艺'})[r.kind]]),...(a.nutrientTerms||[]),...a.path,...a.aliases,...a.cultivarAliases,...info.aliases.filter(v=>!['红美人','耙耙柑','丑橘'].includes(v)),...p.varieties,p.goods,p.alias,p.name,p.owner,p.origin,p.address,...areaParts(p),...(p.lead?['taste','appearance','shipping','season','maturity','spec','sugar','organisation'].map(k=>asText(p.layers?.[k]?.value)):[])].map(normTerm)
  if(a.institutions?.length)a.search.push(...a.institutions.map(normTerm))
 }
 return [...dir.map.values()]
}


function matchPath(query){
 const q=normTerm(query)
 if(!q)return []
 const hits=[]
 for(const {path,cultivars,aliases} of db.directory){
  const cv=cultivars.find(name=>normTerm(name)===q)
  if(cv)hits.push([...path,cv])
  else if([path[2],...aliases].some(name=>normTerm(name)===q))hits.push(path)
 }
 const named=db.products.filter(p=>p.sel.cultivarAliases.some(a=>normTerm(a)===q)||p.sel.cultivarAliases.length&&normTerm(p.sel.cv)===q)
 if(named.length){
  const paths=uniq([...named.map(p=>catalogueKey(p.sel.path)),...hits.map(h=>catalogueKey(h.slice(0,3)))])
  if(paths.length>1){
   const shared=JSON.parse(paths[0])
   while(shared.length&&!paths.every(k=>samePath(JSON.parse(k),shared)))shared.pop()
   return shared
  }
  if(hits.length!==1||!named.every(p=>inCategory(p,hits[0])))return named[0].sel.path.slice()
 }
 if(hits.length===1)return hits[0].slice()
 const sections=uniq(db.directory.flatMap(({path})=>[0,1].filter(i=>normTerm(path[i])===q).map(i=>JSON.stringify(path.slice(0,i+1)))))
 return sections.length===1?JSON.parse(sections[0]):[]
}

// 导航树、面包屑、日历和组合编辑器均从同一目录读取。统计单位是商品记录，未收录分支也能选。
function directoryBranches(path){
 const rows=db.directory.filter(row=>samePath(row.path,path.slice(0,3)))
 return path.length<3?uniq(rows.map(row=>row.path[path.length])):path.length===3?uniq(rows.flatMap(row=>row.cultivars)):[]
}
const branchCountCache=new WeakMap()
function directoryCounts(products){
 if(branchCountCache.has(products))return branchCountCache.get(products)
 const map=new Map()
 function add(path){const k=catalogueKey(path);map.set(k,(map.get(k)||0)+1)}
 for(const p of products){
  const a=p.sel
  for(let i=1;i<=3;i++)add(a.path.slice(0,i))
  for(const name of new Set([...(a.cv?[a.cv]:p.varieties),...a.cultivarAliases]))add([...a.path,name])
 }
 branchCountCache.set(products,map)
 return map
}
function directoryNav(){
 const counts=directoryCounts(db.products),threeLevels=!!currentRaw.nutrition?.featured
 function branch(path,title){
  const depth=path.length,active=samePath(seek.path,path)
  const selected=active&&(seek.path.length===depth||depth===3&&seek.path.length>3&&threeLevels)
  const count=depth?(counts.get(catalogueKey(path))||0):db.products.length
  const children=depth<(threeLevels?3:4)?directoryBranches(path):[]
  const expanded=active&&children.length>0&&depth>0&&!(selected&&seek.collapsed)
  const symbol=!depth?icon('LayoutGrid'):children.length?icon(expanded?'ChevronDown':'ChevronRight'):'<i></i>'
  const node=`<button type="button" class="tree-choice${active?' ancestor':''}${selected?' selected':''}" style="--tree-level:${Math.max(0,depth-1)}" data-a="sxFolder" data-k="${esc(JSON.stringify(path))}" title="${esc([...path].join(' / ')||title)}" aria-pressed="${selected}" ${depth&&children.length?`aria-expanded="${expanded}"`:''}>${symbol}<span>${esc(title)}</span><small>${count}</small></button>`
  const search=action('BranchSearch',catalogueKey(path),icon('Search'),'tree-lookup','检索'+(path.join(' / ')||title))
  const row='<div class="tree-row">'+node+search+'</div>'
  return row+(!depth||expanded?children.map(name=>branch([...path,name],name)).join(''):'')
 }
 return `<div class="nav-section catalog-tree"><p class="nav-label">品类目录</p><div id="treeScope" role="group" aria-label="按品类浏览">${branch([],'全部食材')}</div></div>`
}
function scopeCrumbs(){
 const nodes=['全部食材',...seek.path]
 return `<div class="scope-path" aria-label="当前分类">${nodes.map((title,i)=>i===nodes.length-1?`<strong title="${esc(title)}">${esc(title)}</strong>`:action('Folder',JSON.stringify(seek.path.slice(0,i)),esc(title),'text')).join(icon('ChevronRight'))}</div>`
}
function setCategory(path){
 if(['evidence','supplier','reference','quoted',...discoveryTabs].includes(seek.tab))seek.tab='list'
 seek.collapsed=path.length>0&&catalogueKey(path)===catalogueKey(seek.path)&&!seek.collapsed
 seek.path=path.slice()
 seek.query='';seek.searchBase=null;seek.basis='';seek.seasonTab='all'
 if(seek.tab==='pending')seek.tab='rank'
 kind='';offset=0;inlinePanel=null;resetPositions()
 render();$('view').scrollTop=0
}
function searchScope(text){
 if(seek.searchBase===null)seek.searchBase=seek.path.slice()
 seek.collapsed=false;seek.query=text
 let path=matchPath(text)
 if(path.length===4&&currentRaw.catalogue?.discovery){
  const key=normTerm(text)
  if(!db.products.some(p=>p.lead&&inCategory(p,path)&&p.sel.cultivarAliases.some(a=>normTerm(a)===key))&&
     db.products.some(p=>p.lead&&samePath(p.sel.path,path.slice(0,3))&&p.sel.cv!==path[3]&&(normTerm(p.name).includes(key)||p.sel.aliases.some(t=>normTerm(t)===key))))path=path.slice(0,3)
 }
 // 精确商品或品种名直接定位目录，产地、主体等关键字在原有分类内过滤。
 seek.path=path.length?path:seek.searchBase.slice()
 if(!text.trim())seek.searchBase=null
 seek.basis='';seek.seasonTab='all';kind='';inlinePanel=null;resetPositions()
 if(seek.tab==='pending')seek.tab='rank'
}
function pickerForBundle(){
 const result=[]
 for(let i=0;i<4;i++){
  const choices=directoryBranches(editPath.slice(0,i))
  if(i>editPath.length||!choices.length)break
  result.push(select('sxIngredient'+i,['全部食材','全部分类','全部商品','全部品种'][i],choices,editPath[i]||''))
 }
 return `<div class="sx-line wrap ingredient-path">${result.join(icon('ChevronRight'))}</div>`
}
