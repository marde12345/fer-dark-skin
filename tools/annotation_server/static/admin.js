"use strict";
async function load(){const r=await fetch("api/admin/progress");if(r.status==401){location.href="./";return}const j=await r.json();
 const tb=document.getElementById("rows");tb.textContent="";
 for(const p of j.progress){const tr=document.createElement("tr");const pct=Math.round(100*p.done/p.total);
  const cells=[p.annotator+(p.role==="tester"?" (tes)":""),p.name?`${p.name} · ${p.whatsapp}`:"belum isi data",`${p.done} / ${p.total} (${pct}%)`,"",`${p.calibration_done} / ${p.calibration_total}`,p.no_reward?"tanpa reward":p.payout_done?"✓ terisi":"belum","",p.last_saved?wib(p.last_saved):"belum mulai"];
  cells.forEach((t,i)=>{const td=document.createElement("td");if(i==3){td.innerHTML='<div class=bar><div></div></div>';td.firstChild.firstChild.style.width=pct+"%"}else if(i==6){td.appendChild(badge(p.risk));td.title=p.risk.flags.join("; ")}else td.textContent=t;tr.appendChild(td)});tr.onclick=()=>detail(p.annotator);tb.appendChild(tr)}
 document.getElementById("upd").textContent="Admin: "+j.admin+" · diperbarui "+new Date().toLocaleTimeString("id-ID")}
document.getElementById("out").onclick=async()=>{await fetch("api/logout",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});location.href="./"};
const ID={Angry:"Marah",Disgust:"Jijik",Fear:"Takut",Happy:"Senang",Sad:"Sedih",Surprise:"Terkejut",Neutral:"Netral",Ambiguous:"Ambigu"};
const wib=t=>{if(!t)return"";const d=new Date(t.replace(/([+-]\d\d)(\d\d)$/,"$1:$2"));return isNaN(d)?t:d.toLocaleString("id-ID",{timeZone:"Asia/Jakarta",dateStyle:"short",timeStyle:"medium"})};
async function detail(u){const r=await fetch("api/admin/labels?user="+encodeURIComponent(u));if(!r.ok)return;const j=await r.json();
 const $=id=>document.getElementById(id);$("detail").hidden=false;$("d_title").textContent="Hasil "+u;
 const pr=j.profile,po=j.payout;$("d_person").textContent=pr?`${pr.name} · WA ${pr.whatsapp} · usia ${pr.age} · interaksi dengan masyarakat Papua: ${pr.familiar} · reward: ${j.no_reward?"tanpa reward":po?po.method+(po.bank?" "+po.bank:"")+" "+po.account+" a.n. "+po.holder:"belum diisi"}`:"Belum mengisi data diri.";
 const cnt={};j.labels.forEach(l=>{const k=l.tech?"kegagalan teknis":(ID[l.label]||"(belum)");cnt[k]=(cnt[k]||0)+1});
 const rk=j.risk,rb=$("d_risk");rb.textContent="Risiko: ";rb.appendChild(badge(rk));
 if(rk.flags&&rk.flags.length)rb.appendChild(document.createTextNode(" · "+rk.flags.join(" · ")));
 if(rk.median_seconds!==undefined)rb.appendChild(document.createTextNode(` · median ${String(rk.median_seconds).replace(".",",")} detik per wajah`+(rk.agreement!=null?` · sepakat dengan mayoritas ${Math.round(rk.agreement*100)}% dari ${rk.compared} wajah`:"")));
 const d=j.distribution,dd=$("d_dist");dd.textContent="";
 dd.appendChild(table([["Jumlah",Object.fromEntries(Object.entries(d.expression).map(([k,v])=>[EXPN(k),v]))]],EXP.map(EXPN),"Ekspresi"));
 dd.appendChild(table([["Jumlah",d.monk]],["1","2","3","4","5","6","7","8","9","10","?"],"Monk"));
 dd.appendChild(table([["Jumlah",Object.fromEntries(Object.entries(d.group).map(([k,v])=>[GRP[k]||k,v]))]],Object.values(GRP),"Kelompok"));
 $("d_sum").textContent=j.labels.length?`${j.labels.length} label tersimpan. `+Object.entries(cnt).map(([k,v])=>`${k} ${v}`).join(", "):"Belum ada label.";
 const tb=$("d_rows");tb.textContent="";
 for(const l of j.labels){const tr=document.createElement("tr");const img=document.createElement("img");img.loading="lazy";img.alt=l.case_id;img.src="api/admin/img/"+l.case_id+".jpg";
  const c0=document.createElement("td");c0.appendChild(img);c0.appendChild(document.createElement("br"));c0.appendChild(document.createTextNode(l.case_id));
  if(!l.assigned){const s=document.createElement("div");s.className="old";s.textContent="tidak lagi dalam pembagian";c0.appendChild(s)}
  tr.appendChild(c0);[ID[l.label]||"",l.monk,l.tech,l.note,wib(l.updated_at)].forEach(t=>{const td=document.createElement("td");td.textContent=t||"";tr.appendChild(td)});tb.appendChild(tr)}
 $("detail").scrollIntoView({behavior:"smooth"})}
document.getElementById("d_close").onclick=()=>{document.getElementById("detail").hidden=true};
function badge(r){const s=document.createElement("span");const known=["Tinggi","Sedang","Rendah"].includes(r.level);
 s.className="rk "+(known?"rk-"+r.level:"rk-x");s.textContent=known?r.level:"belum cukup data";return s}
function table(rows,cols,head){const t=document.createElement("table");t.className="dist";const h=t.createTHead().insertRow();[head,...cols,"Total"].forEach(c=>{const th=document.createElement("th");th.textContent=c;h.appendChild(th)});
 const b=t.createTBody();for(const [name,vals] of rows){const tr=b.insertRow();const tot=cols.reduce((a,c)=>a+(vals[c]||0),0);
  [name,...cols.map(c=>vals[c]||0),tot].forEach(v=>{tr.insertCell().textContent=v})}return t}
const EXP=["Angry","Disgust","Fear","Happy","Sad","Surprise","Neutral","Ambiguous","Technical"];
const EXPN=k=>k==="Technical"?"Teknis":ID[k]||k;
const GRP={"Dark":"Kecerahan Rendah","Dark Medium":"Kecerahan Sedang","Light Medium":"Kecerahan Tinggi"};
async function loadDist(){const r=await fetch("api/admin/distribution");if(!r.ok)return;const j=await r.json();const box=document.getElementById("dist");box.textContent="";
 if(!j.cells.length){box.textContent="Belum ada label dari anotator.";return}
 const by={};j.cells.forEach(c=>{(by[c.group]=by[c.group]||{})[EXPN(c.label)]=c.n});
 box.appendChild(table(j.groups.map(g=>[GRP[g]||g,by[g]||{}]),EXP.map(EXPN),"Kelompok"))}
load();loadDist();setInterval(()=>{load();loadDist()},30000);
