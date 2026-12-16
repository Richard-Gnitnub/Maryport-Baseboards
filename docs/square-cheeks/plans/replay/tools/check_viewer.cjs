const {chromium}=require('playwright-core');
const fs=require('node:fs'), path=require('node:path'),{pathToFileURL,fileURLToPath}=require('node:url'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const work=path.resolve(process.argv[2]),root=path.join(work,'ready'),log=path.join(work,'proof'),src=path.join(root,'Plans.html');
const drawings=JSON.parse(fs.readFileSync(path.join(log,'drawings.json')));
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox','--disable-gpu']});
try{
 const p=await browser.newPage();
 const errors=[],report={sha256:hash(src),chromium:browser.version(),screens:[],errors};
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
 for(const [width,height] of [[1440,1024],[390,844]]){
   await p.setViewportSize({width,height});
   await p.goto(pathToFileURL(src).href,{waitUntil:'load'});
   for(const pair of ['All','C1','C2','C3'])for(const layer of ['Upper','Lower']){
     const key=pair+'-'+layer;
     await p.locator('[data-pair="'+pair+'"]').click();
     await p.locator('[data-layer="'+layer+'"]').click();
     await p.evaluate(()=>document.fonts.ready);
     const res=await p.evaluate(()=>{
        const rect=document.querySelector('#sheet svg').getBoundingClientRect();
        return {selection:Array.from(document.querySelectorAll('nav button[aria-pressed="true"]'),b=>b.textContent),
         linked:Array.from(document.querySelectorAll('a'),a=>a.href),
         panels:document.querySelectorAll('#sheet [data-edge="square"]').length,
         tags:[...document.querySelectorAll('#sheet [data-source]')].map(e=>e.getAttribute('data-source')),
         text:document.querySelector('#sheet svg').textContent,fitWidth:rect.width,fitHeight:rect.height,
         overflow:document.documentElement.scrollWidth>window.innerWidth};
     });
     const pairs=pair==='All'?['C1','C2','C3']:[pair];
     assert(!res.overflow);
     assert.equal(res.panels,pairs.length*2);
     assert.deepEqual(res.selection,[pair==='All'?'All pairs':pair,layer]);
     assert(res.fitWidth>=width*.68 && res.fitHeight>=width*.41,'fit');
     assert(res.text.includes(layer==='Upper'?'1444':'1356'));
     for(const c of pairs)for(const s of ['A','B'])for(const suffix of ['MatingCheek',layer+'Former']){
       assert(res.tags.filter(t=>t==='Module_'+c+s+suffix).length===3);
     }
     const local=res.linked.map(a=>fileURLToPath(a));
     assert.deepEqual(local.map(f=>path.basename(f)),['Maryport-All-visible.FCStd',key+'.svg',...pairs.map(c=>c+'-'+layer+'.FCStd')]);
     assert.equal(hash(local[1]),drawings.drawings[key+'.svg'].svg);
     const svg=fs.readFileSync(local[1],'utf8');
     assert(fs.readFileSync(src,'utf8').includes('<template id="sheet-'+key+'">'+svg+'</template>'));
     if(key==='All-Upper'||key==='C2-Lower')await p.screenshot({path:path.join(log,key+'-'+width+'.png'),fullPage:true});
     await p.locator('#size').click();
     assert(await p.locator('main').evaluate(e=>e.scrollWidth>e.clientWidth));
     await p.keyboard.press('Escape');
     assert(!(await p.locator('#sheet').evaluate(e=>e.classList.contains('large'))));
     report.screens.push({width,height,key,targets:Object.fromEntries(local.map(f=>[path.basename(f),hash(f)])),fit:[res.fitWidth,res.fitHeight],enlarge:true});
   }
 }
 assert.deepEqual(errors,[]);
 assert.equal(report.screens.length,16);
 fs.writeFileSync(path.join(log,'gallery.json'),JSON.stringify(report,null,2));
 console.log('PASS 16 screens · embedded SVG, module labels, layer, selection, zoom, reset, local targets');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
