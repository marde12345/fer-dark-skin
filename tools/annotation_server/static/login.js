"use strict";
document.getElementById("f").onsubmit=async e=>{e.preventDefault();const err=document.getElementById("err");err.textContent="";
 const r=await fetch("api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user:document.getElementById("u").value.trim(),pin:document.getElementById("p").value})});
 const j=await r.json().catch(()=>({}));if(r.ok){location.href=j.role==="admin"?"admin":"./"}else{err.textContent=j.error||"Gagal masuk"}};
