"""Tworzy samodzielny przewodnik po kodzie na podstawie pliku linie.txt."""

import json
from pathlib import Path

DOC = Path(__file__).resolve().parent


def files():
    data = []
    for group in (DOC / "linie.txt").read_text(encoding="utf-8").strip().split("@"):
        if not group:
            continue
        header, *notes = group.strip().splitlines()
        name, title = header.split(" ", 1)
        path = name if "/" in name else "src/samoloty_najw_zysk/" + name
        lines = (DOC.parent / path).read_text(encoding="utf-8-sig").splitlines()
        parts = []
        for note in notes:
            loc, text = note.split(" ", 1)
            lo, hi = map(int, loc.split("-"))
            if not 1 <= lo <= hi <= len(lines):
                raise ValueError((path, loc))
            parts.append([lo, hi, text])
        data.append({"path": path, "lines": lines, "title": title, "parts": parts})
    return data


PAGE = """<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>BO2 — kod algorytmów i testów</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#163440;background:#f3f6f7;font:16px/1.48 'Segoe UI',sans-serif}
header{background:#102e41;color:white;padding:18px 3vw}h1{font-size:21px;margin:0 0 12px}select,button{font:inherit;border:1px solid #bacbd1;border-radius:6px;padding:8px 12px;background:white;color:#133541;cursor:pointer}select{max-width:100%}header span{margin:0 1em;color:#9be2d3}
main{display:grid;grid-template-columns:37% 63%;height:calc(100vh - 135px)}aside,article{overflow:auto}aside{padding:1em}aside button{display:block;width:100%;text-align:left;margin-bottom:.7em}b{color:#007165;display:block;font-size:.92em}button.active{background:#daf1ea;border-left:5px solid #008672}article{background:#102535;color:#d9e8ed;font:14px/1.65 Consolas,monospace;padding:1em 0;white-space:pre}article div{width:max-content;min-width:100%;padding-right:1em;cursor:pointer}i{display:inline-block;width:4em;text-align:right;padding-right:1em;color:#95afb9;user-select:none;font-style:normal}.hl{background:#205555;color:#fff4bd}.hl i{color:#b4eddf}small{color:#405f6a}
@media(max-width:850px){main{grid-template-columns:100%;height:auto}aside{height:36vh}article{height:46vh}header span{display:none}header{padding:10px}h1{font-size:17px}select{width:55%}}
</style>
<header><h1>Planowanie lotów. Algorytmy i testy w kodzie</h1><select aria-label="Wybierz plik"></select> <button id="prev" aria-label="Poprzedni krok">←</button> <button id="next" aria-label="Następny krok">→</button><span></span></header>
<main><aside></aside><article aria-label="Kod źródłowy"></article></main>
<script>
const data=DATAJSON, $=s=>document.querySelector(s), sel=$('select'), notes=$('aside'), src=$('article')
let file=0, step=0;
data.forEach((v,i)=>sel.add(new Option(v.path.split('/').pop()+' — '+v.title,i)))
function show(i,j,align=true){
 file=i;sel.value=i;const f=data[i];step=Math.min(f.parts.length-1,Math.max(0,j));let [a,b]=f.parts[step];
 $('header span').textContent='Krok '+(step+1)+' z '+f.parts.length+'    /    '+a+'–'+b
 if(src.dataset.file!=i){
  src.dataset.file=i;src.replaceChildren();notes.replaceChildren()
  const t=document.createElement('small');t.textContent=f.path+'  —  Kliknij opis lub numer wiersza.';notes.append(t)
  f.parts.forEach(([l,h,s],k)=>{let el=document.createElement('button'),bold=document.createElement('b');bold.textContent='Wiersze '+l+'–'+h;el.append(bold,s);el.onclick=()=>show(i,k,false);notes.append(el)})
  f.lines.forEach((s,k)=>{let line=document.createElement('div'),num=document.createElement('i');num.textContent=k+1;line.append(num,s);line.onclick=()=>{let n=f.parts.findIndex(([l,h])=>k+1>=l&&k+1<=h);if(n>=0)show(i,n)};src.append(line)})
 }
 Array.from(src.children).forEach((el,k)=>el.classList.toggle('hl',k+1>=a&&k+1<=b))
 Array.from(notes.querySelectorAll('button')).forEach((el,k)=>el.classList.toggle('active',k===step))
 src.scrollTop=Math.max(0,(a-4)*parseFloat(getComputedStyle(src).lineHeight));src.scrollLeft=0
 if(align)notes.querySelector('.active').scrollIntoView({block:'nearest'})
}
sel.onchange=()=>show(+sel.value,0);$('#prev').onclick=()=>show(file,step-1);$('#next').onclick=()=>show(file,step+1);show(0,0)
</script></html>"""

if __name__ == "__main__":
    data = json.dumps(files(), ensure_ascii=False).replace("<", "\\u003c")
    (DOC / "Kod-krok-po-kroku.html").write_text(
        PAGE.replace("DATAJSON", data), encoding="utf-8"
    )
