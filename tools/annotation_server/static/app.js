"use strict";
const LABELS=[["Angry","Marah"],["Disgust","Jijik"],["Fear","Takut"],["Happy","Senang"],["Sad","Sedih"],["Surprise","Terkejut"],["Neutral","Netral"],["Ambiguous","Ambigu"]];
const TECH=[["not_a_face","bukan wajah"],["face_cut_off","wajah terpotong"],["too_blurred_or_small","terlalu kabur atau kecil"],["too_dark_or_bright","terlalu gelap atau terang"],["other_technical","masalah lain (tulis di catatan)"]];
const MONK=["#f6ede4","#f3e7db","#f7ead0","#eadaba","#d7bd96","#a07e56","#825c43","#604134","#3a312a","#292420"];
const PF=["name","whatsapp","email","age","gender","origin","occupation","familiar"],RF=["method","bank","account","holder"];
const SEC_PER_FACE=10;
const $=id=>document.getElementById(id);
let cases=[],st={},cur=0,noteTimer=null,hasPerson=false,celebrated=false,view="",advanceTimer=null,noReward=false;
const blank=()=>({label:"",monk:"",tech:"",note:""});
const done=s=>!!(s&&(s.tech||(s.label&&s.monk)));
const nDone=()=>cases.filter(c=>done(st[c.id])).length;
const allDone=()=>cases.length>0&&nDone()===cases.length;
const post=(url,body)=>fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
function dur(n){const m=Math.max(1,Math.round(n*SEC_PER_FACE/60));return m>=60?`sekitar ${(m/60).toFixed(1).replace(".",",")} jam`:`sekitar ${m} menit`}
function toast(t){const e=$("toast");e.textContent=t;e.classList.add("show");clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove("show"),2600)}
function setSave(t,c){$("save").textContent=t;$("save").className=c||""}

async function save(id){setSave("Menyimpan…","busy");
 for(let k=0;k<3;k++){try{const r=await post("api/label",{case_id:id,...st[id]});
  if(r.ok){setSave("Tersimpan ✓");progress();if(allDone()&&!celebrated)show("finish");return}
  if(r.status==401){setSave("Sesi berakhir, silakan masuk lagi","err");setTimeout(()=>location.reload(),1500);return}
  if(r.status<500){setSave("Gagal menyimpan ("+r.status+")","err");return}}catch(e){}
  await new Promise(r=>setTimeout(r,800*(k+1)))}
 setSave("Gagal menyimpan, periksa internet lalu pilih ulang","err")}

function nextOpen(from){for(let k=1;k<=cases.length;k++){const j=(from+k)%cases.length;if(!done(st[cases[j].id]))return j}return -1}
function milestone(before,after){const n=cases.length;
 const cal=cases.filter(c=>c.batch==="B00");if(cal.length&&cal.every(c=>done(st[c.id]))&&!milestone.cal){milestone.cal=1;return toast("Kalibrasi selesai. Lanjutkan seperti biasa.")}
 for(const p of [25,50,75])if(before<n*p/100&&after>=n*p/100)return toast(`${p}% selesai. Boleh istirahat sejenak, progres sudah tersimpan.`)}

function choose(key,v){const id=cases[cur].id,s=st[id],was=done(s),before=nDone();
 s[key]=s[key]===v?"":v;if(s[key]){s.tech="";$("techbox").open=false}
 render();save(id);
 if(!was&&done(s)){milestone(before,before+1);
  if($("auto").checked){clearTimeout(advanceTimer);advanceTimer=setTimeout(()=>{const j=nextOpen(cur);if(j>=0&&cases[cur].id===id){cur=j;render()}},350)}}}

function mk(parent,vals,key,style){vals.forEach(([v,t],i)=>{const b=document.createElement("button");b.type="button";b.textContent=t;b.dataset.v=v;
 b.setAttribute("aria-pressed","false");if(style)style(b,i);b.onclick=()=>choose(key,v);$(parent).appendChild(b)})}

function progress(){const n=nDone(),left=cases.length-n;
 $("prog").textContent=left?`${n} dari ${cases.length} selesai · sisa ${dur(left)}`:`Semua ${cases.length} selesai`;
 $("progbar").style.width=(100*n/cases.length)+"%"}

function render(){const c=cases[cur],s=st[c.id];
 $("cid").textContent=`Wajah ${cur+1} dari ${cases.length}`+(c.batch=="B00"?" · kalibrasi":"");
 const img=document.createElement("img");img.alt="Wajah yang dinilai";img.src=`img/${c.id}.jpg`;$("imgbox").replaceChildren(img);
 const nx=cases[cur+1];if(nx){const pre=new Image();pre.src=`img/${nx.id}.jpg`}
 document.querySelectorAll("#labels button").forEach(b=>{const on=b.dataset.v==s.label;b.classList.toggle("on",on);b.setAttribute("aria-pressed",on)});
 document.querySelectorAll("#monk button").forEach(b=>{const on=b.dataset.v==s.monk;b.classList.toggle("on",on);b.setAttribute("aria-pressed",on)});
 $("tech").value=s.tech;if(s.tech)$("techbox").open=true;$("note").value=s.note;if(s.note)$("notebox").open=true;
 $("prev").disabled=cur==0;$("next").disabled=cur==cases.length-1;progress()}

function show(v){view=v;["intro","person","brief","work","finish"].forEach(k=>$(k).classList.toggle("hidden",k!==v));
 $("navbar").classList.toggle("hidden",v!=="work");$("save").classList.toggle("hidden",v!=="work");
 $("editperson").classList.toggle("hidden",!hasPerson||v==="person");
 if(v==="finish")celebrated=true;
 if(v==="work")render();else $("cid").textContent={intro:"Selamat datang",person:noReward?"Data diri":"Data diri dan reward",brief:"Petunjuk singkat",finish:"Anotasi selesai"}[v];
 window.scrollTo(0,0)}

