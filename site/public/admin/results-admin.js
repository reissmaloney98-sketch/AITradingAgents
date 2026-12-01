/* Trading Results Manager. Uses /api/admin-results (admin cookie). Images are resized to WebP in the browser before upload; videos upload in 4 MB parts. */
(function(){
var $=function(id){return document.getElementById(id)};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
function note(t){var m=$("msg");m.textContent=t;m.style.display="block";clearTimeout(note.t);note.t=setTimeout(function(){m.style.display="none"},3500)}
async function api(body){var r=await fetch("/api/admin-results",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)});if(r.status===401){location.href="/admin/login.html";throw new Error("auth")}var d=await r.json();if(!r.ok)throw new Error(d.error||"Error");return d}
var E=[],S={liveActive:false},AGENTS=["AI Trading Agents","AI Agents (own strategy)","Signal lane","Market Intelligence","Signal Copier"];
function state(e){if(!e.published)return'<span class="pill">Draft</span>';if(e.publishAt&&new Date(e.publishAt)>new Date())return'<span class="pill">Scheduled '+esc(e.publishAt.slice(0,16).replace("T"," "))+"</span>";return'<span class="pill ok">Published</span>'}
function money(n){return n==null?"":(n>=0?"+£":"−£")+Math.abs(n).toFixed(2)}
function local(iso){if(!iso)return"";var d=new Date(iso);return isNaN(d)?"":d.toISOString().slice(0,16)}

window.loadResults=async function(){
 var r=await fetch("/api/admin-results");if(r.status===401){location.href="/admin/login.html";return}
 var d=await r.json();E=d.entries||[];S=d.settings||S;
 $("rsLive").checked=!!S.liveActive;$("rsAuto").checked=!!S.autoPublish;$("rsTok").value=d.syncToken||"";
 $("rsCount").textContent=E.length+" entries · "+E.filter(function(e){return e.published}).length+" published";
 $("rsBody").innerHTML=E.map(function(e){return"<tr><td>"+esc(e.date.slice(0,16).replace("T"," "))+"</td><td>"+esc(e.kind)+(e.featured?' <span class="pill ok">Featured</span>':"")+"</td><td>"+esc(e.title)+"</td><td>"+esc(e.account)+"</td><td>"+esc(e.agent)+'</td><td class="'+(e.pnl>0?"okc":e.pnl<0?"badc":"")+'">'+money(e.pnl)+"</td><td>"+state(e)+'</td><td class="act"><button class="ghost" data-re="'+esc(e.id)+'">Edit</button> <button class="ghost" data-rp="'+esc(e.id)+'">'+(e.published?"Unpublish":"Publish")+'</button> <button class="ghost danger" data-rd="'+esc(e.id)+'">Delete</button></td></tr>'}).join("")||'<tr><td colspan=8 class="empty">No entries yet.</td></tr>';
};

/* editor */
var cur=null;
function field(id){return $("re-"+id)}
function openEditor(e){cur=e||null;e=e||{kind:"trade",account:"demo",published:false,images:[],date:new Date().toISOString()};
 ["kind","title","caption","instrument","agent","side","volume","entry","exit","pnl","account","status","category","ticket","video","poster"].forEach(function(k){field(k).value=e[k]==null?"":e[k]});
 field("date").value=local(e.date);field("publishAt").value=local(e.publishAt);field("featured").checked=!!e.featured;field("published").checked=!!e.published;
 imgs=(e.images||[]).slice();drawImgs();$("rsEditor").hidden=false;$("rsEditor").scrollIntoView({behavior:"smooth"});kindUI()}
function kindUI(){var k=field("kind").value;document.querySelectorAll("#rsEditor [data-for]").forEach(function(el){el.hidden=el.dataset.for.split(" ").indexOf(k)<0})}
var imgs=[];
function drawImgs(){$("re-imgs").innerHTML=imgs.map(function(u,i){return'<span class="thumb"><img src="'+esc(u)+'" alt=""><button type="button" data-ri="'+i+'" title="Remove">×</button></span>'}).join("")||'<span class="muted">No images yet.</span>'}
function collect(){var o={};["kind","title","caption","instrument","agent","side","volume","entry","exit","pnl","account","status","category","ticket","video","poster"].forEach(function(k){o[k]=field(k).value.trim()});
 o.date=field("date").value?new Date(field("date").value+"Z").toISOString():"";o.publishAt=field("publishAt").value?new Date(field("publishAt").value+"Z").toISOString():"";
 o.featured=field("featured").checked;o.published=field("published").checked;o.images=imgs;return o}

