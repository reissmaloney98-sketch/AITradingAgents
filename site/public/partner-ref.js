/* Partner links: remembers ?ref=<code> for 30 days, counts the click, and attaches the code to checkout forms. No cookies, no IP stored. */
(function(){try{var K="aita_ref",now=Date.now(),q=(new URLSearchParams(location.search).get("ref")||"").toLowerCase();
if(/^[a-z0-9][a-z0-9-]{2,23}$/.test(q)){localStorage.setItem(K,JSON.stringify({ref:q,exp:now+30*864e5}));
 if(navigator.doNotTrack!=="1")fetch("/api/pt",{method:"POST",body:JSON.stringify({ref:q}),keepalive:true})}
var s=JSON.parse(localStorage.getItem(K)||"null");
if(s&&s.exp>now){document.querySelectorAll("form").forEach(function(f){if(f.querySelector("[name=ref]"))return;var i=document.createElement("input");i.type="hidden";i.name="ref";i.value=s.ref;f.appendChild(i)})}
}catch(e){}})();

/* Where visitors came from (tiktok, instagram, ...): ?src= link tag or the referring site. Kept 30 days, attached to forms. No cookies. */
(function(){try{var K="aita_src",now=Date.now(),u=new URLSearchParams(location.search),q=(u.get("src")||u.get("utm_source")||"").toLowerCase().replace(/[^a-z0-9._-]/g,"").slice(0,30),s="";
if(q)s=q;else{var h="";try{h=new URL(document.referrer).hostname.replace(/^www\./,"")}catch(e){}
 if(h&&!/aitradingagents\.dev$/.test(h)){var M=[[/tiktok/,"tiktok"],[/instagram/,"instagram"],[/facebook|fb\.com/,"facebook"],[/youtube|youtu\.be/,"youtube"],[/(^|\.)t\.co$|twitter|(^|\.)x\.com$/,"x"],[/t\.me|telegram/,"telegram"],[/google\./,"google"],[/bing\./,"bing"],[/reddit/,"reddit"]];s=h.slice(0,30);for(var i=0;i<M.length;i++)if(M[i][0].test(h)){s=M[i][1];break}}}
if(s)localStorage.setItem(K,JSON.stringify({src:s,exp:now+30*864e5}));
var v=JSON.parse(localStorage.getItem(K)||"null");var src=v&&v.exp>now?v.src:"direct";
document.querySelectorAll("form").forEach(function(f){if(f.querySelector("[name=src]"))return;var i=document.createElement("input");i.type="hidden";i.name="src";i.value=src;f.appendChild(i)})
}catch(e){}})();
