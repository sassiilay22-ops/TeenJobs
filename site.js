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
addEventListener('pageshow',e=>{if(e.persisted){document.querySelectorAll('form').forEach(f=>{delete f.dataset.s2;delete f.dataset.b});document.querySelectorAll('[data-otp]').forEach(i=>delete i.dataset.s);document.querySelectorAll('form[action="/jobs"] :disabled').forEach(i=>i.disabled=false);const l=$('.lay');if(l)l.classList.remove('loading')}});
/* 19.2: טופס שלא נקלט (הדף פג תוקף, החיבור נגמר) לא מוחק מה שנכתב: נשמר בלשונית הזו בלבד, ונמחק בדף הבא. בלי סיסמאות וקודים */
{const K='keep',P=decodeURIComponent(location.pathname),auth=/^\/(login|register|verify|forgot|reset|choose|confirm|auth|account)(\/|$)/.test(P),
ok=i=>i.name&&!i.matches('[type=hidden],[type=password],[type=file],[data-otp],[data-autosubmit],[name=agree],[name=website],button'),bx=i=>/^(checkbox|radio)$/.test(i.type);
let k=null;try{k=JSON.parse(sessionStorage.getItem(K))}catch(e){}
if('lost' in document.documentElement.dataset&&k&&k.p==P&&Date.now()-k.t<36e5){const f=[...document.querySelectorAll('form')].find(x=>x.method=='post'&&(x.getAttribute('action')||'')==k.a);
if(f){for(let d=f.closest('details');d;d=d.parentNode.closest('details'))d.open=true;
const fill=()=>{const n={};[...f.elements].filter(ok).forEach(i=>{const j=n[i.name]=(n[i.name]||0)+1;if(bx(i))i.checked=k.v.some(x=>x[0]==i.name&&x[1]==i.value);else{const x=k.v.filter(x=>x[0]==i.name)[j-1];if(x)i.value=x[1]}})};
fill();[...f.elements].filter(ok).forEach(i=>i.dispatchEvent(new Event('change',{bubbles:true})));fill();const b=document.createElement('div');b.className='ferr';b.setAttribute('role','status');b.textContent=document.documentElement.lang=='en'?'The form was not sent. What you wrote is back, just send it again.':'הטופס לא נשלח. מה שכתבתם חזר, וצריך רק לשלוח שוב.';f.prepend(b);requestAnimationFrame(()=>b.scrollIntoView({block:'center'}))}}
if(!auth)try{sessionStorage.removeItem(K)}catch(e){}
document.addEventListener('submit',e=>{const f=e.target;if(auth||f.method!='post'||!f.querySelector('textarea,input[type=text],input:not([type])'))return;
const v=[...f.elements].filter(i=>ok(i)&&(!bx(i)||i.checked)).map(i=>[i.name,i.value]);try{sessionStorage.setItem(K,JSON.stringify({p:P,a:f.getAttribute('action')||'',v,t:Date.now()}))}catch(e){}},true)}
/* 18.9: כפתור נגישות. הבחירות נשמרות בדפדפן ומוחלות בראש הדף (base) לפני הציור */
{const H=document.documentElement,w=$('#aw'),b=$('#awb'),p=$('#awp');let A={};try{A=JSON.parse(localStorage.getItem('a11'))||{}}catch(e){}
const Z=[100,115,130,150],mv=on=>{const m=$('.mv');if(m&&!m.hidden&&(m.getAttribute('aria-pressed')=='true')!=on)m.click()},
paint=()=>{const z=Z.includes(A.sz)?A.sz:100;H.style.fontSize=z>100?z+'%':'';$('#awz').textContent=z+'%';p.querySelectorAll('[data-asz]').forEach(x=>x.disabled=x.dataset.asz<0?z==100:z==150);p.querySelectorAll('[data-aw]').forEach(x=>{const k=x.dataset.aw;x.setAttribute('aria-pressed',!!A[k]);H.classList.toggle('a-'+k,!!A[k])});tc()},
save=()=>{try{localStorage.setItem('a11',JSON.stringify(A))}catch(e){}paint()},open=o=>{p.hidden=!o;b.setAttribute('aria-expanded',o);if(o)p.querySelector('button').focus()};
b.onclick=()=>open(p.hidden);w.addEventListener('click',e=>{const t=e.target.closest('button');if(!t)return;const d=t.dataset;if('awx' in d){open(false);b.focus()}else if(d.asz){A.sz=Z[Math.max(0,Math.min(3,Z.indexOf(Z.includes(A.sz)?A.sz:100)+ +d.asz))];save()}else if(d.aw){A[d.aw]=!A[d.aw];save();if(d.aw=='mo')mv(A.mo)}else if('awr' in d){if(A.mo)mv(false);A={};save()}});
document.addEventListener('click',e=>{if(!p.hidden&&!w.contains(e.target))open(false)});document.addEventListener('keydown',e=>{if(e.key=='Escape'&&!p.hidden){open(false);b.focus()}});paint()}
/* צ'אט עזרה: שולח את השאלה לשרת ומציג תשובה מוכנה עם קישורים */
{const w=$('#hw');if(w){const b=$('#hwb'),p=$('#hwp'),l=$('#hwl'),f=$('#hwf'),en=document.documentElement.lang=='en',open=o=>{p.hidden=!o;b.setAttribute('aria-expanded',o);if(o)f.q.focus()};
const say=(t,c,ln)=>{const m=document.createElement('p');m.className='hw-m '+(c||'');m.dir='auto';m.textContent=t;l.append(m);if(ln&&ln.length){const d=document.createElement('div');d.className='hw-k';ln.forEach(x=>{const a=document.createElement('a');a.href=x[0];a.textContent=x[1];d.append(a)});l.append(d)}(c?m:l.querySelector('.hw-m.me:last-of-type')||m).scrollIntoView({block:'nearest'});l.scrollTop=l.scrollHeight};
const ask=async q=>{q=q.trim();if(!q||w.dataset.busy)return;w.dataset.busy=1;say(q,'me');const d=new FormData(f);d.set('q',q);f.q.value='';try{const r=await fetch(f.action,{method:'POST',body:d,headers:{'X-TJ':'help'},credentials:'same-origin'}),j=await r.json();say(j.a,'',j.l)}catch(e){say(en?'No answer right now. Try again, or see the FAQ.':'אין תשובה כרגע. נסו שוב, או עברו לשאלות הנפוצות.','',[['/faq',en?'FAQ':'שאלות נפוצות']])}delete w.dataset.busy};
b.onclick=()=>open(p.hidden);f.addEventListener('submit',e=>{e.preventDefault();ask(f.q.value)});w.addEventListener('click',e=>{const t=e.target.closest('button');if(!t)return;if('hwx' in t.dataset){open(false);b.focus()}else if('hq' in t.dataset)ask(t.textContent)});
document.addEventListener('keydown',e=>{if(e.key=='Escape'&&!p.hidden){open(false);b.focus()}})}}
/* סרטון של העסק נטען רק אחרי לחיצה */
document.addEventListener('click',e=>{const t=e.target.closest('.vd-b');if(!t)return;const v=t.parentNode,i=document.createElement('iframe');i.src=v.dataset.vid;i.title=t.textContent.trim();i.allow='autoplay; fullscreen; encrypted-media; picture-in-picture';i.referrerPolicy='strict-origin-when-cross-origin';i.setAttribute('sandbox','allow-scripts allow-same-origin allow-popups allow-presentation');t.replaceWith(i);i.focus()});
if('serviceWorker' in navigator)addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{}));
