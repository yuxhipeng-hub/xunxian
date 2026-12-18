const sharp=require(process.argv[2]||'sharp'),fs=require('fs')
const svg=Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
<defs><linearGradient id="bg" x2="0.4" y2="1"><stop stop-color="#4384ff"/><stop offset="1" stop-color="#194bc4"/></linearGradient></defs>
<rect x="6" y="6" width="244" height="244" rx="58" fill="url(#bg)"/>
<path fill="#fff" d="M128 91C72 58 19 123 81 182l37 36a14 14 0 0 0 20 0l37-36c62-59 9-124-47-91z"/>
<circle cx="128" cy="138" r="29" fill="#2c63df"/>
<path d="M127 72c0-31 22-42 56-39-2 28-20 43-56 39Z" fill="#b3f681"/>
<path d="M112 72c-20-2-32-12-35-30 21-1 34 8 35 30z" fill="#e4ffb3"/>
</svg>`)
async function main(){
 const sizes=[16,24,32,40,48,64,128,256]
 const header=Buffer.alloc(6+16*sizes.length);header.writeUInt16LE(1,2);header.writeUInt16LE(sizes.length,4)
 let offset=header.length;const parts=[header]
 for(const [index,s] of sizes.entries()){
  const buf=await sharp(svg,{density:288}).resize(s,s).png().toBuffer()
  const j=6+index*16;header[j]=header[j+1]=s%256;header.writeUInt16LE(1,j+4);header.writeUInt16LE(32,j+6)
  header.writeUInt32LE(buf.length,j+8);header.writeUInt32LE(offset,j+12);offset+=buf.length;parts.push(buf)
 }
 fs.writeFileSync('xunxian.ico',Buffer.concat(parts))
}
main().catch(err=>{console.error(err);process.exitCode=1})
