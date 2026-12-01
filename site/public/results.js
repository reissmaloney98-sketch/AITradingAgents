/* Trading Results page. Reads /api/results (published entries only) and renders. Figures are shown exactly as recorded; totals use trade entries only. */
(function(){
var $=function(id){return document.getElementById(id)};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
function dt(s,withTime){var d=new Date(s);if(isNaN(d))return"";var t=d.getUTCDate()+" "+MON[d.getUTCMonth()]+" "+d.getUTCFullYear();return withTime?t+", "+String(d.getUTCHours()).padStart(2,"0")+":"+String(d.getUTCMinutes()).padStart(2,"0"):t}
function money(n){if(n==null)return"–";var s=Math.abs(n).toLocaleString("en-GB",{minimumFractionDigits:2,maximumFractionDigits:2});return(n>0?"+£":n<0?"−£":"£")+s}
function cls(n){return n>0?"up":n<0?"dn":""}
function px(n){if(n==null)return"–";var d=(String(n).split(".")[1]||"").length;return Number(n).toFixed(Math.max(2,Math.min(d,5)))}
function acct(a){return a==="live"?'<span class="chip live">Live account</span>':'<span class="chip demo">Demo account</span>'}
var CAT={mt5:"MT5 results",win:"Profitable trades",loss:"Losing trades",agent:"Agent activity",dashboard:"Dashboard",account:"Account performance"};
var E=[],LIVE=false;
document.getElementById("y").textContent=new Date().getFullYear();

/* lightbox */
var lb=$("lb");lb.addEventListener("click",function(){lb.classList.remove("on")});
document.addEventListener("keydown",function(e){if(e.key==="Escape")lb.classList.remove("on")});
function zoom(src,cap){lb.querySelector("img").src=src;lb.querySelector("img").alt=cap||"Screenshot";lb.querySelector("p").textContent=cap||"";lb.classList.add("on")}
document.addEventListener("click",function(e){var t=e.target.closest("[data-zoom]");if(t){e.preventDefault();zoom(t.dataset.zoom,t.dataset.cap)}});

function featured(){
 var f=E.find(function(e){return e.featured})||E.find(function(e){return e.kind==="summary"});
 if(!f){$("feat").innerHTML='<div class="l"><p class="empty">No results published yet.</p></div>';return}
 var img=f.images&&f.images[0];
 $("feat").innerHTML='<div class="l"><div style="display:flex;gap:8px;flex-wrap:wrap">'+acct(f.account)+(f.status?'<span class="chip ok">'+esc(f.status)+'</span>':"")+'</div>'+
  '<h1>'+esc(f.title).toUpperCase().replace(/\.?$/,".")+'</h1>'+
  (f.pnl!=null?'<div class="big '+cls(f.pnl)+'">'+money(f.pnl)+'</div><div class="lab">'+(f.kind==="summary"&&/day\s*1/i.test(f.title)?"Day 1 profit":"Recorded result")+'</div>':"")+
  '<div class="kv"><div><span class="lab">Instrument</span><b>'+(f.instrument==="XAUUSD"?"Gold (XAUUSD)":esc(f.instrument||"–"))+'</b></div><div><span class="lab">Environment</span><b>MT5 '+(f.account==="live"?"Live":"Demo")+'</b></div><div><span class="lab">System</span><b>'+esc(f.agent||"AI Trading Agents")+'</b></div><div><span class="lab">Date</span><b>'+dt(f.date)+'</b></div></div>'+
  '<p style="color:#c6cdec;margin:0 0 12px">'+esc(f.caption)+'</p>'+
  '<div class="disc">'+(f.account==="live"?"Live account result from our own account.":"Demo account result, virtual money.")+' Not customer earnings, not a guarantee of future performance. Trading involves risk.</div></div>'+
  (img?'<figure class="r" style="margin:0"><div><img src="'+esc(img)+'" alt="MT5 history screenshot for this result" data-zoom="'+esc(img)+'" data-cap="'+esc(f.title)+'" loading="eager"><figcaption>Evidence: MT5 history screenshot. Tap to enlarge.</figcaption></div></figure>':"");
}

function trades(){
 var t=E.filter(function(e){return e.kind==="trade"}).slice(0,12);
 $("trades").innerHTML=t.length?t.map(function(e){
  return'<article class="panel tc"><div class="top"><span class="sym">'+esc(e.instrument)+'</span>'+(e.side?'<span class="side '+e.side+'">'+e.side+(e.volume!=null?" "+e.volume:"")+'</span>':"")+'</div>'+
  '<div class="pnl '+cls(e.pnl)+'">'+money(e.pnl)+'</div>'+
  '<div class="px">'+px(e.entry)+' → '+px(e.exit)+'</div>'+
  '<div class="ag">'+esc(e.agent||"Agent not recorded")+' · '+dt(e.date,true)+' (MT5 time)</div>'+
  '<div class="meta">'+acct(e.account)+'<span class="chip">'+esc(e.status||"Closed")+'</span></div>'+
  (e.images&&e.images[0]?'<img class="ev" src="'+esc(e.images[0])+'" alt="Evidence screenshot" data-zoom="'+esc(e.images[0])+'" data-cap="'+esc(e.title)+'" loading="lazy">':"")+'</article>'}).join(""):'<div class="panel empty">No trades published yet.</div>';
}

function opts(id,vals,label){var s=$(id),cur=s.value;s.innerHTML='<option value="">'+label+'</option>'+vals.map(function(v){return'<option>'+esc(v)+'</option>'}).join("");s.value=cur}
function wk(d){var x=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth(),d.getUTCDate()));var day=(x.getUTCDay()+6)%7;x.setUTCDate(x.getUTCDate()-day);return x}
function history(){
 var T=E.filter(function(e){return e.kind==="trade"});
 var g=$("f-group").value,sy=$("f-sym").value,ag=$("f-agent").value,ac=$("f-acct").value;
 var R=T.filter(function(e){return(!sy||e.instrument===sy)&&(!ag||e.agent===ag)&&(!ac||e.account===ac)});
 var net=R.reduce(function(a,e){return a+(e.pnl||0)},0);
 var best=R.length?Math.max.apply(null,R.map(function(e){return e.pnl||0})):null,worst=R.length?Math.min.apply(null,R.map(function(e){return e.pnl||0})):null;
 $("stats").innerHTML='<div class="panel"><span class="lab">Net result</span><b class="'+cls(net)+'">'+(R.length?money(Math.round(net*100)/100):"–")+'</b></div><div class="panel"><span class="lab">Closed trades</span><b>'+R.length+'</b></div><div class="panel"><span class="lab">Best trade</span><b class="'+cls(best)+'">'+money(best)+'</b></div><div class="panel"><span class="lab">Worst trade</span><b class="'+cls(worst)+'">'+money(worst)+'</b></div>';
 if(g==="trade"){
  $("hhead").innerHTML="<tr><th>Date (MT5)</th><th>Instrument</th><th>Side</th><th>Entry → exit</th><th>Agent</th><th>Account</th><th>Result</th></tr>";
  $("hbody").innerHTML=R.length?R.map(function(e){return"<tr><td>"+dt(e.date,true)+"</td><td><b>"+esc(e.instrument)+"</b></td><td>"+esc(e.side)+(e.volume!=null?" "+e.volume:"")+"</td><td class=mono>"+px(e.entry)+" → "+px(e.exit)+"</td><td>"+esc(e.agent)+"</td><td>"+acct(e.account)+'</td><td class="mono '+cls(e.pnl)+'"><b>'+money(e.pnl)+"</b></td></tr>"}).join(""):'<tr><td colspan=7 class="empty">No trades match these filters.</td></tr>';
  return}
 var G={};R.forEach(function(e){var d=new Date(e.date),k,l;
  if(g==="day"){k=d.toISOString().slice(0,10);l=dt(e.date)}else if(g==="week"){var w=wk(d);k=w.toISOString().slice(0,10);l="Week of "+dt(w.toISOString())}else{k=d.toISOString().slice(0,7);l=MON[d.getUTCMonth()]+" "+d.getUTCFullYear()}
  (G[k]=G[k]||{l:l,n:0,p:0,w:0,lo:0,acc:{}});G[k].n++;G[k].p+=e.pnl||0;if((e.pnl||0)>=0)G[k].w++;else G[k].lo++;G[k].acc[e.account]=1});
 var K=Object.keys(G).sort().reverse();
 $("hhead").innerHTML="<tr><th>"+(g==="day"?"Day":g==="week"?"Week":"Month")+"</th><th>Trades</th><th>Closed in profit</th><th>Closed at a loss</th><th>Account</th><th>Net result</th></tr>";
 $("hbody").innerHTML=K.length?K.map(function(k){var x=G[k];return"<tr><td><b>"+x.l+"</b></td><td>"+x.n+"</td><td>"+x.w+"</td><td>"+x.lo+"</td><td>"+Object.keys(x.acc).map(acct).join(" ")+'</td><td class="mono '+cls(x.p)+'"><b>'+money(Math.round(x.p*100)/100)+"</b></td></tr>"}).join(""):'<tr><td colspan=6 class="empty">No trades match these filters.</td></tr>';
}

