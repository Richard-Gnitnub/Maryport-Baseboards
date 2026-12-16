const {chromium}=require('playwright-core'),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox','--disable-gpu']});
try{
const doc=path.resolve(process.argv[2]), page=await browser.newPage({viewport:{width:2000,height:1480}});
await page.goto(pathToFileURL(doc).href);
await page.evaluate(()=>document.fonts.ready);
const result=await page.evaluate(()=>{
 const labels=Array.from(document.querySelectorAll('text'),e=>({text:e.textContent,b:e.getBBox()})),issues=[];
 labels.forEach(({text,b},i)=>{
  if(b.x<0||b.y<0||b.x+b.width>2000||b.y+b.height>1480)issues.push([text,'off sheet']);
  for(const {text:t,b:d} of labels.slice(i+1))
    if(Math.min(b.x+b.width,d.x+d.width)-Math.max(b.x,d.x)>1&&Math.min(b.y+b.height,d.y+d.height)-Math.max(b.y,d.y)>1)issues.push([text,t]);
 });
 return {text:labels.length,issues}
});
await page.screenshot({path:doc.replace('.svg','.png')});console.log(JSON.stringify({...result,chromium:browser.version()}));if(result.issues.length)process.exitCode=1;
}finally{await browser.close()}
})();
