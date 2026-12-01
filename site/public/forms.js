/* Sends form submissions to our own private store; falls back to the normal Netlify form if that fails. */
(function(){document.querySelectorAll('form[data-netlify]').forEach(function(f){f.addEventListener('submit',function(ev){
 if(f.__fallback)return;ev.preventDefault();var d={};new FormData(f).forEach(function(v,k){d[k]=v});d.form=d["form-name"]||f.getAttribute("name");
 d.agree_terms=!!(f.querySelector('[name=agree_terms]')||{}).checked;d.waive_cancel=!!(f.querySelector('[name=waive_cancel]')||{}).checked;
 var btn=f.querySelector('button[type=submit]');if(btn)btn.disabled=true;
 fetch('/api/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)}).then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j}})}).then(function(x){
  if(x.ok){location.href='/thanks.html';return}
  if(x.j&&x.j.error&&/valid|transaction|many|code/i.test(x.j.error)){alert(x.j.error);if(btn)btn.disabled=false;return}
  f.__fallback=true;f.submit();
 }).catch(function(){f.__fallback=true;f.submit()});
});});})();
