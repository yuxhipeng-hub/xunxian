// 每一项记录都是演示数据，数值、地理点位及种植情况均不能作为产地背书。
function orchardDemo(products,asOf){
 const coast=['浙江','台州市','临海市']
 const rows=[
  ['m1','宫川早生',[...coast,'涌泉镇'],121.33,28.79,[11,12],[10,11,12,1],96,98,95,94,'河谷土壤','模拟砂壤地排水记录，试吃批次清甜、化渣。'],
  ['m2','宫川早生',[...coast,'沿江镇'],121.23,28.73,[11,12],[10,11,12],89,96,86,88,'光照','模拟向阳坡样本，复核阴坡批次的甜酸差异。'],
  ['m3','宫川早生',[...coast,'小芝镇'],121.51,28.85,[12,1],[11,12,1],93,92,92,87,'地形','模拟缓坡果园，分选后核查外观和汁水。'],
  ['m4','兴津早生',['浙江','台州市','黄岩区','澄江街道'],121.21,28.63,[11,12],[10,11,12],94,92,90,89,'温差','模拟昼夜温差与酸甜平衡的同期品鉴。'],
  ['m5','南丰蜜橘',['江西','抚州市','南丰县','市山镇'],116.49,27.25,[11,12],[11,12,1],90,97,92,85,'地方种质','模拟本地留种样本，记录香气和果皮厚度。'],
  ['m6','朱橘',['浙江','宁波市','象山县','定塘镇'],121.81,29.23,[12,1],[11,12,1],86,93,85,83,'风土对照','模拟滨海果园留样，关注香气保留。'],
  ['m7','日南一号',[...coast,'桃渚镇'],121.54,28.77,[9,10],[9,10,11,12],91,92,85,90,'物候','模拟早熟样本，延后供应未带来更好的风味。'],
  ['w1','8424',['浙江','台州市','温岭市','箬横镇'],121.53,28.39,[6,7],months,94,93,90,92,'光热','模拟夏季采样，比较中心及边部口感。'],
  ['w2','美都',['上海','上海市','浦东新区','书院镇'],121.86,30.97,[5,6],[5,6,7,8,9],91,91,94,85,'土壤','模拟沙质土壤样本，记录果肉脆度和运输损耗。'],
  ['mandarin','砂糖橘',['广西','百色市','西林县','古障镇'],105.18,24.55,[12,1],[12,1,2],92,91,88,87],
  ['orange','爱媛28号',['浙江','宁波市','象山县','定塘镇'],121.81,29.23,[12,1],[11,12,1],96,93,95,95],
  ['berry','红颜',['浙江','杭州市','建德市'],119.28,29.48,[2,3],[12,1,2,3,4],89,92,87,89],
  ['blue','花香蓝莓',['云南','德宏州','芒市','遮放镇'],98.28,24.26,[1,2],[12,1,2,3],90,94,88,82],
  ['navel','纽荷尔',['江西','赣州市','信丰县'],114.92,25.39,[12,1],[11,12,1,2],89,93,92,88],
  ['apple','红富士',['陕西','延安市','洛川县'],109.43,35.76,[10,11],months,90,97,93,88],
  ['kumquat','脆蜜',['广西','柳州市','融安县'],109.39,25.23,[12,1],[11,12,1,2],93,94,90,87],
  ['grape','巨峰',['广西','柳州市','柳江区'],109.32,24.26,[8,9],[8,9,10,11,12],87,90,86,80]
 ]
 rows.forEach(([id,cv,loc,x,y,peak,supply,taste,arrival,fit,pref,factor='当地物候',detail='模拟当地季节与试吃对照，复核普通批次的风味稳定性。'],i)=>{
  let p=products.find(v=>v.id===id)
  const [province,city,county,town]=loc
  const melon=id[0]==='w'
  if(!p){
   p={id,name:cv+(melon?'西瓜':/橘$/.test(cv)?'':'蜜橘'),category:'水果',sub:melon?'瓜果':'柑橘',goods:melon?'西瓜':'橘子',varieties:[cv],province,origin:province+' · '+town,owner:'示例合作社 '+String(i+1).padStart(2,'0'),stage:'待品鉴',advice:'核对寄样批次与交付日期',cost:12.8+i*.5,temp:'冷藏',city:'张家港',
    quality:{sweet:[4.7,4.4,4.6,4.5,4.3,4.1,4.6,4.5,4.2][i],acid:melon?0.6:1.4+(i%4)*0.4,aroma:4.6-i%3*.2,juice:4.8-i%4*.2,brix:13.8-i%3*.5,textures:melon?['脆爽','多汁']:i%2?['浓香','酸甜平衡']:['细腻化渣','清甜'],basis:'模拟到货盲评',batch:'演示 R'+(i+1)}}

   // 与原有演示商品使用同一时间基准，供行内行情和排期评审。
   const quote=k=>+(p.cost*(.82+.026*Math.sin((k+i)*.62)+(.0025-i%3*.002)*k)).toFixed(2)
   const topic=melon?'运输磕碰':['个别软果','甜酸波动','大小不一'][i%3]
   p.market={
    source:'模拟区域批发市场',spec:'一级果 · 散装 · 同规格批发价 · 不含运费',
    series:Array.from({length:30},(_,k)=>({date:day(asOf,k-29),price:quote(k)})),
    sentiment:{source:'模拟到货评价与回访问卷',from:day(asOf,-13),to:asOf,positive:114+i*3,neutral:18+i,negative:12+i,
     topics:[{name:melon?'脆爽多汁':'好剥多汁',count:56+i,tone:'正向',review:melon?'口感脆，水分足。':'剥起来方便，汁水充足。'},
      {name:topic,count:7+i,tone:'负向',review:'收货时发现'+topic+'，希望下一批更稳定。',action:'寄样时抽检整箱，记录'+topic+'的比例'},
      {name:'礼盒规格',count:11+i,tone:'中性',review:'希望增加小份礼盒。'}]}
   }
   const plan=[[ -7,5],[-3,11],[4,19],[-8,10],[-11,6],[-3,16],[-68,-53],[-174,-152],[-192,-171]][i]
   p.window={start:day(asOf,plan[0]),end:day(asOf,plan[1]),review:id==='m7'?day(asOf,2):'',source:'模拟排期',
    reason:id==='m7'?'尾批风味下降':'',check:id==='m7'?'复查产地留样，暂缓非赏味期返场':i===2?'核实开采进度、首批品质与发货量':'核对余量和尾批口感，安排替换批次',confirmed:false}
   products.push(p)

  }
  const preferences=markets.flatMap((market,m)=>Object.values(tagGroups).flat().map((tag,t)=>{
   const base=(i*7+t*3+m*11+i*m*13+t*i*5)%16
   const value=[0,7,12].includes(t)&&!m?Math.min(99,pref+base%5):68+((base*7+t*3+i*9+m*i*5+t*m)%32)
   return {market,tag,value,n:48+i,sourceId:'survey'}
  }))
  const sources=[['survey','目标客群盲测问卷','同一套题目分市场统计认可度。养生仅代表购买偏好。'],['batch','品鉴与到货抽检表','同批次样品按百分制评估风味、运输完好情况与产地适配性。'],['region','产区踏查与留样','对照同品种的产区记录及样果表现。'],['peak','逐月试吃对照','供货与口感分开记录。建议赏味期为 '+monthText(peak)+'。']].map(([id,title,excerpt])=>({id,title:'演示 · '+title,excerpt,date:'2026-12-17'}))
  p.selection={path:['水果',...({orange:['柑橘','杂柑'],berry:['浆果','草莓'],blue:['浆果','蓝莓'],navel:['柑橘','橙子'],apple:['苹果梨','苹果'],grape:['葡萄','葡萄'],kumquat:['柑橘','金桔']}[id]||(melon?['瓜果','西瓜']:['柑橘','橘子']))],
   cultivar:cv,area:{province,city,county,town,lng:x,lat:y,precision:town?'乡镇':'县'},peak,harvest:id==='w1'?[5,6,7,8]:peak,supply,year:2026,
   method:['berry','grape'].includes(id)?'设施（示例）':'露地（示例）',peakNote:id==='w1'?'模拟全年可供应，仅 6–7 月的试吃批次进入赏味推荐。':'模拟逐月品鉴，按风味与批次稳定度划定。',peakSourceId:'peak',
   terroir:[{factor,detail,sourceId:'region'}],preferences,metrics:{taste,arrival,fit,n:8+i,basis:'模拟盲评 A',sourceId:'batch'},sources}

  if(id==='m4'){
   sources.push({id:'mockup',title:'演示 · 包装结构示意',date:'2026-12-17',excerpt:'前端绘制的提手礼盒示意图，仅用于检查图片和来源展示。'})
   p.selection.images=[{kind:'包装示意',caption:'蜜橘礼盒 · 提手与侧面示意，非实际商品包装。',rights:'本项目绘制',sourceId:'mockup',data:boxSample()}]
  }
 })
 return products
}


