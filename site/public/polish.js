/* Sticky call-to-action on phones. Purely additive: links to an existing section and hides itself when that section is on screen. */
(function(){
var cfg=location.pathname.match(/partners/)?{t:'#apply',l:'Join the Creator Programme'}:(location.pathname==='/'||/index\.html$/.test(location.pathname))?{t:'#packages',l:'Get started, from £79'}:null;
if(!cfg)return;var target=document.querySelector(cfg.t);if(!target)return;
var b=document.createElement('div');b.id='stk';b.innerHTML='<a class="btn" href="'+cfg.t+'">'+cfg.l+'</a>';document.body.appendChild(b);document.body.classList.add('has-stk');
var hero=document.querySelector('.hero,.hero2');var heroGone=false,targetOn=false;
function upd(){b.classList.toggle('on',heroGone&&!targetOn)}
if('IntersectionObserver' in window){
 if(hero)new IntersectionObserver(function(e){heroGone=!e[0].isIntersecting&&e[0].boundingClientRect.top<0;upd()}).observe(hero);else heroGone=true;
 new IntersectionObserver(function(e){targetOn=e[0].isIntersecting;upd()}).observe(target);
}
})();
