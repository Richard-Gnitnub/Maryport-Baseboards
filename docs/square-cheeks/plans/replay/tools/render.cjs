const {chromium}=require('playwright-core');
const fs=require('node:fs'), path=require('node:path'),{pathToFileURL}=require('node:url'),crypto=require('node:crypto');
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const work=path.resolve(process.argv[2]), root=path.join(work,'ready/Drawings');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox','--disable-gpu']});
try {
 const p=await browser.newPage({viewport:{width:1920,height:1220}});
 const proof={chromium:browser.version(),playwright:require('playwright-core/package.json').version,drawings:{}};
 for(const file of fs.readdirSync(root).filter(f=>f.endsWith('.svg')).sort()){
    const src=path.join(root,file),dst=src.replace('.svg','.png');
    await p.goto(pathToFileURL(src).href);
    await p.evaluate(()=>document.fonts.ready);
    const analysis=await p.evaluate(()=>{
      const [w,h]=['width','height'].map(k=>+document.documentElement.getAttribute(k));
      const labels=Array.from(document.querySelectorAll("text"),e=>({label:e.textContent,b:e.getBBox()}));
      let collisions=[];
      labels.forEach(({label,b},i)=>{
        if(b.x<0 || b.y<0 || b.x+b.width>w || b.y+b.height>h)collisions.push([label,'edge']);
        for(const {label:l,b:d} of labels.slice(i+1)){
          if(Math.min(b.x+b.width,d.x+d.width)-Math.max(b.x,d.x)>1 && Math.min(b.y+b.height,d.y+d.height)-Math.max(b.y,d.y)>1)collisions.push([label,l]);
        }
      });
      return {w,h,labels:labels.length,collisions,square:document.querySelectorAll('[data-edge="square"]').length,extensions:document.querySelectorAll('[data-change="extension"]').length,ids:Array.from(document.querySelectorAll('[id]'),e=>e.id)};
    });
    if(analysis.collisions.length) console.log(file,analysis.collisions);
    if(new Set(analysis.ids).size!==analysis.ids.length)throw Error('Duplicate ID');
    await p.setViewportSize({width:analysis.w,height:analysis.h});
    await p.screenshot({path:dst});
    proof.drawings[file]={...analysis,svg:hash(src),png:hash(dst)};
 }
 fs.writeFileSync(path.join(work,'proof/drawings.json'),JSON.stringify(proof,null,2));
 if(Object.values(proof.drawings).some(v=>v.collisions.length))throw Error('Text overlap');
} finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
