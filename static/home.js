/* TeenJobs – אנימציות בדף הבית.
   בלי ספריות: לולאת requestAnimationFrame אחת שמעדכנת רק משתני CSS ו-transform.
   כרטיס הפתיחה: טלפון אחד בתלת-ממד שנכנסים לתוכו בגלילה.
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

  const jr = $('.jr'), fly = null /* 14.7: בלי כניסה מדורגת של כרטיסים */, hcat = $('.hcat'), hcTrack = $('#hcat'), bz = $('.bz-stage');

  function measure() {
    vh = innerHeight;
    full = bigQ.matches && !calm;
    R.classList.toggle('x3d', full);
    // יוצאים ממצב התלת-ממד (מסך שהוקטן, טאבלט שסובב): מנקים את מה שהגלילה כתבה inline, אחרת הכרטיסים נשארים שקופים
    if (!full && fly) fly.querySelectorAll('.fly-c').forEach(c => { c.style.transform = ''; c.style.opacity = ''; });
    if (hcat && hcTrack) {
      hcTrack.style.transform = '';
      const extra = Math.max(0, hcTrack.scrollWidth - hcTrack.clientWidth);
      hcat.style.setProperty('--hx', extra + 'px');
      hcat.style.height = full && extra > 40 ? (vh + extra) + 'px' : '';
    }
    zMeasure();
    dirty = true;
  }

  // ---------- טלפון בתלת-ממד: בגלילה הוא מתיישר, גדל עד שהוא ממלא את המסך, ובמסך שלו ממשיך האתר ----------
  // כרטיס הפתיחה נעצר (sticky) לאורך D פיקסלים של גלילה. ההמשך של הדף עולה מתחתיו,
  // וכשהטלפון מלא – הכרטיס נעלם והאתר האמיתי נמצא בדיוק במקום של מה שהיה במסך הטלפון.
  const ph = $('.ph'), pin = $('.ph-pin'), card = $('.ph-card'), ptx = $('.ph-tx'), slot = $('#pslot'), p3 = $('#p3d'), vv = $('#p3vv'), nv = $('#nv');
  let zoom = false, Z = null, mx = 0, my = 0;
  const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

  function zMeasure() {
    zoom = !!(ph && pin && card && slot && p3 && vv && !calm && innerHeight > 460);
    R.classList.toggle('zoom3', zoom);
    if (!p3) return;
    [ph, pin, card, ptx, p3].forEach(e => e && e.removeAttribute('style'));
    vv.textContent = '';
    if (!zoom) { if (p3.parentNode !== slot) slot.appendChild(p3); return; }
    if (p3.parentNode !== pin) pin.appendChild(p3);
    const vw = R.clientWidth, nh = nv && /sticky|fixed/.test(getComputedStyle(nv).position) ? nv.offsetHeight : 0;
    const P = Math.max(pin.offsetHeight, vh - nh), T = Math.min(nh, vh - P), D = Math.round(vh * 1.5);
    // X: עוד קצת גלילה שבה הכרטיס נשאר נעוץ אחרי שהטלפון כבר מלא, כדי שהאנימציה (שמתעכבת קצת אחרי הגלילה)
    // תספיק להגיע לסוף לפני שהכרטיס זז למעלה. מיקום ההמשך של הדף לא משתנה.
    const X = Math.round(vh * .3);
    pin.style.height = P + 'px'; pin.style.top = T + 'px';
    ph.style.height = (P + D + X) + 'px'; ph.style.marginBottom = (nh - vh - X) + 'px';
    const pr = pin.getBoundingClientRect(), sr = slot.getBoundingClientRect();
    const start = ph.getBoundingClientRect().top + scrollY - T;   // לפי הקטע ולא לפי הכרטיס, שאולי כבר נעצר
    Z = { vw, nh, T, P, D, start, pl: pr.left, sx: sr.left - pr.left, sy: sr.top - pr.top, sw: sr.width, sh: sr.height };
    buildClone();
    dirty = true;
  }

  // העתק של המשך הדף (לא לחיץ) שמוצג בתוך המסך של הטלפון, במיקום שבו הדף האמיתי יהיה בסוף
  function buildClone() {
    const main = $('#mn'), first = ph.nextElementSibling; if (!main || !first) return;
    const m = main.cloneNode(false); m.removeAttribute('id');
    const top0 = first.getBoundingClientRect().top, need = Z.sh * Z.vw / Z.sw + vh * .6;
    for (let el = first; el && el.getBoundingClientRect().top - top0 < need; el = el.nextElementSibling)
      if (!/^(SCRIPT|TEMPLATE)$/.test(el.tagName)) m.appendChild(el.cloneNode(true));
    m.querySelectorAll('[id]').forEach(x => x.removeAttribute('id'));
    m.querySelectorAll('.rvw, .fly, .jr, .hcat, .fin').forEach(x => x.classList.add('in'));
    m.querySelectorAll('.off').forEach(x => x.classList.remove('off'));
    m.querySelectorAll('img[loading]').forEach(x => x.loading = 'eager');
    vv.style.width = Z.vw + 'px'; vv.style.height = Math.ceil(need + vh) + 'px'; vv.style.transform = 'none';
    vv.appendChild(m);
    p3.style.transform = 'none';   // מודדים בלי ההטיה בתלת-ממד, אחרת המדידה מעוותת
    const vr = vv.getBoundingClientRect(), cf = m.firstElementChild.getBoundingClientRect(), rf = first.getBoundingClientRect();
    p3.style.transform = '';
    // המיקום האופקי קבוע; האנכי מחושב בכל פריים לפי המקום של הדף האמיתי (למקרה שמשהו למעלה משנה גובה)
    Object.assign(Z, { first, m, dx: rf.left - (cf.left - vr.left), cy: cf.top - vr.top });
  }

  // התצוגה רודפת אחרי הגלילה בריכוך (גלגלת העכבר קופצת במדרגות, וכך זה נראה רציף),
  // והטלפון גדל בקצב אחיד לעין (לפי יחס הגודל ולא לפי פיקסלים).
  let q = null, sx = 0, sy = 0, lastT = 0;
  const easeS = t => -(Math.cos(Math.PI * t) - 1) / 2;
  function zFrame(t) {
    if (!zoom || !Z) return false;
    const dt = Math.min(64, lastT ? t - lastT : 16); lastT = t;
    const start = ph.getBoundingClientRect().top + scrollY - Z.T, end = start + Z.D, p = cl((scrollY - start) / Z.D);
    const k = 1 - Math.exp(-dt / 140);
    q = q === null ? p : q + (p - q) * k; if (Math.abs(p - q) < .0004) q = p;
    sx += (mx - sx) * (1 - Math.exp(-dt / 220)); sy += (my - sy) * (1 - Math.exp(-dt / 220));
    const done = q >= 1;
    pin.style.visibility = done ? 'hidden' : '';
    if (done) return false;
    const a = sm(q, 0, .45), z = easeS(cl((q - .12) / .88));
    const g = Z.sw * Math.pow(Z.vw / Z.sw, z), u = (g - Z.sw) / (Z.vw - Z.sw);   // גדילה אחידה, ו-u בין 0 ל-1 לשאר הערכים
    const top = pin.getBoundingClientRect().top;
    const x = lerp(Z.sx, -Z.pl, u), y = lerp(Z.sy, -top, u), w = g, h = lerp(Z.sh, vh, u);
    const bz = lerp(Z.sw * .034, 0, u), rad = lerp(Z.sw * .15, 0, u);
    const idle = 1 - a, fl = Math.sin(t / 950) * 7 * idle, s = rtl ? -1 : 1;
    const st = p3.style;
    st.left = x.toFixed(2) + 'px'; st.top = (y + fl).toFixed(2) + 'px'; st.width = w.toFixed(2) + 'px'; st.height = h.toFixed(2) + 'px';
    st.padding = bz.toFixed(2) + 'px'; st.borderRadius = rad.toFixed(2) + 'px';
    st.setProperty('--sr', Math.max(0, rad - bz).toFixed(2) + 'px');
    st.setProperty('--ed', (1 - sm(u, 0, .2)).toFixed(3)); st.setProperty('--ui', (1 - sm(u, 0, .25)).toFixed(3)); st.setProperty('--sh', (1 - u).toFixed(3)); st.setProperty('--gx', (sx * 1.4 - q * 1.2).toFixed(3));
    st.transform = `perspective(${lerp(1500, 6000, u).toFixed(0)}px) rotateY(${((s * 28 + sx * 8) * idle).toFixed(3)}deg) rotateX(${((10 - sy * 6) * idle).toFixed(3)}deg) rotateZ(${(s * 3 * idle).toFixed(3)}deg)`;
    // בתוך המסך: הדף במקום שבו הוא יהיה בסוף (או במקום הנוכחי שלו, אם כבר גללו מעבר)
    if (Z.m) Z.m.style.transform = `translate(${Z.dx.toFixed(1)}px, ${(Z.first.getBoundingClientRect().top - Math.max(0, end - scrollY) - Z.cy).toFixed(2)}px)`;
    vv.style.transform = `scale(${((w - 2 * bz) / Z.vw).toFixed(5)})`;
    card.style.transform = `scale(${lerp(1, .93, u).toFixed(4)})`;
    card.style.opacity = (1 - sm(u, .55, 1) * .6).toFixed(3);
    if (ptx) ptx.style.opacity = (1 - sm(q, .03, .38)).toFixed(3);
    return !document.hidden && (q !== p || q < .02 || Math.abs(mx - sx) + Math.abs(my - sy) > .002);   // ממשיכים לצייר עד שהתצוגה הגיעה
  }  if (fine) addEventListener('pointermove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; if (zoom) dirty = true; }, { passive: true });

  // ---------- התקדמות של אזור לפי הגלילה (0 כשנכנס מלמטה, 1 כשהגיע לשליש העליון) ----------
  const prog = (el, start = 1, end = .3) => { const r = el.getBoundingClientRect(); return cl((vh * start - r.top) / (vh * (start - end))); };
  // 12.0: עלייה קצרה ומדורגת במקום סיבוב ותנועה גדולה לצדדים (פחות "אפקט", יותר מוצר)
  const FLY = [[0, 36, 0], [0, 52, 0], [0, 68, 0], [0, 36, 0], [0, 52, 0], [0, 68, 0]];

  function sectionsFrame() {
    if (jr) jr.style.setProperty('--q', prog(jr, .9, .25).toFixed(3));
    if (fly && full) {
      const q = prog(fly, 1, .15);
      fly.querySelectorAll('.fly-c').forEach((c, i) => {
        const t = sm(q, i * .06, .62 + i * .06), d = FLY[i % FLY.length];
        c.style.transform = t >= 1 ? '' : `translate3d(${(d[0] * (1 - t)).toFixed(1)}px, ${(d[1] * (1 - t)).toFixed(1)}px, 0) rotate(${(d[2] * (1 - t)).toFixed(2)}deg) scale(${lerp(.97, 1, t).toFixed(3)})`;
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

  function loop(t) {
    if (dirty) { dirty = false; sectionsFrame(); if (zFrame(t || 0)) dirty = true; }
    requestAnimationFrame(loop);
  }
  addEventListener('scroll', () => { dirty = true; }, { passive: true });
  // בטלפון שורת הכתובת משנה קצת את הגובה בזמן גלילה – לא מחשבים מחדש בגלל זה
  let lastW = innerWidth, lastH = innerHeight;
  addEventListener('resize', () => {
    if (innerWidth === lastW && (innerHeight === lastH || (!fine && Math.abs(innerHeight - lastH) < 140))) return;   // במחשב: כל שינוי גובה
    lastW = innerWidth; lastH = innerHeight;
    clearTimeout(measure.t); measure.t = setTimeout(measure, 120);
  }, { passive: true });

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
    const en = document.documentElement.lang === 'en';
    const say = t => { bub.classList.remove('pop'); void bub.offsetWidth; bub.textContent = t; bub.classList.add('pop'); };
    const hop = () => { m.classList.remove('hop'); void m.offsetWidth; m.classList.add('hop'); };
    let quiet = 0;   // אחרי תגובה אישית, ההחלפה האוטומטית מחכה קצת
    m.addEventListener('click', () => { hop(); next(); quiet = Date.now(); });
    if (!calm) setInterval(() => { if (!document.hidden && Date.now() - quiet > 9000) next(); }, 5200);
    // הדמות מסתכלת לכיוון העכבר
    const img = m.querySelector('img');
    if (!calm && img && matchMedia('(hover: hover)').matches) {
      let last = 0;   // עדכון לכל היותר כל 50ms; המעבר עצמו חלק בזכות transition ב-CSS
      addEventListener('pointermove', e => {
        const now = performance.now(); if (now - last < 50) return; last = now;
        const r = img.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) return;
        const dx = cl((e.clientX - (r.left + r.width / 2)) / 500, -1, 1), dy = cl((e.clientY - (r.top + r.height / 2)) / 500, -1, 1);
        img.style.transform = `translate(${dx * 8}px,${dy * 5}px) rotate(${dx * 7}deg)`;
      }, { passive: true });
    }
    // מגיבה למה שמקלידים בחיפוש ולריחוף על התחומים
    const qi = $('.ph-q input'); let tq = 0;
    if (qi) qi.addEventListener('input', () => {
      clearTimeout(tq); const v = qi.value.trim();
      tq = setTimeout(() => { if (v.length > 1) { say(en ? `${v}? I have some ideas!` : `${v}? יש לי כמה רעיונות!`); hop(); quiet = Date.now(); } }, 500);
    });
    document.querySelectorAll('.hc').forEach(c => c.addEventListener('mouseenter', () => {
      const b = c.querySelector('b'); if (b && Date.now() - quiet > 1200) { say(en ? `${b.textContent}, good pick!` : `${b.textContent}, בחירה טובה!`); quiet = Date.now(); }
    }));
    const dice = $('.dice');
    if (dice) dice.addEventListener('click', () => { say(en ? "Let's see what comes up..." : 'בואו נראה מה יוצא...'); hop(); });
  }

  measure();
  bigQ.addEventListener('change', measure);
  addEventListener('load', measure);
  requestAnimationFrame(loop);
})();
