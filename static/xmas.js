/* כריסמס: שרשרת אורות מתחת לתפריט ושלג מאחורי התוכן. השרת טוען את הקובץ רק מ-1 בדצמבר עד 6 בינואר (xmas_on) */
(()=>{const H=document.documentElement,B=document.body,nav=document.querySelector('.nav'),bs=document.querySelectorAll('[data-mv]');
let on=!matchMedia('(prefers-reduced-motion:reduce)').matches;try{const s=localStorage.getItem('mv');if(s)on=s=='1'}catch(e){}
const box=document.createElement('div');box.className='xl';box.setAttribute('aria-hidden','true');(nav||B).appendChild(box);
const COL=['#F2555A','#FFC857','#8FE8C8','#6FA8FF'];let lw=0;
const lights=()=>{const w=box.clientWidth;if(!w||w==lw)return;lw=w;const n=Math.max(2,Math.round(w/210)),s=w/n;let d='M0 2',b='',k=0;
for(let i=0;i<n;i++){const x=i*s,sag=i%2?20:27;d+=`Q${x+s/2} ${2+sag*2} ${x+s} 2`;
for(const t of [.14,.38,.62,.86]){const X=x+s*t,Y=2+4*sag*t*(1-t),a=Math.atan(4*sag*(1-2*t)/s)*57.3,c=COL[k%4];
b+=`<g transform="translate(${X.toFixed(1)} ${Y.toFixed(1)}) rotate(${(a*.6).toFixed(1)})"><g class="xb" style="color:${c};animation-delay:-${(k*.83%4).toFixed(2)}s"><circle cy="10" r="11" opacity=".2"/><path d="M0 4C4 6 4.600 10 0 16C-4.600 10-4 6 0 4Z"/></g><path class="xc" d="M-2 0h4v4.500h-4z"/></g>`;k++}}
box.innerHTML=`<svg width="${w}" height="52" viewBox="0 0 ${w} 52"><path class="xw" d="${d}"/>${b}</svg>`};
new ResizeObserver(lights).observe(box);lights();
const c=document.createElement('canvas');c.id='snow';c.setAttribute('aria-hidden','true');const tp=document.getElementById('topo');tp?tp.after(c):B.prepend(c);
const g=c.getContext('2d');let W=0,h=0,f=[],id=0,last=0,T=0;
const draw=()=>{g.clearRect(0,0,W,h);g.fillStyle=H.dataset.theme=='light'?'#9CCABD':'#F2FBF7';for(const p of f){g.globalAlpha=p.a;g.beginPath();g.arc(p.x+Math.sin(T*p.s+p.o)*9,p.y,p.r,0,6.3);g.fill()}},
size=()=>{const d=Math.min(devicePixelRatio||1,2);W=c.clientWidth;h=c.clientHeight;c.width=W*d;c.height=h*d;g.setTransform(d,0,0,d,0,0);
const n=Math.min(150,Math.round(W*h/6000));while(f.length<n){const z=Math.random();f.push({x:Math.random()*W,y:Math.random()*h,r:1+z*z*2.600,a:.35+z*.5,v:14+z*30,s:.4+Math.random()*.6,o:Math.random()*6})}f.length=n;for(const p of f)if(p.x>W)p.x=Math.random()*W;draw()},
tick=t=>{id=requestAnimationFrame(tick);if(t-last<31)return;const e=Math.min(t-last,60)/1000;last=t;T+=e;for(const p of f){p.y+=p.v*e;p.x-=p.v*e*.18;if(p.y>h+4){p.y=-4;p.x=Math.random()*W*1.1}if(p.x<-12)p.x=W+8}draw()},
set=()=>{cancelAnimationFrame(id);H.classList.toggle('still',!on);bs.forEach(b=>{b.hidden=false;b.setAttribute('aria-pressed',!on)});if(on){last=performance.now();id=requestAnimationFrame(tick)}};
new ResizeObserver(size).observe(c);size();bs.forEach(b=>b.addEventListener('click',()=>{on=!on;try{localStorage.setItem('mv',on?'1':'0')}catch(e){}set()}));
new MutationObserver(draw).observe(H,{attributes:true,attributeFilter:['data-theme']});set()})()