/* uploads */
function toWebp(file){return new Promise(function(res,rej){var u=URL.createObjectURL(file),im=new Image();im.onload=function(){var s=Math.min(1,1920/im.naturalWidth),c=document.createElement("canvas");c.width=Math.round(im.naturalWidth*s);c.height=Math.round(im.naturalHeight*s);c.getContext("2d").drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);c.toBlob(function(b){b?res(b):rej(new Error("Could not convert image"))},"image/webp",.86)};im.onerror=function(){rej(new Error("Not an image"))};im.src=u})}
function posterFrom(file){return new Promise(function(res){var v=document.createElement("video"),u=URL.createObjectURL(file);v.muted=true;v.playsInline=true;v.preload="auto";v.src=u;
 v.onloadeddata=function(){v.currentTime=Math.min(1,(v.duration||2)/3)};v.onseeked=function(){var s=Math.min(1,1280/v.videoWidth),c=document.createElement("canvas");c.width=Math.round(v.videoWidth*s);c.height=Math.round(v.videoHeight*s);c.getContext("2d").drawImage(v,0,0,c.width,c.height);c.toBlob(function(b){URL.revokeObjectURL(u);res(b)},"image/webp",.84)};v.onerror=function(){res(null)}})}
async function upload(blob,name,label){
 var init=await api({action:"media-init",type:blob.type||"application/octet-stream",size:blob.size,name:name});
 var P=init.partSize,n=Math.ceil(blob.size/P);
 for(var i=0;i<n;i++){$("rsUp").textContent=label+": uploading part "+(i+1)+" of "+n+"…";
  var r=await fetch("/api/admin-results?media="+init.id+"&part="+i,{method:"PUT",body:blob.slice(i*P,(i+1)*P)});if(!r.ok)throw new Error("Upload failed on part "+(i+1))}
 var d=await api({action:"media-done",id:init.id});$("rsUp").textContent=label+": done";return d.url}
async function addImages(files){for(var f of files){try{var w=await toWebp(f);imgs.push(await upload(w,f.name.replace(/\.\w+$/,"")+".webp","Image "+f.name));drawImgs()}catch(e){note(e.message)}}}
async function addVideo(f){if(!f)return;if(f.size>300*1024*1024){note("Videos up to 300 MB. Export a shorter or smaller MP4.");return}
 try{var p=await posterFrom(f);if(p)field("poster").value=await upload(p,"poster.webp","Thumbnail");field("video").value=await upload(f,f.name,"Video "+f.name);note("Video uploaded. Save the entry to keep it.")}catch(e){note(e.message)}}

document.addEventListener("click",async function(ev){var b=ev.target.closest("button");if(!b)return;
 try{
 if(b.id==="rsNew"){openEditor(null);return}
 if(b.id==="rsTokShow"){var t=$("rsTok");t.type=t.type==="password"?"text":"password";b.textContent=t.type==="password"?"Show":"Hide";return}
 if(b.id==="rsTokCopy"){await navigator.clipboard.writeText($("rsTok").value);note("Token copied");return}
 if(b.id==="rsCancel"){$("rsEditor").hidden=true;return}
 if(b.id==="rsSave"){var d=await api({action:"save",id:cur&&cur.id,entry:collect()});note("Saved");$("rsEditor").hidden=true;loadResults();return}
 if(b.id==="rsImportBtn"){var r=await api({action:"import",text:$("rsImport").value,account:$("rsImportAcct").value});note("Found "+r.found+": "+r.added+" added as drafts, "+r.skipped+" duplicates skipped. Review, then publish.");$("rsImport").value="";loadResults();return}
 if(b.dataset.ri!==undefined){imgs.splice(+b.dataset.ri,1);drawImgs();return}
 var id=b.dataset.re||b.dataset.rp||b.dataset.rd;if(!id)return;var e=E.find(function(x){return x.id===id});if(!e)return;
 if(b.dataset.re){openEditor(e);return}
 if(b.dataset.rp){await api({action:"save",id:id,entry:Object.assign({},e,{published:!e.published})});note(e.published?"Unpublished":"Published");loadResults();return}
 if(b.dataset.rd){if(!confirm("Delete \""+e.title+"\"? This cannot be undone."))return;await api({action:"delete",id:id});note("Deleted");loadResults();return}
 }catch(e){note(e.message)}
});
document.addEventListener("change",async function(ev){var t=ev.target;
 if(t.id==="re-kind")kindUI();
 if(t.id==="re-files")addImages(Array.from(t.files)),t.value="";
 if(t.id==="re-vfile")addVideo(t.files[0]),t.value="";
 if(t.id==="rsAuto"){try{await api({action:"settings",autoPublish:t.checked});note(t.checked?"Synced trades will publish straight away":"Synced trades arrive as drafts")}catch(e){note(e.message);t.checked=!t.checked}}
 if(t.id==="rsLive"){try{await api({action:"settings",liveActive:t.checked});note(t.checked?"Live results section is now ON":"Live results section is back to Coming soon")}catch(e){note(e.message);t.checked=!t.checked}}
});
var dl=$("re-agents");if(dl)dl.innerHTML=AGENTS.map(function(a){return"<option value=\""+a+"\">"}).join("");
})();
