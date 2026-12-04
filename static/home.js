/* TeenJobs – חוויית הגלילה בדף הבית.
   בלי ספריות: CSS 3D ולולאת requestAnimationFrame אחת שמעדכנת רק משתני CSS ו-transform.
   מחשב גדול: חוויה מלאה (הטלפון נכנס למרכז, מתקרב והמסך ממלא את החלון, ו-4 סצנות לפי הגלילה).
   טלפון / מסך קטן: גרסה קלה (הטלפון מרחף והסצנות מתחלפות לבד). "הפחתת תנועה": הכול סטטי. */
(() => {
  const R = document.documentElement, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(pointer: fine)').matches;
  const bigQ = matchMedia('(min-width: 1000px) and (min-height: 600px)');
  const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const sm = (p, a, b) => { const t = cl((p - a) / (b - a)); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;
  const rtl = (R.dir || document.body.dir) !== 'ltr';
  let full = false, vw = innerWidth, vh = innerHeight, mx = 0, my = 0, dirty = true, scene = 1;

  const story = $('#story'), stage = $('#stage'), pw = $('#p3w'), p3 = $('#p3'), app = $('#app3');
  const jr = $('.jr'), fly = $('.fly'), hcat = $('.hcat'), hcTrack = $('#hcat'), bz = $('.bz-stage');
  let phone0 = null;            // מיקום וגודל הטלפון במצב הפתיחה, נמדד בלי transform

  function setScene(n, inner) {
    if (n !== scene) {
      scene = n;
      $$('[data-scene]').forEach(e => e.classList.toggle('on', +e.dataset.scene === n));
      $$('[data-cap]').forEach(e => e.classList.toggle('on', +e.dataset.cap === n));
      $$('[data-go]').forEach(e => e.classList.toggle('on', +e.dataset.go === n));
      const c = $('#capn'); if (c) c.textContent = '0' + n;
    }
    if (inner !== undefined) R.style.setProperty('--sp', inner.toFixed(3));
  }

  function measure() {
    vw = innerWidth; vh = innerHeight;
    const was = full; full = bigQ.matches && !calm;
    R.classList.toggle('x3d', full);
    if (!pw) return;
    pw.style.transform = 'none';
    const r = pw.getBoundingClientRect(), sr = stage.getBoundingClientRect();
    phone0 = { cx: r.left + r.width / 2, cy: r.top + r.height / 2 - sr.top, w: r.width, h: r.height,
               sw: p3 ? p3.querySelector('.p3-scr').offsetWidth : r.width * .9, sh: p3 ? p3.querySelector('.p3-scr').offsetHeight : r.height * .95 };
    const as = app && app.querySelector('.app3-scr');
    if (as) { as.style.transform = 'none'; phone0.aw = as.offsetWidth || 400; as.style.transform = ''; }
    if (hcat && hcTrack) {
      hcTrack.style.transform = '';
      const extra = Math.max(0, hcTrack.scrollWidth - hcTrack.clientWidth);
      hcat.style.setProperty('--hx', extra + 'px');
      hcat.style.height = full && extra > 40 ? (vh + extra) + 'px' : '';
    }
    if (was !== full) setScene(1, 0);
    dirty = true;
  }

  // ---------- הסצנה הראשית: מהפתיחה אל תוך האפליקציה ----------
  function storyFrame() {
    if (!full || !story || !phone0) return;
    const r = story.getBoundingClientRect(), total = Math.max(1, r.height - vh), p = cl(-r.top / total);
    if (r.bottom < 0 || r.top > vh) return;
    const a = sm(p, 0, .17), b = sm(p, .18, .36);
    stage.style.setProperty('--a', a.toFixed(4)); stage.style.setProperty('--b', b.toFixed(4));
    stage.classList.toggle('past', a > .5);
    // הטלפון: מהעמודה שלו אל מרכז המסך, מסתובב לחזית ואז גדל עד שהמסך ממלא את החלון
    const dx = vw / 2 - phone0.cx;                            // הבמה דבוקה לראש החלון, אז מרכז הטלפון בה = מרכזו בחלון
    const ty = lerp(0, vh / 2 - phone0.cy, a);
    const sEnd = Math.max(vw / phone0.sw, vh / phone0.sh) * 1.04;
    const s = lerp(1, 1.12, a) * lerp(1, sEnd / 1.12, b);
    const ry = lerp(-24, 0, a) + mx * 10 * (1 - a), rx = lerp(9, 0, a) - my * 8 * (1 - a);
    pw.style.transform = `translate3d(${(dx * a).toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
    p3.style.setProperty('--ry', ry.toFixed(2) + 'deg'); p3.style.setProperty('--rx', rx.toFixed(2) + 'deg');
    pw.style.opacity = (1 - sm(b, .88, 1)).toFixed(3);
    // שכבת האפליקציה: נחתכת בדיוק לגודל המסך של הטלפון, וגדלה איתו עד מסך מלא
    if (app) {
      const w = phone0.sw * s, h = phone0.sh * s, top = Math.max(0, (vh - h) / 2), side = Math.max(0, (vw - w) / 2);
      const rad = Math.max(0, 44 * s * (1 - b));
      app.style.clipPath = `inset(${top.toFixed(1)}px ${side.toFixed(1)}px round ${rad.toFixed(1)}px)`;
      app.style.opacity = sm(b, 0, .05).toFixed(3);          // החלפה מהירה, כדי שלא יראו את התוכן פעמיים
      app.classList.toggle('live', b > .02);
      app.style.setProperty('--in', sm(b, .75, 1).toFixed(3));
      app.style.setProperty('--k', Math.min(1, w / (phone0.aw || 400)).toFixed(4));   // תוכן האפליקציה בגודל מסך הטלפון, עד שהוא מגיע לגודל המלא
    }
    // 4 הסצנות אחרי שנכנסים לאפליקציה
    const c = cl((p - .38) / .6), n = Math.min(4, 1 + Math.floor(c * 4)), inner = c * 4 - (n - 1);
    setScene(n, cl(inner));
    R.style.setProperty('--sc', c.toFixed(3));
  }

  // ---------- התקדמות של אזור לפי הגלילה (0 כשנכנס מלמטה, 1 כשהגיע לשליש העליון) ----------
  const prog = (el, start = 1, end = .3) => { const r = el.getBoundingClientRect(); return cl((vh * start - r.top) / (vh * (start - end))); };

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
  const FLY = [[-420, 120, -14], [0, 260, 8], [420, 140, 12], [-380, -60, 10], [0, 300, -10], [380, -40, -12]];

  function loop() {
    if (dirty) { dirty = false; storyFrame(); sectionsFrame(); }
    requestAnimationFrame(loop);
  }
  addEventListener('scroll', () => { dirty = true; }, { passive: true });
  addEventListener('resize', () => { clearTimeout(measure.t); measure.t = setTimeout(measure, 120); }, { passive: true });

  // ---------- עכבר: פרלקסה, טלפון שמגיב, כפתורים מגנטיים, כרטיסים בהטיה, זרקור ----------
  if (fine && !calm) {
    addEventListener('pointermove', e => {
      mx = e.clientX / vw - .5; my = e.clientY / vh - .5;
      if (stage) { stage.style.setProperty('--mx', mx.toFixed(3)); stage.style.setProperty('--my', my.toFixed(3)); }
      dirty = true;
    }, { passive: true });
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
    const m = $('#masc');
    if (m) addEventListener('pointermove', () => { m.style.setProperty('--ry', (mx * 18).toFixed(2) + 'deg'); m.style.setProperty('--rx', (-my * 10).toFixed(2) + 'deg'); }, { passive: true });
  }

  // ---------- גרסה קלה: הסצנות בטלפון מתחלפות לבד, ואפשר לבחור בנקודות ----------
  let auto = null;
  const autoplay = () => { clearInterval(auto); if (!full && !calm) auto = setInterval(() => setScene(scene % 4 + 1, 1), 3400); };
  $$('[data-go]').forEach(b => b.addEventListener('click', () => { setScene(+b.dataset.go, 1); autoplay(); }));

  // ---------- כותרות שנחשפות מילה אחרי מילה, מספרים שרצים, ואנימציות שנעצרות מחוץ למסך ----------
  $$('.rvw').forEach(h => { if (h.dataset.split) return; h.dataset.split = 1;
    h.innerHTML = h.textContent.trim().split(/\s+/).map((w, i) => `<span class="w" style="--i:${i}"><span>${w.replace(/[<>&]/g, '')}</span></span>`).join(' '); });
  const io = new IntersectionObserver(es => es.forEach(e => {
    const el = e.target;
    if (el.classList.contains('cnt')) { if (e.isIntersecting && !el.dataset.done) { el.dataset.done = 1; count(el); } return; }
    if (el.matches('.rvw, .fly, .jr, .hcat, .fin')) { if (e.isIntersecting) el.classList.add('in'); return; }
    el.classList.toggle('off', !e.isIntersecting);       // st-vis / fin-p: עוצרים אנימציות שלא רואים
  }), { threshold: .15 });
  $$('.rvw, .cnt, .fly, .jr, .hcat, .fin, .st-vis, .fin-p').forEach(e => io.observe(e));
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

  measure(); setScene(1, 0); scene = 1; $$('[data-scene="1"],[data-cap="1"]').forEach(e => e.classList.add('on'));
  autoplay(); bigQ.addEventListener('change', () => { measure(); autoplay(); });
  addEventListener('load', measure);
  requestAnimationFrame(loop);
})();