function initPerson(j){const pr=j.profile||{},po=j.payout||{};PF.forEach(k=>$("p_"+k).value=pr[k]||"");RF.forEach(k=>$("r_"+k).value=po[k]||"");
 noReward=!!j.no_reward;document.body.classList.toggle("noreward",noReward);
 if(noReward)document.querySelectorAll("#payoutcard [required]").forEach(e=>e.required=false);
 hasPerson=!!(j.profile&&(j.payout||noReward));$("p_consent").checked=hasPerson;
 const method=()=>{const m=$("r_method").value,bank=m==="Bank";$("r_bankrow").classList.toggle("hidden",!bank);
  $("r_acclabel").textContent=bank?"Nomor rekening *":m?`Nomor ${m} *`:"Nomor rekening atau e-wallet *";$("useWa").classList.toggle("hidden",!m||bank);
  if(m&&!$("r_holder").value)$("r_holder").value=$("p_name").value};
 method();$("r_method").onchange=method;$("useWa").onclick=()=>{$("r_account").value=$("p_whatsapp").value.replace(/\D/g,"")};
 $("pform").onsubmit=async e=>{e.preventDefault();const profile={consent:$("p_consent").checked},payout={};
  PF.forEach(k=>profile[k]=$("p_"+k).value);RF.forEach(k=>payout[k]=$("r_"+k).value);
  $("pmsg").textContent="Menyimpan…";$("pmsg").className="msg";
  try{const r=await post("api/person",noReward?{profile}:{profile,payout});const x=await r.json().catch(()=>({}));
   if(r.ok){const first=!hasPerson;hasPerson=true;show(first?"brief":allDone()?"finish":"work");return}
   $("pmsg").textContent=x.error||"Gagal menyimpan";$("pmsg").className="msg bad"}catch(err){$("pmsg").textContent="Gagal menyimpan, periksa internet";$("pmsg").className="msg bad"}}}

async function init(){$("logout").onclick=async()=>{await post("api/logout",{});location.href="./"};
 const r=await fetch("api/session");if(r.status==401){location.reload();return}if(!r.ok){$("cid").textContent="Akses ditolak";return}
 const j=await r.json();cases=j.cases;$("who").textContent="Akun "+j.annotator+" ·";
 cases.forEach(c=>{st[c.id]=Object.assign(blank(),j.labels[c.id]||{})});
 initPerson(j);
 const n=cases.length,hasCal=cases.some(c=>c.batch==="B00");
 $("i_n").textContent=$("b_n").textContent=n;$("i_t").textContent=$("b_t").textContent=dur(n);$("b_cal").classList.toggle("hidden",!hasCal);
 milestone.cal=hasCal&&cases.filter(c=>c.batch==="B00").every(c=>done(st[c.id]));
 mk("labels",LABELS,"label");
 mk("monk",MONK.map((c,i)=>[String(i+1),String(i+1)]).concat([["?","?"]]),"monk",(b,i)=>{if(i<10){b.style.background=MONK[i];b.style.color=i>=5?"#fff":"#111";b.setAttribute("aria-label","Warna kulit "+(i+1))}else b.setAttribute("aria-label","Tidak bisa menilai")});
 TECH.forEach(([v,t])=>{const o=document.createElement("option");o.value=v;o.textContent=t;$("tech").appendChild(o)});
 $("tech").onchange=e=>{const id=cases[cur].id,s=st[id],was=done(s),before=nDone();s.tech=e.target.value;if(s.tech){s.label="";s.monk=""}render();save(id);
  if(!was&&done(s)){milestone(before,before+1);if($("auto").checked)setTimeout(()=>{const j2=nextOpen(cur);if(j2>=0&&cases[cur].id===id){cur=j2;render()}},500)}};
 $("note").oninput=e=>{const id=cases[cur].id;st[id].note=e.target.value;clearTimeout(noteTimer);noteTimer=setTimeout(()=>save(id),700)};
 try{const a=localStorage.getItem("annot_auto");if(a!==null)$("auto").checked=a==="1"}catch(e){}
 $("auto").onchange=()=>{try{localStorage.setItem("annot_auto",$("auto").checked?"1":"0")}catch(e){}};
 $("openDefs").onclick=()=>{$("defs").open=!$("defs").open};
 $("prev").onclick=()=>{clearTimeout(advanceTimer);if(cur>0){cur--;render()}};
 $("next").onclick=()=>{clearTimeout(advanceTimer);if(cur<cases.length-1){cur++;render()}};
 $("nextopen").onclick=()=>{const j2=nextOpen(cur);if(j2<0)show("finish");else{cur=j2;render()}};
 $("toPerson").onclick=()=>show("person");$("start").onclick=()=>show("work");$("review").onclick=()=>{cur=0;show("work")};
 $("editperson").onclick=()=>show("person");$("editperson").textContent=noReward?"Data diri":"Data diri dan reward";
 const first=cases.findIndex(c=>!done(st[c.id]));cur=first<0?0:first;setSave("Siap");
 const started=cases.some(c=>st[c.id].label||st[c.id].monk||st[c.id].tech);
 show(!hasPerson?"intro":allDone()?"finish":started?"work":"brief")}

document.addEventListener("keydown",e=>{if(view!=="work"||["TEXTAREA","SELECT","INPUT"].includes(e.target.tagName))return;
 if(e.key==="ArrowLeft")$("prev").click();if(e.key==="ArrowRight")$("next").click()});
init();