var cat="";
function gallery(){
 var S=E.filter(function(e){return(e.kind==="screenshot"||(e.kind!=="video"&&e.kind!=="trade"&&e.images&&e.images.length))});
 var seen={};S=S.filter(function(e){var k=e.images[0];if(seen[k]&&e.kind!=="screenshot")return false;seen[k]=1;return true});
 var used=Object.keys(CAT).filter(function(c){return S.some(function(e){return e.category===c})});
 $("cats").innerHTML='<button data-c="" class="'+(cat?"":"on")+'">All</button>'+used.map(function(c){return'<button data-c="'+c+'" class="'+(cat===c?"on":"")+'">'+CAT[c]+"</button>"}).join("");
 var V=S.filter(function(e){return!cat||e.category===cat});
 $("gal").innerHTML=V.length?V.map(function(e){var im=e.images[0];return'<figure class="panel gi" style="margin:0" data-zoom="'+esc(im)+'" data-cap="'+esc(e.title+(e.caption?": "+e.caption:""))+'"><img src="'+esc(im)+'" alt="'+esc(e.title)+'" loading="lazy"><figcaption class="c"><b>'+esc(e.title)+'</b><span>'+dt(e.date)+" · "+(e.account==="live"?"Live":"Demo")+(e.caption?" · "+esc(e.caption):"")+"</span></figcaption></figure>"}).join(""):'<div class="panel empty">No screenshots in this category yet.</div>';
}
$("cats").addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;cat=b.dataset.c;gallery()});

