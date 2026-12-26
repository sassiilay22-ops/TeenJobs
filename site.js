/* הקוד המשותף לכל הדפים. נשלח פעם אחת ונשמר בדפדפן (הכתובת משתנה כשהתוכן משתנה). קוד של דף אחד יושב בתבנית של אותו דף */
window.TJ=1;const $=s=>document.querySelector(s);

const tc=()=>{$('#tc').content=getComputedStyle(document.body).backgroundColor};tc();
const thl=()=>{const b=$('#thm'),k=document.documentElement.dataset.theme==='dark',en=document.documentElement.lang=='en',t=k?(en?'Switch to light mode':'מעבר למצב בהיר'):(en?'Switch to dark mode':'מעבר למצב כהה');b.setAttribute('aria-label',t);b.dataset.tip=t};thl();
$('#thm').onclick=()=>{const d=document.documentElement,n=d.dataset.theme==='dark'?'light':'dark';d.classList.add('nt');d.dataset.theme=n;tc();thl();requestAnimationFrame(()=>requestAnimationFrame(()=>d.classList.remove('nt')));try{localStorage.setItem('th',n)}catch(e){}};
$('#bg').onclick=()=>{const o=$('#lk').classList.toggle('open');$('#bg').setAttribute('aria-expanded',o)};
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;if($('#lk').classList.contains('open')){$('#lk').classList.remove('open');$('#bg').setAttribute('aria-expanded','false');$('#bg').focus()}const u=$('.user.open');if(u){u.classList.remove('open');const b=u.querySelector('.ubtn');b.setAttribute('aria-expanded','false');b.focus()}});
let lid=0;document.querySelectorAll('label:not([for])').forEach(l=>{if(l.querySelector('input,select,textarea'))return;let c=null;for(let n=l.nextElementSibling;n&&!c;n=n.nextElementSibling){if(n.tagName==='LABEL')break;c=n.matches('input:not([type=hidden]),select,textarea')?n:n.querySelector('input:not([type=hidden]),select,textarea')}if(c&&/^(checkbox|radio)$/.test(c.type)){l.id=l.id||'lb'+(++lid);const g=l.nextElementSibling;if(!g.hasAttribute('aria-label')){g.setAttribute('role','group');g.setAttribute('aria-labelledby',l.id)}}else if(c){if(!c.id)c.id='fld'+(++lid);l.htmlFor=c.id}});
document.addEventListener('click',e=>{const u=$('.user');if(u&&!u.contains(e.target))u.classList.remove('open')});
/* 11.3: כל הלחיצות מטופלות כאן ולא בתוך ה-HTML, כדי שמדיניות האבטחה (CSP) תוכל לחסום כל קוד שלא אנחנו כתבנו */
document.addEventListener('click',e=>{const t=e.target.closest('[data-confirm],[data-rm],[data-open],[data-print],[data-pwt],[data-addhidden],[data-menu]');if(!t)return;const d=t.dataset;
if('confirm' in d&&!confirm(d.confirm)){e.preventDefault();return}
if('rm' in d)t.remove();if(d.open){const x=document.getElementById(d.open);if(x)x.open=true}if('print' in d)print();
if('pwt' in d){const i=t.previousElementSibling,s=i.type=='password';i.type=s?'text':'password';t.setAttribute('aria-pressed',s)}
if(d.addhidden&&t.form){const h=document.createElement('input');h.type='hidden';h.name=d.addhidden;h.value='1';t.form.appendChild(h)}
if('menu' in d)t.setAttribute('aria-expanded',t.parentNode.classList.toggle('open'))});
document.addEventListener('submit',e=>{const f=e.target,d=f.dataset;if('nosubmit' in d||('qconfirm' in d&&!confirm(d.q))){e.preventDefault();return}if('once' in d){if(d.s2){e.preventDefault();return}d.s2=1}},true);
document.addEventListener('submit',e=>{const f=e.target,b=f.querySelector('button.heart');if(!b||!(f.getAttribute('action')||'').startsWith('/fav/')||!window.fetch)return;e.preventDefault();if(b.dataset.busy)return;b.dataset.busy=1;
const set=on=>{b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)},was=b.classList.contains('on');set(!was);
fetch(f.action,{method:'POST',body:new FormData(f),headers:{'X-TJ':'fav'},credentials:'same-origin'}).then(r=>{if(r.status!=204){set(was);location.href=r.url}}).catch(()=>{set(was);f.submit()}).finally(()=>delete b.dataset.busy)});
(()=>{const K='cmp',en=document.documentElement.lang=='en',get=()=>{try{return(JSON.parse(localStorage.getItem(K))||[]).filter(x=>Number.isInteger(x)).slice(0,3)}catch(e){return[]}},put=a=>{try{localStorage.setItem(K,JSON.stringify(a))}catch(e){}};
const paint=()=>{const a=get();document.querySelectorAll('.cmpb[data-cmp]').forEach(b=>{const on=a.includes(+b.dataset.cmp);b.setAttribute('aria-pressed',on);b.textContent=on?(en?'Comparing':'בהשוואה'):(en?'Compare':'השוואה')});
let bar=document.getElementById('cmpbar');if(location.pathname=='/compare'||a.length<1||!document.querySelector('.cmpb')){if(bar)bar.remove();return}
if(!bar){bar=document.createElement('div');bar.id='cmpbar';bar.className='cmpbar';bar.setAttribute('role','region');bar.setAttribute('aria-label',en?'Job comparison':'השוואת משרות');document.body.appendChild(bar)}
bar.textContent='';const s=document.createElement('span');s.textContent=a.length<2?(en?'Pick one more job to compare':'בחרו עוד משרה להשוואה'):(en?a.length+' jobs selected':a.length+' משרות נבחרו');
const g=document.createElement('a');g.className='btn sm';g.href='/compare?ids='+a.join(',');g.textContent=en?'Compare':'להשוואה';if(a.length<2)g.setAttribute('aria-disabled','true');
const x=document.createElement('button');x.type='button';x.className='btn ghost sm';x.textContent=en?'Clear':'ניקוי';x.onclick=()=>{put([]);paint()};bar.append(s,g,x)};
document.addEventListener('click',e=>{const b=e.target.closest('[data-cmp]');if(!b)return;e.preventDefault();const id=+b.dataset.cmp;let a=get();
if(a.includes(id))a=a.filter(x=>x!=id);else{if(a.length>=3)a.shift();a.push(id)}put(a);if('cmpRm' in b.dataset){location.href='/compare?ids='+a.join(',');return}paint()});
paint()})();
document.addEventListener('change',e=>{if(e.target.matches('[data-autosubmit]'))e.target.form.submit()});
document.addEventListener('input',e=>{const i=e.target;if(!i.matches('[data-otp]'))return;i.value=i.value.replace(/[^0-9]/g,'').slice(0,6);if(i.value.length==6&&!i.dataset.s){i.dataset.s=1;i.form.requestSubmit()}});
document.querySelectorAll('select[data-other]').forEach(s=>{const i=s.nextElementSibling,f=u=>{const o=s.selectedOptions[0],on=!!(o&&o.dataset.o);i.hidden=!on;i.required=on;if(on&&u)i.focus()};s.addEventListener('change',()=>f(1));f(0)});
/* מונה תווים: מופיע רק כשמתקרבים לסוף */
document.addEventListener('input',e=>{const t=e.target,m=t.maxLength;if(t.tagName!='TEXTAREA'||m<1)return;let c=t.nextElementSibling;if(!c||!c.classList.contains('cnt')){if(t.value.length<m*.8)return;c=document.createElement('small');c.className='mut cnt';c.setAttribute('role','status');t.after(c)}c.textContent=t.value.length<m*.8?'':t.value.length+' / '+m});
const fl=$('#fl');if(fl&&innerWidth<900)fl.open=false;
/* 15.0: תפריט שמתחזק בגלילה, חשיפת אזורים, ושלד טעינה בזמן חיפוש */
{const n=$('#nv'),f=()=>n.classList.toggle('lift',scrollY>12);f();addEventListener('scroll',f,{passive:true})}
{const r=document.querySelectorAll('.rv,.wg');if(!('IntersectionObserver' in window))r.forEach(x=>x.classList.add('in'));else{const o=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add('in');o.unobserve(e.target)}}),{rootMargin:'0px 0px -8% 0px'});r.forEach(x=>o.observe(x))}}
document.querySelectorAll('form[action="/jobs"]').forEach(f=>f.addEventListener('submit',()=>{f.querySelectorAll('input,select').forEach(i=>{if(!i.value&&i.name)i.disabled=true});const l=$('.lay');if(l)l.classList.add('loading')}));
addEventListener('pageshow',e=>{if(e.persisted){document.querySelectorAll('form[action="/jobs"] :disabled').forEach(i=>i.disabled=false);const l=$('.lay');if(l)l.classList.remove('loading')}});
if('serviceWorker' in navigator)addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{}));
