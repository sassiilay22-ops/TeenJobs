/* TeenJobs – אנימציות בדף הבית.
   בלי ספריות: לולאת requestAnimationFrame אחת שמעדכנת רק משתני CSS ו-transform.
   כרטיס הפתיחה: שלושה טלפונים במניפה שמתחלפים לבד (או בלחיצה על הנקודות).
   מחשב גדול: אזורים שנכנסים לפי הגלילה. "הפחתת תנועה": הכול סטטי. */
(() => {
  const R = document.documentElement, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(pointer: fine)').matches;
  const bigQ = matchMedia('(min-width: 1000px) and (min-height: 600px)');
  const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const sm = (p, a, b) => { const t = cl((p - a) / (b - a)); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;
  const rtl = (R.dir || document.body.dir) !== 'ltr';
  let full = false, vh = innerHeight, dirty = true;

  const jr = $('.jr'), fly = $('.fly'), hcat = $('.hcat'), hcTrack = $('#hcat'), bz = $('.bz-stage');

  function measure() {
    vh = innerHeight;
    full = bigQ.matches && !calm;
    R.classList.toggle('x3d', full);
    if (hcat && hcTrack) {
      hcTrack.style.transform = '';
      const extra = Math.max(0, hcTrack.scrollWidth - hcTrack.clientWidth);
      hcat.style.setProperty('--hx', extra + 'px');
      hcat.style.height = full && extra > 40 ? (vh + extra) + 'px' : '';
    }
    dirty = true;
  }

  // ---------- שלושת הטלפונים: המרכזי מתחלף כל כמה שניות ----------
  const fan = $('#fan'), phones = fan ? [...fan.querySelectorAll('.phn')] : [], dots = $$('[data-pg]');
  const POS = ['c', 's', 'e'];
  let front = 0, auto = null;
  function show(i) {
    if (!phones.length) return;
    front = (i + phones.length) % phones.length;
    phones.forEach((p, k) => {
      const pos = POS[(k - front + phones.length) % phones.length];
      p.dataset.pos = pos;
      const sc = p.querySelector('.sc');
      if (sc) { sc.classList.remove('on'); if (pos === 'c') { void sc.offsetWidth; sc.classList.add('on'); } }
    });
    dots.forEach(d => d.classList.toggle('on', +d.dataset.pg === front));
  }
  const play = () => { clearInterval(auto); if (!calm && phones.length) auto = setInterval(() => { if (!document.hidden) show(front + 1); }, 3800); };
  dots.forEach(d => d.addEventListener('click', () => { show(+d.dataset.pg); play(); }));
  phones.forEach((p, k) => p.addEventListener('click', () => { if (k !== front) { show(k); play(); } }));

  // ---------- התקדמות של אזור לפי הגלילה (0 כשנכנס מלמטה, 1 כשהגיע לשליש העליון) ----------
  const prog = (el, start = 1, end = .3) => { const r = el.getBoundingClientRect(); return cl((vh * start - r.top) / (vh * (start - end))); };
  const FLY = [[-420, 120, -14], [0, 260, 8], [420, 140, 12], [-380, -60, 10], [0, 300, -10], [380, -40, -12]];

  function sectionsFrame() {
    if (jr) jr.style.setProperty('--q', prog(jr, .9, .25).toFixed(3));
    if (fly && full) {
      const q = prog(fly, 1, .15);
      fly.querySelectorAll('.fly-c').forEach((c, i) => {
        const t = sm(q, i * .06, .62 + i * .06), d = FLY[i % FLY.length];
        c.style.transform = t >= 1 ? '' : `translate3d(${(d[0] * (1 - t)).toFixed(1)}px, ${(d[1] * (1 - t)).toFixed(1)}px, 0) rotate(${(d[2] * (1 - t)).toFixed(2)}deg) scale(${lerp(.8, 1, t).toFixed(3)})`;
        c.style.opacity = t.toFixed(3);
      });
    }
    if (hcat && hcTrack && full) {
      const r = hcat.getBoundingClientRect(), total = Math.max(1, r.height - vh), q = cl(-r.top / total);
      const extra = parseFloat(getComputedStyle(hcat).getPropertyValue('--hx')) || 0;
      hcTrack.style.transform = `translate3d(${((rtl ? 1 : -1) * extra * q).toFixed(1)}px, 0, 0)`;
    }
    if (bz) bz.style.setProperty('--q', prog(bz, .95, .3).toFixed(3));
  }

  function loop() {
    if (dirty) { dirty = false; sectionsFrame(); }
    requestAnimationFrame(loop);
  }
  addEventListener('scroll', () => { dirty = true; }, { passive: true });
  addEventListener('resize', () => { clearTimeout(measure.t); measure.t = setTimeout(measure, 120); }, { passive: true });

  // ---------- עכבר: כפתורים מגנטיים, כרטיסים בהטיה, זרקור ----------
  if (fine && !calm) {
    $$('.mag').forEach(b => {
      b.addEventListener('pointermove', e => { const r = b.getBoundingClientRect(); b.style.transform = `translate(${((e.clientX - r.left - r.width / 2) * .18).toFixed(1)}px, ${((e.clientY - r.top - r.height / 2) * .28).toFixed(1)}px)`; });
      b.addEventListener('pointerleave', () => { b.style.transform = ''; });
    });
    $$('.tilt').forEach(c => {
      c.addEventListener('pointermove', e => { const r = c.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
        c.style.setProperty('--tx', (x * 8).toFixed(2) + 'deg'); c.style.setProperty('--ty', (-y * 8).toFixed(2) + 'deg');
        c.style.setProperty('--gx', ((x + .5) * 100).toFixed(1) + '%'); c.style.setProperty('--gy', ((y + .5) * 100).toFixed(1) + '%'); c.classList.add('tilting'); });
      c.addEventListener('pointerleave', () => { c.classList.remove('tilting'); c.style.removeProperty('--tx'); c.style.removeProperty('--ty'); });
    });
    $$('.spot').forEach(s => s.addEventListener('pointermove', e => { const r = s.getBoundingClientRect();
      s.style.setProperty('--sx', (e.clientX - r.left).toFixed(0) + 'px'); s.style.setProperty('--sy', (e.clientY - r.top).toFixed(0) + 'px'); }, { passive: true }));
  }

  // ---------- כותרות שנחשפות מילה אחרי מילה, מספרים שרצים ----------
  $$('.rvw').forEach(h => { if (h.dataset.split) return; h.dataset.split = 1;
    h.innerHTML = h.textContent.trim().split(/\s+/).map((w, i) => `<span class="w" style="--i:${i}"><span>${w.replace(/[<>&]/g, '')}</span></span>`).join(' '); });
  const io = new IntersectionObserver(es => es.forEach(e => {
    const el = e.target;
    if (el.classList.contains('cnt')) { if (e.isIntersecting && !el.dataset.done) { el.dataset.done = 1; count(el); } return; }
    if (el.matches('.rvw, .fly, .jr, .hcat, .fin')) { if (e.isIntersecting) el.classList.add('in'); return; }
    el.classList.toggle('off', !e.isIntersecting);
  }), { threshold: .15 });
  $$('.rvw, .cnt, .fly, .jr, .hcat, .fin, .fin-p').forEach(e => io.observe(e));
  function count(el) {
    const n = +el.dataset.n || 0; if (calm || n < 2) return; const t0 = performance.now(), dur = 1300;
    const step = t => { const k = cl((t - t0) / dur), e = 1 - Math.pow(1 - k, 3); el.textContent = Math.round(n * e).toLocaleString('he-IL'); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }

  // ---------- הדמות: לחיצה מקפיצה ומחליפה משפט ----------
  const m = $('#masc'), bub = $('#mbub');
  if (m && bub) {
    const msgs = (bub.dataset.m || '').split('|'); let k = 0;
    const next = () => { k = (k + 1) % msgs.length; bub.classList.remove('pop'); void bub.offsetWidth; bub.textContent = msgs[k]; bub.classList.add('pop'); };
    m.addEventListener('click', () => { m.classList.remove('hop'); void m.offsetWidth; m.classList.add('hop'); next(); });
    if (!calm) setInterval(() => { if (!document.hidden) next(); }, 5200);
  }

  measure(); show(0); play();
  bigQ.addEventListener('change', measure);
  addEventListener('load', measure);
  requestAnimationFrame(loop);
})();