// 在示例集绘制包装示意图，正式数据只读取有授权标注的小图。
function boxSample(){
 const paper=document.createElement('canvas')
 paper.width=560;paper.height=440
 const ctx=paper.getContext('2d')
 const draw=(path,color)=>{ctx.fillStyle=color;ctx.fill(new Path2D(path))}
 const dot=(x,y,r,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()}
 ctx.fillStyle='#f9f2e6';ctx.fillRect(0,0,560,440)
 draw('M72 332L225 295L511 344L368 394Z','#e1d5c3')
 ctx.strokeStyle='#244936';ctx.lineWidth=13
 ctx.stroke(new Path2D('M210 124Q264 -17 313 127'))
 draw('M76 128L186 89L477 118L367 164Z','#ffe6a9')
 draw('M367 164L477 118L477 325L367 375Z','#bf521a')
 ctx.transform(1,.12,0,1,76,119)
 ctx.fillStyle='#ff9b32';ctx.fillRect(0,0,292,216)
 draw('M0 26H292V31H0Z','#ee7e27')
 draw('M0 175Q45 147 112 171T292 158V216H0Z','#25503e')
 ctx.fillStyle='#223c2b';ctx.font='bold 32px "Microsoft YaHei", sans-serif'
 ctx.fillText('蜜橘',25,89)
 ctx.font='15px "Microsoft YaHei", sans-serif';ctx.fillText('鲜果礼盒',27,119)
 dot(207,114,61,'#ffefd1');dot(207,114,51,'#ec6625')
 ctx.strokeStyle='#ffefd1';ctx.lineWidth=4
 for(let i=0;i<8;i++){
  const a=i*Math.PI/4
  ctx.beginPath();ctx.moveTo(207,114);ctx.lineTo(207+53*Math.cos(a),114+53*Math.sin(a));ctx.stroke()
 }
 draw('M195 68Q201 21 258 26Q246 65 195 68','#2c623e')
 dot(207,114,6,'#ffefd1')
 ctx.fillStyle='#ffefd1';ctx.font='13px "Microsoft YaHei", sans-serif';ctx.fillText('包装示意',22,199)
 return paper.toDataURL('image/webp',.88)
}
