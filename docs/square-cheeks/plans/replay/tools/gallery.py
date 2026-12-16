"""Build a standalone local review with a view switcher and links to separate CAD files."""

import sys
from pathlib import Path

root = Path(sys.argv[1]) / "ready"
files = {p.stem: p.read_text() for p in sorted((root / "Drawings").glob("*.svg"))}
assert len(files) == 8
page = """<!doctype html>
<html lang="en-GB"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Maryport · Square cheek ends</title>
<style>
*{box-sizing:border-box}
body{background:#edf2f1;color:#173c48;font:16px system-ui,sans-serif;margin:0}
header{display:flex;gap:18px;align-items:center;flex-wrap:wrap;justify-content:center;background:#fffefa;padding:11px 18px;border-bottom:1px solid #c6d7d4}
nav{display:flex;align-items:center;gap:3px}
a,button{font:inherit;display:inline-block;font-size:15px;line-height:1.25;font-weight:600;border-radius:6px;color:#214e59;cursor:pointer;padding:10px 14px}
button{border:1px solid transparent;background:transparent}
a{border:1px solid #a4bfb9;text-decoration:none}
a:hover,button:hover{background:#e2efea}
button[aria-pressed=true]{background:#007461;color:white}
button:focus-visible,a:focus-visible,main:focus-visible{outline:3px solid #c45020;outline-offset:1px}
#size{border:1px solid #a4bfb9}
main{margin:14px auto 0;width:calc(100% - 32px);height:calc(100dvh - 142px);min-height:335px;overflow:auto;overscroll-behavior:contain}
#sheet{margin:auto;width:100%;height:100%;display:flex;align-items:center;justify-content:center;cursor:zoom-in}
svg{display:block;max-height:100%;max-width:100%;width:auto;height:auto;box-shadow:0 2px 9px #28414316}
#sheet.large{display:block;height:auto;width:max-content;cursor:zoom-out}
#sheet.large svg{max-width:none;max-height:none;width:var(--zoom);height:auto}
footer{display:flex;justify-content:center;gap:18px;align-items:center;margin:9px 12px 12px;text-align:center;flex-wrap:wrap}
footer a{color:#075e58;border:0;text-decoration:underline;text-underline-offset:3px;padding:4px}
#hint{font-size:14px;color:#415e6b}
@media(max-width:1100px){header{gap:6px 14px;padding:8px}main{height:calc(100dvh - 192px)}a,button{font-size:14px;padding:9px}}
@media(max-width:700px){header{gap:8px}main{min-height:0;width:100%;height:auto;max-height:67dvh}#sheet.large svg{width:1060px}footer{gap:9px}#hint{flex:0 0 100%}#full{width:auto}}
@media print{header,footer{display:none}body{background:white}main,#sheet,#sheet.large{width:100%;height:auto;display:block;overflow:visible;margin:0}#sheet.large svg,svg{box-shadow:none;width:100%;height:auto}@page{size:A3 landscape;margin:8mm}}
</style></head>
<body>
<header>
<nav aria-label="Module pair"><button data-pair="All">All pairs</button><button data-pair="C1">C1</button><button data-pair="C2">C2</button><button data-pair="C3">C3</button></nav>
<nav aria-label="Layer"><button data-layer="Upper">Upper</button><button data-layer="Lower">Lower</button></nav>
<button id="size">Enlarge</button>
<a id="full" href="FreeCAD/Maryport-All-visible.FCStd" download>Full assembly ↗</a>
</header>
<main tabindex="0" aria-label="Plan drawing. Select Enlarge to inspect the joint."><div id="sheet"></div></main>
<footer><span id="hint" aria-live="polite"></span><a id="vector">Open SVG</a><nav id="cad" aria-label="Proposed FreeCAD sections"></nav></footer>
<noscript>Open the SVGs in Drawings or the FCStd files in FreeCAD.</noscript>
"""
for key, s in files.items():
    page += '<template id="sheet-' + key + '">' + s + "</template>\n"
page += """
<script>
const $=s=>document.querySelector(s);
let pair='All',layer='Upper',large=false;
const paper=$('#sheet'),panel=$('main');
function show(){
  const key=pair+'-'+layer;
  paper.replaceChildren($('#sheet-'+key).content.cloneNode(true));
  for(const el of document.querySelectorAll('[data-pair]'))el.setAttribute('aria-pressed',el.dataset.pair===pair);
  for(const el of document.querySelectorAll('[data-layer]'))el.setAttribute('aria-pressed',el.dataset.layer===layer);
  $('#hint').textContent='Proposed '+layer.toLowerCase()+' sections only. The full assembly shows item 4.';
  $('#vector').href='Drawings/'+key+'.svg';
  const pairs=pair==='All'?['C1','C2','C3']:[pair];
  $('#cad').replaceChildren(...pairs.map(p=>{
    const a=document.createElement('a');
    a.textContent=p+' '+layer.toLowerCase()+' · FCStd';
    a.href='FreeCAD/'+p+'-'+layer+'.FCStd';
    a.download='';
    return a;
  }));
  document.title='Maryport · '+key+' · Square cheek ends';
  if(large)toggle();
}
function toggle(point){
  const r=paper.querySelector('svg').getBoundingClientRect();
  const u=point?(point.clientX-r.left)/r.width:.5, v=point?(point.clientY-r.top)/r.height:.5;
  large=!large;
  paper.style.setProperty('--zoom',Math.max(1450,Math.round(r.width*1.85))+'px');
  paper.classList.toggle('large',large);
  $('#size').textContent=large?'Fit sheet':'Enlarge';
  $('#size').setAttribute('aria-pressed',large);
  if(large) panel.scrollTo(u*panel.scrollWidth-panel.clientWidth/2,v*panel.scrollHeight-panel.clientHeight/2);
  else panel.scrollTo(0,0);
}
for(const el of document.querySelectorAll('[data-pair]'))el.onclick=()=>{pair=el.dataset.pair;show()};
for(const el of document.querySelectorAll('[data-layer]'))el.onclick=()=>{layer=el.dataset.layer;show()};
$('#size').onclick=()=>toggle();
paper.onclick=e=>{if(e.target!==paper)toggle(e)};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&large)toggle()});
show();
</script>
</body></html>
"""
(root / "Plans.html").write_text(page)
