const room=document.querySelector(".graph-layout .room"),about=room.querySelector("aside"),all=[...room.querySelectorAll(".p")];
let pinned=location.hash.slice(1) in INFO?location.hash.slice(1):"plot_area",shown="";
const el=(n,t,p)=>{const e=document.createElement(n);if(t)e.textContent=t;p.append(e);return e};
function show(k,fade=true){if(k!==shown){shown=k;about.replaceChildren();const i=INFO[k];el("h2",i.name,about);el("p",i.says,about);
 if(i.code){el("h3","Change it",about);el("pre","plot."+i.code,about);const a=el("a","All words of "+i.code.split("(")[0]+"()",el("p","",about));a.href=i.link}
 if(i.tools.length){el("h3","In other tools",about);const d=el("dl","",about);for(const[a,b]of i.tools){el("dt",a,d);el("dd",b,d)}}}
 for(const p of all)p.classList.toggle("on",p.dataset.k===k);
 room.classList.toggle("away",fade&&!all.find(p=>p.dataset.k===k).matches(".area"))}
const seen=new Set();
for(const p of all){const k=p.dataset.k;if(!seen.has(k)){seen.add(k);p.tabIndex=0;p.setAttribute("role","button");p.setAttribute("aria-label",INFO[k].name)}
 p.addEventListener("pointerover",e=>{if(e.pointerType==="mouse")show(k)});p.addEventListener("click",()=>{pinned=k;show(k)});
 p.addEventListener("focus",()=>{pinned=k;show(k)})}
for(const s of room.querySelectorAll("svg"))s.addEventListener("pointerleave",()=>show(pinned));
show(pinned);