function videos(){
 var V=E.filter(function(e){return e.kind==="video"&&e.video});
 $("vids").innerHTML=V.length?V.map(function(e){return'<article class="panel vi"><video controls playsinline preload="none"'+(e.poster?' poster="'+esc(e.poster)+'"':"")+' aria-label="'+esc(e.title)+'"><source src="'+esc(e.video)+'"></video><div class="c"><b>'+esc(e.title)+'</b><span>'+dt(e.date)+(e.caption?" · "+esc(e.caption):"")+"</span></div></article>"}).join(""):'<div class="panel empty">Video updates are on the way.</div>';
}

function live(){
 if(!LIVE)return;
 var L=E.filter(function(e){return e.account==="live"&&e.kind==="trade"});
 var net=L.reduce(function(a,e){return a+(e.pnl||0)},0);
 $("livebox").innerHTML='<span class="badge" style="color:#9ff0c8;border-color:rgba(61,220,151,.5);background:rgba(61,220,151,.1)"><i style="background:#3ddc97;box-shadow:0 0 12px #3ddc97"></i>LIVE ACCOUNT</span><h2>Live trading results</h2><p class="sub" style="margin:0 auto">Verified results from a live, real-money account, published from the MT5 trade history.</p>'+
  '<div class="stats" style="margin-top:20px;text-align:left"><div class="panel"><span class="lab">Live net result</span><b class="'+cls(net)+'">'+(L.length?money(Math.round(net*100)/100):"–")+'</b></div><div class="panel"><span class="lab">Live closed trades</span><b>'+L.length+'</b></div><div class="panel"><span class="lab">Latest</span><b style="font-size:16px">'+(L[0]?dt(L[0].date,true):"–")+'</b></div><div class="panel"><span class="lab">Account</span><b style="font-size:16px">Live · real money</b></div></div>'+
  '<p style="color:var(--mut);font-size:13px">Use the Account filter above to see only live trades.</p>';
}

function all(){featured();trades();
 opts("f-sym",Array.from(new Set(E.filter(function(e){return e.kind==="trade"}).map(function(e){return e.instrument}))).sort(),"All instruments");
 opts("f-agent",Array.from(new Set(E.filter(function(e){return e.kind==="trade"}).map(function(e){return e.agent}).filter(Boolean))).sort(),"All agents");
 history();gallery();videos();live()}
["f-group","f-sym","f-agent","f-acct"].forEach(function(id){$(id).addEventListener("change",history)});
fetch("/api/results").then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){E=d.entries||[];LIVE=!!d.liveActive;all();if(location.hash){var t=document.querySelector(location.hash);t&&t.scrollIntoView()}}).catch(function(){$("feat").innerHTML='<div class="l"><p class="empty">Results could not load just now. Please refresh.</p></div>'});
})();
