// 纯演示。所有数值、批次、窗口和反馈由前端合成，未关联真实供应商。
function makeDemo(){
 const asOf='2026-12-17'
 const list=[
  ['orange','象山红美人','柑橘','红美人','爱媛28号','浙江','象山',4.7,1.8,4.6,4.9,14.2,'细嫩、多汁',-18,5,23.6,19.8,'冷藏','复测尾批果皮压伤，确认可发量'],
  ['berry','建德红颜草莓','草莓','草莓','红颜','浙江','建德',4.5,2.4,4.9,4.3,12.8,'软糯、浓香',3,32,46.8,36.5,'冷藏','确认首批寄样与到货硬度'],
  ['navel','赣南脐橙','柑橘','脐橙','纽荷尔','江西','信丰',4.1,2.7,4.4,4.5,13.6,'脆嫩、多汁',-26,25,11.2,8.5,'冷藏','抽测大小果的甜酸差异'],
  ['blue','云南蓝莓','浆果','蓝莓','花香蓝莓','云南','芒市',4.3,2.1,4.1,3.6,13.1,'脆爽、清香',-55,-14,67.2,52,'冷藏','复查预冷记录，另取普通发货箱',2,'上次到货软果较多'],
  ['apple','洛川苹果','苹果','苹果','红富士','陕西','洛川',4.4,1.9,3.8,4.1,15.8,'脆爽、清香',-9,38,12.6,9.4,'冷藏','核对储藏批次与失水情况'],
  ['kumquat','融安金桔','柑橘','金桔','脆蜜','广西','融安',4.8,1.6,4.2,3.7,17.2,'脆爽、皮薄',6,26,21.8,16.8,'常温','确认分选规格，复测果皮口感'],
  ['grape','柳江巨峰葡萄','葡萄','葡萄','巨峰','广西','柳江',4.2,2.5,4.6,4.5,16.9,'软糯、多汁',-21,2,20.2,16.2,'冷藏','核对尾批脱粒与破损，准备收尾'],
  ['mandarin','西林沙糖桔','柑橘','沙糖桔','','广西','西林',4.6,1.4,4.3,4.6,14.9,'细嫩、皮薄',11,37,10.9,8.7,'常温','确认开采计划与上市规格'],
  ['white','粉霞草莓','草莓','草莓','建德粉霞','浙江','建德',3.9,2.2,4.6,4.1,null,'清香、多汁',-3,10,58,48,'冷藏','小批试种，先核稳定供量'],
  ['pomelo','平和蜜柚','柑橘','蜜柚','','福建','平和',null,null,null,null,null,'',null,null,null,null,'','补问品种、采期及首批样品']
 ]
 const products=list.map(([id,name,sub,goods,cv,province,area,sweet,acid,aroma,juice,brix,texture,start,end,price,cost,temp,check,review,reason],i)=>{
  const series=Array.from({length:30},(_,k)=>({date:day(asOf,k-29),price:+(price*(1+((k-29)*((i%3)-1)*0.004)+0.038*(Math.sin(k*.72+i)-Math.sin(29*.72+i))+.011*(Math.sin(2*k)-Math.sin(58)))).toFixed(2)}))
  const issue=['运输压伤','到手偏软','酸甜不均','软果较多','表皮失水','果径差异','掉粒破损','大小不一','包装挤压'][i]
  return {id,name,sub,category:'水果',goods,varieties:cv?[cv]:[],province,origin:province+' · '+area,owner:'样例果园 '+String.fromCharCode(65+i),
   stage:review?'待复测':'待核批次',advice:check,cost,temp,city:'张家港',
   quality:sweet==null?{}:{sweet,acid,aroma,juice,brix,textures:texture.split('、'),basis:'到货盲评与折光仪抽测（模拟）',date:day(asOf,-i-1),batch:'示例 '+(101+i)},
   window:{start:start==null?'':day(asOf,start),end:end==null?'':day(asOf,end),review:review?day(asOf,review):'',reason,check,source:'模拟商品计划',confirmed:false},
   market:price==null?{}:{spec:'一级果 · 统一散装 · 批发价 · 不含运费',source:'模拟区域批发市场',series,
    sentiment:{from:day(asOf,-6),to:asOf,source:'模拟电商评价与试吃反馈 · 已去重',positive:118+i*7,neutral:24+i,negative:17+i*2,
    topics:[{name:texture.split('、')[0]+'口感',count:65+i*2,tone:'正向',review:'最喜欢的就是口感'+texture.split('、')[0]+'，家里人都愿意吃。',action:'寄样时复测口感与箱内一致性'},{name:issue,count:13+i,tone:'负向',review:'这次到手有些果子出现'+issue+'的情况。',action:check},{name:'包装规格',count:21+i,tone:'中性',review:'希望多一种适合两个人的小包装。',action:'比较两种净重和单份成本'}]}}}
 })
 return {demo:true,version:'sample-v4',label:'演示数据',asOf,products:orchardDemo(products,asOf),bundles:[
  {id:'citrus',name:'临海蜜橘尝鲜装',target:day(asOf,2),budget:36,items:[{id:'m1',kg:1},{id:'m2',kg:1}]},
  {id:'winter',name:'冬日鲜果礼盒',target:day(asOf,4),budget:58,items:[{id:'orange',kg:1},{id:'berry',kg:.5},{id:'apple',kg:1}]},
  {id:'trial',name:'周末尝鲜装',target:day(asOf,5),budget:35,items:[{id:'grape',kg:.5},{id:'kumquat',kg:.5}]}
 ]}
}
