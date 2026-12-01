/* Social Media Video Library (admin only). Files go to private persistent storage in 4 MB parts with a progress bar.
   Nothing is posted anywhere: this is for preparing and copying captions when posting by hand. */
(function(){
var $=function(id){return document.getElementById(id)};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
function note(t){var m=$("msg");m.textContent=t;m.style.display="block";clearTimeout(note.t);note.t=setTimeout(function(){m.style.display="none"},3500)}
async function api(body){var r=await fetch("/api/admin-media",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)});if(r.status===401){location.href="/admin/login.html";throw new Error("auth")}var d=await r.json();if(!r.ok)throw new Error(d.error||"Error");return d}
var V=[],CATS=[],PLATS=[],chip="",MAX=500*1024*1024,TYPES=["video/mp4","video/quicktime","video/webm","video/x-m4v"];
var STL={draft:"Draft",ready:"Ready to post",published:"Published"};
var fileUrl=function(id){return id?"/api/admin-media-file?id="+encodeURIComponent(id):""};
function dur(s){if(s==null)return"";s=Math.round(s);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0")}
function size(b){return b?(b>1048576?(b/1048576).toFixed(1)+" MB":Math.round(b/1024)+" KB"):""}
function day(iso){var d=new Date(iso);return isNaN(d)?"":d.toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"})}

/* dropdown */
document.addEventListener("click",function(e){var dd=document.querySelector(".dd");if(!dd)return;var b=e.target.closest(".ddb");if(b){var o=!dd.classList.contains("open");dd.classList.toggle("open",o);b.setAttribute("aria-expanded",o);return}if(!e.target.closest(".dd"))dd.classList.remove("open")});
document.addEventListener("keydown",function(e){if(e.key==="Escape"){var dd=document.querySelector(".dd");dd&&dd.classList.remove("open");closeAll()}});

window.loadMedia=async function(){
 var r=await fetch("/api/admin-media");if(r.status===401){location.href="/admin/login.html";return}
 var d=await r.json();V=d.videos||[];CATS=d.categories||[];PLATS=d.platforms||[];
 if($("mCat").options.length<2){CATS.forEach(function(c){$("mCat").add(new Option(c,c));$("me-category").add(new Option(c,c))});PLATS.forEach(function(p){$("mPlat").add(new Option(p,p))});
  $("me-platforms").innerHTML=PLATS.map(function(p){return'<label><input type="checkbox" value="'+esc(p)+'"> '+esc(p)+"</label>"}).join("")}
 draw()};

function filtered(){var q=$("mQ").value.toLowerCase().trim(),c=$("mCat").value||chip,s=$("mStat").value,p=$("mPlat").value;
 return V.filter(function(v){if(c&&v.category!==c)return false;if(s&&v.status!==s)return false;if(p&&v.platforms.indexOf(p)<0)return false;
  if(q&&[v.title,v.description,v.tiktokCaption,v.instagramCaption,v.hashtags,(v.tags||[]).join(" ")].join(" ").toLowerCase().indexOf(q)<0)return false;return true})}
function draw(){
 var by={};V.forEach(function(v){by[v.category]=(by[v.category]||0)+1});
 $("mCount").textContent=V.length+" video"+(V.length===1?"":"s")+" · "+V.filter(function(v){return v.status==="ready"}).length+" ready to post · "+V.filter(function(v){return v.status==="published"}).length+" published";
 $("mChips").innerHTML='<button data-mchip="" class="'+(chip?"":"on")+'">All ('+V.length+")</button>"+CATS.map(function(c){return'<button data-mchip="'+esc(c)+'" class="'+(chip===c?"on":"")+'">'+esc(c)+" ("+(by[c]||0)+")</button>"}).join("");
 var F=filtered();
 $("mGrid").innerHTML=F.length?F.map(function(v){return'<article class="mcard"><div class="mth" data-mview="'+esc(v.id)+'">'+(v.thumbId?'<img loading="lazy" src="'+fileUrl(v.thumbId)+'" alt="">':'<div class="ph">No thumbnail</div>')+'<span class="mst '+v.status+'">'+STL[v.status]+"</span>"+(v.duration!=null?'<span class="mdur">'+dur(v.duration)+"</span>":"")+'<div class="play"><b>▶</b></div></div>'+
  '<div class="mbody"><b>'+esc(v.title)+'</b><span class="mmeta">'+esc(v.category)+"</span><span class=\"mmeta\">"+day(v.createdAt)+(v.size?" · "+size(v.size):"")+'</span><div class="mplat">'+(v.platforms.length?v.platforms.map(function(p){return"<span>"+esc(p)+"</span>"}).join(""):'<span style="opacity:.6">No platform set</span>')+"</div></div>"+
  '<div class="mact"><button class="ghost" data-mview="'+esc(v.id)+'">View</button><button class="ghost" data-medit="'+esc(v.id)+'">Edit</button><button class="ghost danger" data-mdel="'+esc(v.id)+'">Delete</button></div></article>'}).join(""):'<div class="mempty">'+(V.length?"No videos match these filters.":"No videos yet. Press <b>+ Upload video</b> to add your first explanation or promo video.")+"</div>";
}
["mQ","mCat","mStat","mPlat"].forEach(function(id){$(id).addEventListener(id==="mQ"?"input":"change",function(){if(id==="mCat")chip=$("mCat").value;draw()})});

/* viewer */
function openModal(id){$(id).hidden=false;document.body.style.overflow="hidden"}
function closeAll(){["mView","mEdit"].forEach(function(id){var m=$(id);if(!m.hidden){m.hidden=true;m.querySelectorAll("video").forEach(function(x){x.pause()})}});document.body.style.overflow="";if(prevURL){URL.revokeObjectURL(prevURL);prevURL=null}}
function blk(label,text,key){return text?'<div class="blk"><div class="t">'+label+'<button class="ghost" data-mcopy="'+key+'">Copy</button></div><pre id="cp-'+key+'">'+esc(text)+"</pre></div>":""}
function view(v){
 var tt=[v.tiktokCaption,v.hashtags].filter(Boolean).join("\n\n"),ig=[v.instagramCaption,v.hashtags].filter(Boolean).join("\n\n");
 $("mvVideo").src=fileUrl(v.fileId);$("mvVideo").poster=v.thumbId?fileUrl(v.thumbId):"";
 $("mvPrep").innerHTML='<span class="mst '+v.status+'" style="position:static;display:inline-block">'+STL[v.status]+'</span><h2 style="margin-top:8px">'+esc(v.title)+'</h2><div class="mmeta">'+esc(v.category)+" · "+day(v.createdAt)+(v.duration!=null?" · "+dur(v.duration):"")+(v.width?" · "+v.width+"×"+v.height:"")+'</div><div class="mplat" style="margin:8px 0">'+v.platforms.map(function(p){return"<span>"+esc(p)+"</span>"}).join("")+(v.tags&&v.tags.length?v.tags.map(function(t){return'<span style="opacity:.7">#'+esc(t)+"</span>"}).join(""):"")+"</div>"+
  (v.description?'<p class="muted" style="margin:6px 0 0;white-space:pre-wrap">'+esc(v.description)+"</p>":"")+
  blk("Suggested post title",v.postTitle,"pt")+blk("TikTok caption + hashtags",tt,"tt")+blk("Instagram caption + hashtags",ig,"ig")+blk("Hashtags only",v.hashtags,"hs")+blk("Call to action",v.cta,"cta")+blk("Website link",v.link,"ln")+
  (!v.postTitle&&!v.tiktokCaption&&!v.instagramCaption?'<p class="muted" style="margin-top:12px">No captions yet. Press Edit to add them.</p>':"")+
  '<div class="row" style="margin-top:14px;justify-content:flex-start;gap:8px;flex-wrap:wrap">'+(v.status!=="ready"?'<button class="ghost" data-mmark="ready" data-mid="'+esc(v.id)+'">Mark ready to post</button>':"")+(v.status!=="published"?'<button class="ghost" data-mmark="published" data-mid="'+esc(v.id)+'">Mark published</button>':"")+'<button class="ghost" data-medit="'+esc(v.id)+'">Edit</button><button class="ghost" data-mdl="'+esc(v.id)+'">Download</button></div>';
 openModal("mView")}

/* editor */
var cur=null,newFile=null,prevURL=null,thumbBlob=null,meta={};
function fields(){return["title","description","category","status","tags","postTitle","tiktokCaption","instagramCaption","hashtags","cta","link"]}
function edit(v){cur=v||null;newFile=null;thumbBlob=null;meta={};$("meErr").textContent="";$("meProg").hidden=true;$("meThumbImg").hidden=true;
 $("meTitle").textContent=v?"Edit video":"Upload video";$("meDrop").querySelector("b").textContent=v?"Replace video":"Choose a video";
 v=v||{status:"draft",category:CATS[7],platforms:[],tags:[],link:"https://aitradingagents.dev/"};
 fields().forEach(function(k){var el=$("me-"+k);el.value=k==="tags"?(v.tags||[]).join(", "):(v[k]||"")});
 if(!v.category)$("me-category").value=CATS[7];if(!v.link)$("me-link").value="https://aitradingagents.dev/";
 $("me-platforms").querySelectorAll("input").forEach(function(c){c.checked=(v.platforms||[]).indexOf(c.value)>=0});
 var pv=$("mePrev");if(cur&&cur.fileId){pv.src=fileUrl(cur.fileId);pv.hidden=false;$("meThumb").hidden=false;$("meInfo").textContent=[dur(cur.duration),size(cur.size),cur.width?cur.width+"×"+cur.height:""].filter(Boolean).join(" · ")}else{pv.removeAttribute("src");pv.load();pv.hidden=true;$("meThumb").hidden=true;$("meInfo").textContent=""}
 if(cur&&cur.thumbId){$("meThumbImg").src=fileUrl(cur.thumbId);$("meThumbImg").hidden=false}
 openModal("mEdit");setTimeout(function(){$("me-title").focus()},50)}
function pick(f){$("meErr").textContent="";
 if(!f)return;if(TYPES.indexOf(f.type)<0&&!/\.(mp4|mov|m4v|webm)$/i.test(f.name)){$("meErr").textContent="That isn't a supported video. Use MP4, MOV, M4V or WebM.";return}
 if(f.size>MAX){$("meErr").textContent="That video is "+size(f.size)+". The limit is 500 MB: export a smaller version.";return}
 newFile=f;if(prevURL)URL.revokeObjectURL(prevURL);prevURL=URL.createObjectURL(f);
 var pv=$("mePrev");pv.src=prevURL;pv.hidden=false;$("meThumb").hidden=false;$("meThumbImg").hidden=true;thumbBlob=null;
 pv.onloadedmetadata=function(){meta={duration:pv.duration,width:pv.videoWidth,height:pv.videoHeight,size:f.size,fileName:f.name};$("meInfo").textContent=f.name+" · "+dur(pv.duration)+" · "+size(f.size)+" · "+pv.videoWidth+"×"+pv.videoHeight;pv.currentTime=Math.min(1.5,pv.duration/3)};
 pv.onerror=function(){$("meErr").textContent="This video can't be previewed in this browser (it may still upload). Try exporting as MP4 (H.264)."};
 if(!$("me-title").value)$("me-title").value=f.name.replace(/\.[^.]+$/,"").replace(/[-_]+/g," ")}
function grab(){var pv=$("mePrev");return new Promise(function(res){if(!pv.videoWidth)return res(null);var s=Math.min(1,720/Math.max(pv.videoWidth,pv.videoHeight)),c=document.createElement("canvas");c.width=Math.round(pv.videoWidth*s);c.height=Math.round(pv.videoHeight*s);
 try{c.getContext("2d").drawImage(pv,0,0,c.width,c.height);c.toBlob(function(b){res(b)},"image/webp",.84)}catch(e){res(null)}})}
async function up(blob,kind,label){
 var i=await api({action:"file-init",kind:kind,type:blob.type||(kind==="thumb"?"image/webp":"video/mp4"),size:blob.size});
 var P=i.partSize,n=Math.ceil(blob.size/P),bar=$("meProg");bar.hidden=false;
 try{for(var k=0;k<n;k++){var done=Math.min(blob.size,(k)*P);bar.querySelector("i").style.width=Math.round(done/blob.size*100)+"%";bar.querySelector("span").textContent=label+" "+Math.round(done/blob.size*100)+"% ("+size(done)+" of "+size(blob.size)+")";
  var ok=false;for(var a=0;a<3&&!ok;a++){var r=await fetch("/api/admin-media?file="+i.fileId+"&part="+k,{method:"PUT",body:blob.slice(k*P,(k+1)*P)});ok=r.ok;if(r.status===401){location.href="/admin/login.html";return}}
  if(!ok)throw new Error("Upload stopped at part "+(k+1)+" of "+n+". Check your connection and try again.")}
  await api({action:"file-done",fileId:i.fileId});bar.querySelector("i").style.width="100%";bar.querySelector("span").textContent=label+" 100%";return i.fileId}
 catch(e){api({action:"file-cancel",fileId:i.fileId}).catch(function(){});throw e}}
async function save(){var b=$("meSave");$("meErr").textContent="";
 var v={};fields().forEach(function(k){v[k]=$("me-"+k).value});v.platforms=[].slice.call($("me-platforms").querySelectorAll("input:checked")).map(function(c){return c.value});
 if(!v.title.trim()){$("meErr").textContent="Add a title.";return}if(!newFile&&!(cur&&cur.fileId)){$("meErr").textContent="Choose a video to upload.";return}
 b.disabled=true;try{
  if(newFile||!thumbBlob&&!(cur&&cur.thumbId)){thumbBlob=thumbBlob||await grab()}
  if(newFile){v.fileId=await up(newFile,"video","Uploading video");Object.assign(v,meta)}
  if(thumbBlob){v.thumbId=await up(thumbBlob,"thumb","Thumbnail")}
  await api({action:"save",id:cur&&cur.id,video:v});note(cur?"Saved":"Video uploaded and saved");newFile=null;closeAll();loadMedia()}
 catch(e){$("meErr").textContent=e.message}finally{b.disabled=false}}
async function download(v){note("Preparing download…");try{var parts=[],got=0,total=v.size||Infinity;while(got<total){var r=await fetch(fileUrl(v.fileId),{headers:{range:"bytes="+got+"-"}});if(!r.ok)throw new Error("Download failed");var cr=r.headers.get("content-range");if(cr)total=+cr.split("/")[1];var bl=await r.blob();if(!bl.size)break;parts.push(bl);got+=bl.size;if(!cr)break}
 var a=document.createElement("a");a.href=URL.createObjectURL(new Blob(parts,{type:"video/mp4"}));a.download=(v.title||"video").replace(/[^\w -]/g,"").trim()+"."+((v.fileName||"").split(".").pop()||"mp4");document.body.appendChild(a);a.click();a.remove()}catch(e){note(e.message)}}

/* drop zone */
var dz=$("meDrop");["dragenter","dragover"].forEach(function(t){dz.addEventListener(t,function(e){e.preventDefault();dz.classList.add("over")})});["dragleave","drop"].forEach(function(t){dz.addEventListener(t,function(e){e.preventDefault();dz.classList.remove("over")})});
dz.addEventListener("drop",function(e){pick(e.dataTransfer.files[0])});$("meFile").addEventListener("change",function(){pick(this.files[0]);this.value=""});

document.addEventListener("click",async function(e){var t=e.target,b=t.closest("button,[data-mview]");if(!b)return;
 if(t.closest("[data-mclose]")||t.classList.contains("mmodal")){closeAll();return}
 try{
 if(b.id==="mUpload"){edit(null);return}
 if(b.id==="meSave"){save();return}
 if(b.id==="meThumb"){thumbBlob=await grab();if(thumbBlob){$("meThumbImg").src=URL.createObjectURL(thumbBlob);$("meThumbImg").hidden=false;note("Thumbnail set from this frame")}return}
 if(b.dataset.mchip!==undefined){chip=b.dataset.mchip;$("mCat").value=chip;draw();return}
 if(b.dataset.mcopy){var txt=$("cp-"+b.dataset.mcopy).textContent;await navigator.clipboard.writeText(txt);b.textContent="Copied";b.classList.add("copied");setTimeout(function(){b.textContent="Copy";b.classList.remove("copied")},1600);return}
 var id=b.dataset.mview||b.dataset.medit||b.dataset.mdel||b.dataset.mdl||b.dataset.mid;var v=V.find(function(x){return x.id===id});if(!v)return;
 if(b.dataset.mview){view(v);return}
 if(b.dataset.medit){closeAll();edit(v);return}
 if(b.dataset.mdl){download(v);return}
 if(b.dataset.mmark){var o=Object.assign({},v,{status:b.dataset.mmark});await api({action:"save",id:v.id,video:o});note("Marked "+STL[b.dataset.mmark].toLowerCase());closeAll();loadMedia();return}
 if(b.dataset.mdel){if(!confirm('Delete "'+v.title+'" and its video file? This cannot be undone.'))return;await api({action:"delete",id:v.id});note("Deleted");loadMedia();return}
 }catch(err){note(err.message)}});
document.querySelectorAll(".mmodal").forEach(function(m){m.addEventListener("click",function(e){if(e.target===m)closeAll()})});
})();
