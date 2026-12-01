(function(){"use strict";
var $=function(i){return document.getElementById(i)};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var fmt=function(v){return v?new Intl.DateTimeFormat("en-GB",{dateStyle:"medium",timeStyle:"short"}).format(new Date(v)):"-"};
var money=function(n){return new Intl.NumberFormat("en-GB",{style:"currency",currency:"GBP",maximumFractionDigits:0}).format(n)};
function msg(t){var m=$("msg");m.textContent=t;m.style.display="block";clearTimeout(msg.t);msg.t=setTimeout(function(){m.style.display="none"},2500)}
async function api(url,opt){var r=await fetch(url,opt);if(r.status===401){location.href="/admin/login.html";throw new Error("auth")}var d=await r.json();if(!r.ok)throw new Error(d.error||"Error");return d}
function bars(el,rows){if(!rows||!rows.length){el.innerHTML='<div class="empty">No data yet.</div>';return}var max=rows[0].n||1;el.innerHTML=rows.map(function(r){return'<div class="bar"><span title="'+esc(r.name)+'">'+esc(r.name)+'</span><i><b style="width:'+Math.max(4,Math.round(r.n/max*100))+'%"></b></i><strong>'+r.n+"</strong></div>"}).join("")}
function chart(series){var W=900,H=190,P=22,n=series.length,max=Math.max(5,Math.max.apply(null,series.map(function(s){return Math.max(s.views,s.visitors)})));var bw=(W-P*2)/n;
 var bars=series.map(function(s,i){var h=s.visitors/max*(H-40);return'<rect x="'+(P+i*bw+bw*.15)+'" y="'+(H-24-h)+'" width="'+bw*.7+'" height="'+h+'" rx="3" fill="#27e6ff" opacity=".85"><title>'+s.day+": "+s.visitors+" visitors, "+s.views+" views</title></rect>"}).join("");
 var pts=series.map(function(s,i){return(P+i*bw+bw/2)+","+(H-24-s.views/max*(H-40))}).join(" ");
 $("chart").innerHTML='<line x1="'+P+'" x2="'+(W-P)+'" y1="'+(H-24)+'" y2="'+(H-24)+'" stroke="#1e2a46"/>'+bars+'<polyline points="'+pts+'" fill="none" stroke="#8b5cff" stroke-width="2.5"/><text x="'+P+'" y="'+(H-6)+'" fill="#8a97b8" font-size="11">'+series[0].day+'</text><text x="'+(W-P)+'" y="'+(H-6)+'" fill="#8a97b8" font-size="11" text-anchor="end">'+series[n-1].day+'</text><text x="'+P+'" y="14" fill="#8a97b8" font-size="11">max '+max+"</text>"}
async function loadStats(){var d=await api("/api/admin-stats?days="+$("range").value),s=d.sales,t=d.totals;
 $("kpis").innerHTML=[["c","Live now",t.liveNow],["","Visitors today",t.today],["","Visitors ("+d.days+"d)",t.visitors],["","Page views ("+d.days+"d)",t.views],["go","Waitlist",s.waitlist],["go","Payments to check",s.payNew+s.payVerified],["g","Delivered",s.payDelivered],["g","Revenue (delivered)",money(s.revenueGbp)]].concat(s.byProduct?[["","All-in-One sold",s.byProduct.bundle.count],["","AI Agents sold",s.byProduct.agents.count],["","Signal Copier sold",s.byProduct.copier.count]]:[]).map(function(k){return'<div class="kpi '+k[0]+'"><small>'+k[1]+"</small><b>"+k[2]+"</b></div>"}).join("");
 chart(d.series);var f=d.funnel;$("funnel").innerHTML=[["Visited",f.visited],["Saw pricing",f.pricing],["Opened checkout",f.checkout],["Confirmed payment",f.paymentsConfirmed]].map(function(x){return"<div><b>"+x[1]+"</b><small>"+x[0]+"</small></div>"}).join("");
 bars($("pages"),d.pages);bars($("refs"),d.referrers);bars($("countries"),d.countries);bars($("devices"),d.devices)}
function txLink(tx){tx=String(tx||"");return/^[1-9A-HJ-NP-Za-km-z]{80,90}$/.test(tx)?'<a href="https://solscan.io/tx/'+esc(tx)+'" target="_blank" rel="noopener noreferrer">View on Solscan</a>':'<span class="muted">not a Solana signature, check manually</span>'}
var cache={payment:[],waitlist:[]};
function payRow(r){var k=esc(r.key);
 var h='<tr><td>'+fmt(r.createdAt)+'</td>';
 h+='<td>'+esc(r.email)+'<br><span class="muted" style="font-size:11px">'+(r.agreedTerms?'agreed terms':'')+(r.waivedCancel?' / waived 14-day cancel':'')+'</span></td>';
 h+='<td><b>'+esc(r.productName||'All-in-One')+'</b>'+(r.priceGbp!=null?' · £'+esc(r.priceGbp):'')+'<br><span class="muted" style="font-size:11px">'+esc(r.plan)+'</span><br><span class="muted" style="font-size:11px">'+esc(r.coin)+(r.amountUsd?' · expect '+esc(r.amountUsd)+' USDT':'')+'</span><br><span class="badge">'+esc(r.src||'unknown')+'</span>'+(r.ref?' <span class="muted" style="font-size:11px">partner: '+esc(r.ref)+'</span>':'')+'</td>';
 h+='<td class="mono">'+esc(r.txid)+(r.duplicate?' <span class="badge rejected">duplicate</span>':'')+'<br>'+txLink(r.txid)+'</td>';
 h+='<td><span class="badge '+esc(r.status)+'">'+esc(r.status)+'</span>'+(r.note?'<br><span class="muted" style="font-size:11px">'+esc(r.note)+'</span>':'')+'</td>';
 h+='<td><button class="sm" data-k="'+k+'" data-s="verified">Verified</button><button class="sm" data-k="'+k+'" data-s="delivered">Delivered</button><button class="sm bad" data-k="'+k+'" data-s="rejected">Reject</button><button class="sm" data-k="'+k+'" data-note="1">Note</button><button class="sm bad" data-k="'+k+'" data-del="1">Delete</button></td></tr>';
 return h}
var INTEREST_LABEL={buy:"Buying",questions:"General questions",partner:"Partnering (commission)"};
function wlRow(r){
 var interest=INTEREST_LABEL[r.interest]||esc(r.interest||'-');
 return '<tr><td>'+fmt(r.createdAt)+'</td><td>'+esc(r.name||'-')+'</td><td>'+esc(r.email)+'</td><td>'+interest+'</td><td>'+esc(r.broker||'-')+'</td><td>'+esc(r.account||'-')+'</td><td>'+esc(r.experience||'-')+'</td><td style="max-width:220px;white-space:normal">'+esc(r.message||'-')+'</td><td>'+(r.contactConsent?'<span class="badge verified">Yes</span>':'<span class="muted">No</span>')+'</td><td><button class="sm bad" data-k="'+esc(r.key)+'" data-del="1">Delete</button></td></tr>'}
function renderDelivery(rows){
 var el=$("deliverList");if(!el)return;
 var live=rows.filter(function(r){return r.status!=="rejected"});
 if(!live.length){el.innerHTML='<div class="empty">No paid orders yet.</div>';return}
 var out=live.filter(function(r){return !r.emailSentAt}), done=live.filter(function(r){return !!r.emailSentAt});
 el.innerHTML='<p class="muted" style="font-size:13px"><b>'+out.length+'</b> outstanding &nbsp;·&nbsp; <b>'+done.length+'</b> sent</p>'+
  out.concat(done).map(function(r){
   var ready=r.status==="verified"||r.status==="delivered";
   var action=r.emailSentAt?'<span class="badge verified">Sent '+esc(fmt(r.emailSentAt))+'</span>':'<button class="sm" data-deliver="'+esc(r.key)+'"'+(ready?'':' disabled title="Tick Verified first"')+'>Send software email</button>';
   return '<div class="row" style="justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid rgba(120,140,255,.12);flex-wrap:wrap"><span>'+(r.emailSentAt?'&#9745;':'&#9744;')+' '+esc(r.email)+' <span class="muted" style="font-size:12px">'+esc(r.productName||'All-in-One')+' · '+esc(r.status)+'</span></span>'+action+'</div>'
  }).join("")}
async function loadRecords(type){var d=await api("/api/admin-records?type="+type);cache[type]=d.records;
 if(type==="payment"){$("payBody").innerHTML=d.records.length?d.records.map(payRow).join(""):'<tr><td colspan="6" class="empty">No payment confirmations yet.</td></tr>';renderDelivery(d.records)}
 else{$("wlCount").textContent=d.records.length+" people on the waitlist";$("wlBody").innerHTML=d.records.length?d.records.map(wlRow).join(""):'<tr><td colspan="10" class="empty">Nobody yet.</td></tr>'}}

var gbp=function(n){return "£"+Number(n||0).toFixed(2)};
async function loadPartners(){var d=await api("/api/admin-partners");
 $("ptCount").textContent=d.applications.filter(function(a){return a.status==="new"}).length+" new applications, "+d.partners.length+" partners";
 $("apBody").innerHTML=d.applications.length?d.applications.map(function(a){var n=a.status==="new";
  var ac="<td>"+(n?'<button data-pa="approve" data-k="'+esc(a.key)+'">Approve</button> <button class="ghost" data-pa="reject" data-k="'+esc(a.key)+'">Reject</button>':"")+"</td>";
  return"<tr>"+ac+"<td>"+fmt(a.createdAt)+"</td><td>"+esc(a.name)+"</td><td>"+esc(a.email)+"</td><td>"+esc(a.platform)+"</td><td>"+esc(a.profile)+"</td><td>"+esc(a.audience)+"</td><td>"+esc(a.niche)+"</td><td>"+esc(a.experience)+"</td><td>"+esc(a.type)+"</td><td>"+esc(a.country)+"</td><td style='white-space:normal;min-width:220px'>"+esc(a.pitch)+"</td><td>"+esc(a.status)+(a.ref?" ("+esc(a.ref)+")":"")+"</td></tr>"}).join(""):'<tr><td colspan="13" class="empty">No applications yet.</td></tr>';
 $("ptBody").innerHTML=d.partners.length?d.partners.map(function(p){var f=(p.flags&&p.flags.length)?p.flags.length+" flagged":"";
  var ac="<td>"+'<button data-pa="payout" data-r="'+esc(p.ref)+'" data-due="'+p.due+'">Pay</button> '
  +'<button class="ghost" data-pa="rate" data-r="'+esc(p.ref)+'" data-v="'+(p.customPct||"")+'">Set rate</button> '
  +'<button class="ghost" data-pa="trusted" data-r="'+esc(p.ref)+'" data-v="'+(p.trusted?"0":"1")+'">'+(p.trusted?"Remove fast pay":"Fast pay")+"</button> "
  +'<button class="ghost" data-pa="'+(p.status==="active"?"suspend":"activate")+'" data-r="'+esc(p.ref)+'">'+(p.status==="active"?"Suspend":"Activate")+"</button> "
  +'<button class="ghost" data-pa="resetpw" data-r="'+esc(p.ref)+'">Reset password</button></td>';
  return"<tr>"+ac+"<td>"+esc(p.name)+"<br><small>"+esc(p.email)+"</small></td><td>"+esc(p.ref)+"</td><td>"+esc(p.status)+(p.trusted?" / fast pay":"")+"</td><td>"+p.clicks+"</td><td>"+p.sales+"</td><td>"+p.pct+"%"+(p.customPct?" <small>(custom)</small>":"")+"</td><td>"+gbp(p.earned)+"</td><td>"+gbp(p.paid)+"</td><td>"+gbp(p.due)+"</td><td>"+esc(f)+"</td></tr>"}).join(""):'<tr><td colspan="11" class="empty">No partners yet.</td></tr>'}
async function partnerAct(b){var a=b.dataset.pa,body={action:a};
 if(a==="approve"||a==="reject"){body.key=b.dataset.k;if(a==="approve"){var rc=prompt("Link code for this partner (letters, numbers, dashes). Leave empty to use their name:","");if(rc===null)return;if(rc)body.ref=rc}else if(!confirm("Reject this application?"))return}
 else{body.ref=b.dataset.r;
  if(a==="payout"){var am=prompt("Amount paid in GBP (due now: "+gbp(b.dataset.due)+"):",b.dataset.due);if(am===null)return;var tx=prompt("USDT transaction ID:","");if(tx===null)return;body.amountGbp=Number(am);body.txid=tx;if(!(body.amountGbp>0)){msg("Enter a valid amount");return}}
  if(a==="trusted")body.value=b.dataset.v==="1";
  if(a==="rate"){var v=prompt("Custom commission % for this partner (e.g. 50). Leave empty to go back to the standard 20/35/50 tiers.",b.dataset.v||"");if(v===null)return;body.value=v;}
  if(a==="resetpw"&&!confirm("Reset this partner's password and email them a new one?"))return;
  if(a==="suspend"&&!confirm("Suspend this partner? Their link stops tracking."))return}
 var r=await api("/api/admin-partners",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 if(r.tempPassword)alert((a==="approve"?"Partner approved.":"Password reset.")+"\nLink code: "+(r.ref||body.ref)+"\nTemporary password: "+r.tempPassword+"\nEmailed: "+(r.emailed?"yes":"NO - send it to them yourself")+"\n\nCopy it now, it is not shown again.");
 else msg("Done");
 loadPartners()}
document.addEventListener("click",async function(e){var b=e.target.closest("button");if(!b)return;
 try{
 if(b.dataset.t){document.querySelectorAll("nav.tabs button").forEach(function(x){x.classList.toggle("on",x===b)});["overview","sales","waitlist","partners","results","media"].forEach(function(t){$("t-"+t).hidden=t!==b.dataset.t});var dd=document.querySelector(".dd");if(dd){dd.classList.remove("open");dd.querySelector(".ddb").classList.toggle("on",b.dataset.t==="results"||b.dataset.t==="media")}if(b.dataset.t==="results"&&window.loadResults)loadResults();if(b.dataset.t==="media"&&window.loadMedia)loadMedia();if(b.dataset.t==="sales")loadRecords("payment");if(b.dataset.t==="waitlist")loadRecords("waitlist");if(b.dataset.t==="partners")loadPartners();return}
 if(b.dataset.pa){await partnerAct(b);return}
 if(b.dataset.deliver){if(!confirm("Email the software and manual to this buyer now? This can only be done once per order."))return;b.disabled=true;await api("/api/admin-deliver",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:b.dataset.deliver})});msg("Software email sent");loadRecords("payment");return}
 if(b.dataset.s){await api("/api/admin-records",{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:b.dataset.k,status:b.dataset.s})});msg("Marked "+b.dataset.s);loadRecords("payment");return}
 if(b.dataset.note){var n=prompt("Note for this payment (for example: checked in wallet, sent download):");if(n===null)return;await api("/api/admin-records",{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:b.dataset.k,note:n})});loadRecords("payment");return}
 if(b.dataset.del){if(!confirm("Delete this record permanently?"))return;await api("/api/admin-records",{method:"DELETE",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:b.dataset.k})});msg("Deleted");loadRecords(b.closest("#payBody")?"payment":"waitlist");return}
 if(b.dataset.csv){var t=b.dataset.csv,rows=cache[t];if(!rows.length){msg("Nothing to export");return}var cols=t==="payment"?["createdAt","email","productName","priceGbp","plan","promo","amountUsd","src","ref","coin","txid","status","note"]:["createdAt","name","email","interest","broker","account","experience","message","contactConsent","src"];var q=function(v){v=String(v==null?"":v);if(/^[=+\-@]/.test(v))v="'"+v;return'"'+v.replace(/"/g,'""')+'"'};var csv=[cols.join(",")].concat(rows.map(function(r){return cols.map(function(c){return q(r[c])}).join(",")})).join("\n");var a=document.createElement("a");a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));a.download=t+"-"+new Date().toISOString().slice(0,10)+".csv";a.click();return}
 if(b.id==="refresh"){loadStats();return}
 if(b.id==="logout"){await fetch("/api/admin-logout",{method:"POST"});location.href="/admin/login.html"}
 }catch(err){if(err.message!=="auth")msg(err.message)}});
$("range").addEventListener("change",loadStats);
loadStats().catch(function(){});setInterval(function(){loadStats().catch(function(){})},30000);
})();
