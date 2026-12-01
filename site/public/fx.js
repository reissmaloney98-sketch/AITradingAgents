(function(){
var c=document.createElement('canvas');c.id='fx';document.body.prepend(c);
var x=c.getContext('2d'),W,H,P=[],mx=-999,my=-999,DPR=Math.min(devicePixelRatio||1,2);
var reduce=matchMedia('(prefers-reduced-motion:reduce)').matches;
function size(){W=c.width=innerWidth*DPR;H=c.height=innerHeight*DPR;var n=Math.min(90,Math.floor(innerWidth/16));P=[];for(var i=0;i<n;i++)P.push({x:Math.random()*W,y:Math.random()*H,vx:(Math.random()-.5)*.35*DPR,vy:(Math.random()-.5)*.35*DPR,r:(Math.random()*1.4+.6)*DPR})}
size();addEventListener('resize',size);
addEventListener('pointermove',function(e){mx=e.clientX*DPR;my=e.clientY*DPR},{passive:true});
function draw(){x.clearRect(0,0,W,H);var L=140*DPR;
for(var i=0;i<P.length;i++){var p=P[i];if(!reduce){p.x+=p.vx;p.y+=p.vy}if(p.x<0||p.x>W)p.vx*=-1;if(p.y<0||p.y>H)p.vy*=-1;
for(var j=i+1;j<P.length;j++){var q=P[j],dx=p.x-q.x,dy=p.y-q.y,d=Math.sqrt(dx*dx+dy*dy);if(d<L){x.strokeStyle='rgba(39,230,255,'+(0.22*(1-d/L))+')';x.lineWidth=DPR*.7;x.beginPath();x.moveTo(p.x,p.y);x.lineTo(q.x,q.y);x.stroke()}}
var dm=Math.hypot(p.x-mx,p.y-my);if(dm<L*1.3){x.strokeStyle='rgba(139,92,255,'+(0.5*(1-dm/(L*1.3)))+')';x.beginPath();x.moveTo(p.x,p.y);x.lineTo(mx,my);x.stroke()}
x.fillStyle=i%7===0?'rgba(245,194,107,.9)':'rgba(140,240,255,.85)';x.shadowColor=i%7===0?'#f5c26b':'#27e6ff';x.shadowBlur=10*DPR;x.beginPath();x.arc(p.x,p.y,p.r,0,6.283);x.fill();x.shadowBlur=0}
if(!reduce)requestAnimationFrame(draw)}
draw();
var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)e.target.classList.add('in')})},{threshold:.12});
document.querySelectorAll('section .card,section h2,.stat').forEach(function(el){el.classList.add('reveal');io.observe(el)});
})();
