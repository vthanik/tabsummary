const room=document.querySelector(".graph-layout .room"),bar=room.querySelector("aside"),now=bar.firstElementChild,all=[...room.querySelectorAll(".p")];
const [name,link,says,code,copy]=["h2","a","p","pre","button"].map(t=>now.querySelector(t));
let pinned="",shown="",from=null;
function show(k){if(k!==shown){shown=k;const i=INFO[k];name.textContent=i.name;says.textContent=i.says;
 code.textContent=i.line||"No method changes this area alone.";code.parentNode.classList.toggle("none",!i.line);code.scrollLeft=0;
 link.hidden=!i.line;link.textContent=`All words of ${i.method}()`;link.href=i.link}
 for(const p of all)p.classList.toggle("on",p.dataset.k===k)}
// A hidden copy for each part gives the bar the height of the longest, so nothing below it ever moves.
for(const k in INFO){show(k);const one=now.cloneNode(true);one.inert=true;one.removeAttribute("aria-live");bar.append(one)}
const seen=new Set(),pin=k=>{pinned=k;show(k)};
for(const p of all){const k=p.dataset.k;
 p.addEventListener("pointerover",e=>{if(e.pointerType==="mouse")show(k)});p.addEventListener("click",()=>pin(k));
 if(seen.has(k)){p.setAttribute("aria-hidden","true");continue} // one stop for the keys; a listener for the focus alone would make another
 seen.add(k);p.tabIndex=0;p.setAttribute("role","button");p.setAttribute("aria-label",INFO[k].name);
 p.addEventListener("focus",()=>{pin(k);if(!p.matches(":focus-visible"))return; // the bar must not hide it
  const high=bar.offsetHeight+12,below=getComputedStyle(bar).order==="1";
  p.style.scrollMargin=below?`12px 0 ${high}px`:`calc(var(--head,0px) + ${high}px) 0 12px`;p.scrollIntoView({block:"nearest"})});
 p.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault(); // Space would scroll the page
  if(INFO[k].line){from=p;copy.focus()}}})}
// Escape goes back to the part, and Tab after Copy to the next one, not to the first.
bar.addEventListener("keydown",e=>{if(e.key==="Escape"||e.key==="Tab"&&!e.shiftKey&&e.target===copy){from?.focus();from=null}});
copy.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(code.textContent);copy.textContent="Copied"}
 catch{getSelection().selectAllChildren(code);copy.textContent="Marked"}setTimeout(()=>copy.textContent="Copy",1500)});
for(const s of room.querySelectorAll("svg"))s.addEventListener("pointerleave",()=>show(pinned));
pin(location.hash.slice(1) in INFO?location.hash.slice(1):"grid");
