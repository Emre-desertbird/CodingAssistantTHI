const $log=document.getElementById("log");
const $txt=document.getElementById("txt");
const $btn=document.getElementById("send");
const backend=window.MINI_CHAT_BACKEND||"";
document.getElementById("endpoint").textContent="POST "+backend;
function append(role,text,cls){const p=document.createElement("p");p.className="msg "+cls;p.textContent=(role?role+": ":"")+text;$log.appendChild(p);$log.scrollTop=$log.scrollHeight}
async function send(){const msg=$txt.value.trim();if(!msg||!backend)return;append("You",msg,"me");$txt.value="";try{const res=await fetch(backend,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message:msg})});const ct=res.headers.get("content-type")||"";if(!res.ok)throw new Error("HTTP "+res.status);if(ct.includes("application/json")){const j=await res.json();append("Assistant",String(j.reply??JSON.stringify(j)),"bot")}else{const t=await res.text();append("Assistant",t,"bot")}}catch(e){append("",String(e),"err")}}
$btn.addEventListener("click",send);
$txt.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send()}})
