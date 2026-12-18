// 离线果品图标。只用已知品类选择图形，具体品种以数据为准。
let fruitCount=0
function fruit(p){
 if(p.layers&&p.category!=='水果')return '<span class="fruit layer-symbol" aria-hidden="true">'+esc(p.sub.slice(0,2))+'</span>'
 const k='f'+(++fruitCount), fruit=p.goods+(p.sub==='苹果梨'?'':p.sub)
 if(p.goods==='梨')return '<svg class="fruit" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#f6f5dd"/><path d="M20 11Q17 7 22 4" fill="none" stroke="#70532c" stroke-width="2"/><path d="M20 9Q24 2 31 6Q27 12 20 9" fill="#699741"/><path d="M20 9C13 9 16 15 10 21C3 30 12 36 20 36C30 36 36 29 30 21C24 15 27 9 20 9" fill="#d2b342"/><path d="M17 15Q16 20 12 24" fill="none" stroke="#ffea85" stroke-width="3" stroke-linecap="round"/></svg>'
 const kind=/草莓/.test(fruit)?'berry':/蓝莓/.test(fruit)?'blue':/葡萄/.test(fruit)?'grape':/苹果/.test(fruit)?'apple':/金桔|金柑/.test(fruit)?'small':/柠檬|柚/.test(fruit)?'lemon':/脐橙/.test(fruit)?'navel':/柑橘/.test(fruit)?'citrus':'other'
 if(p.lead&&kind==='other'&&!/西瓜/.test(fruit))return '<span class="fruit layer-symbol" aria-hidden="true">'+esc(p.goods.slice(0,2))+'</span>'
 const palette={berry:['#fff0ee','#ff9682','#eb433a','#b42231'],citrus:['#fff2dd','#ffd172','#ff952e','#ed5713'],navel:['#fff0db','#ffc04c','#ff8113','#ea5714'],lemon:['#fbf5d9','#fff486','#edc83c','#d3930e'],blue:['#ecf2fb','#8aa9df','#4f73b3','#2a4073'],apple:['#ffede9','#ffb772','#eb5743','#b62331'],grape:['#f4eefb','#bc9fef','#8257aa','#533682'],small:['#fff4d8','#ffdc63','#ffa521','#ee6f14'],other:['#eaf4e9','#a8d470','#66ad48','#468337']}[kind]
 const ball=(x,y,r)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="url(#'+k+')" stroke="#000" stroke-opacity=".05"/>'
 const leaf='<path d="M31 18Q32 12 28 8" fill="none" stroke="#715533" stroke-width="2.4" stroke-linecap="round"/><path d="M31 15Q35 3 49 8Q45 18 31 15" fill="#478143"/><path d="M31 15Q35 3 49 8Z" fill="#83b943"/>'
 let shape=ball(31,34,20)+leaf+'<path d="M17 30Q19 23 25 21" fill="none" stroke="#fff" opacity=".41" stroke-width="2.5" stroke-linecap="round"/>'
 if(/西瓜/.test(fruit)){
  shape=ball(27,30,20)+'<path d="M23 11C3 29 20 49 23 49Q10 30 23 11M29 10Q18 30 29 50Q25 30 29 10M34 12Q45 30 33 49Q52 30 34 12" fill="#216f45"/><path d="M19 39L57 24A21 21 0 0 1 19 39" fill="#107749"/><path d="M21 38L55 25A18.5 18.5 0 0 1 21 38" fill="#fcf5cf"/><path d="M24 37L52 26A15 15 0 0 1 24 37" fill="#fa5149"/><path d="M34 38l.8 1.5M46 34l1.5 1.2M41 39l.5 2" stroke="#502d36" stroke-linecap="round" stroke-width="2"/>'
 }else if(kind==='berry'){
  shape='<path fill="url(#'+k+')" d="M12 27C8 7 52 7 52 27Q50 42 35 55Q31 58 27 54Q14 41 12 27"/>'+Array.from({length:4},(_,j)=>Array.from({length:5-j},(_,i)=>'<ellipse rx="1.1" ry="1.8" fill="#ffe099" cx="'+(18+j*3.5+i*7)+'" cy="'+(25+j*7+i%2*2)+'"/>').join('')).join('')+'<path fill="#498945" d="M31 13Q28 8 20 8L24 14L12 16L26 19L23 24L33 19L43 23L40 17L52 15L39 13L44 7L34 12L31 5Z"/>'
 }else if(kind==='blue'||kind==='grape'){
  const dots=kind==='blue'?[[22,26,13],[41,28,13],[31,43,14]]:[[19,23,8],[31,20,8],[45,24,8],[22,35,8],[39,36,8],[30,46,8],[31,29,8]]
  shape=leaf+dots.map(([x,y,r])=>ball(x,y,r)+(kind==='blue'?'<path fill="#283e70" transform="translate('+x+' '+(y-4)+')" d="M-5 0L-2 -1L0 -5L2 -2L6 -1L3 1L2 4L-1 2L-4 4Z"/>':'')).join('')
 }else if(kind==='apple'){
  shape='<path fill="url(#'+k+')" d="M32 17C14 7 6 25 13 43Q20 59 31 52C45 59 55 40 52 26Q48 9 32 17"/>'+leaf+'<path fill="none" stroke="white" stroke-width="3" opacity=".55" stroke-linecap="round" d="M17 30Q17 25 21 22"/>'
 }else if(kind==='small')shape=leaf+ball(23,26,13)+ball(41,31,13)+ball(26,43,12)
 else if(kind==='navel')shape=ball(26,32,19)+leaf+'<circle cx="40" cy="39" r="16" fill="#ff9922"/><circle cx="40" cy="39" r="14" fill="#fff3be"/>'+Array.from({length:9},(_,i)=>'<path transform="rotate('+(40*i)+' 40 39)" d="M40 38L36 27Q40 25 44 27Z" fill="#ff9e1f"/>').join('')
 return '<svg aria-hidden="true" class="fruit" viewBox="0 0 64 64"><defs><radialGradient id="'+k+'" cx=".3" cy=".25" r=".77"><stop stop-color="'+palette[1]+'"/><stop offset=".56" stop-color="'+palette[2]+'"/><stop offset="1" stop-color="'+palette[3]+'"/></radialGradient></defs><rect width="64" height="64" rx="16" fill="'+palette[0]+'"/>'+shape+'</svg>'
}
