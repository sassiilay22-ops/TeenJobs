"""בדיקות אוטומטיות ל-TeenJobs. מריצים: pytest -q
רצות גם לבד ב-GitHub Actions בכל Push (.github/workflows/tests.yml)."""
import re, time
import pytest

PUBLIC = ["/", "/jobs", "/map", "/employers", "/guides", "/guides/youth-minimum-wage", "/guides/working-age", "/guides/work-hours",
          "/guides/summer-jobs", "/faq", "/terms", "/privacy", "/support", "/accessibility", "/login", "/register", "/forgot"]

# ---------- דפים, שפות ו-SEO ----------
@pytest.mark.parametrize("lang", ["he", "en"])
def test_public_pages_load(client, lang):
    c = client().lang(lang)
    for p in PUBLIC:
        r = c.get(p); assert r.status_code == 200, p
        title = re.search(r"<title>(.*?)</title>", r.get_data(as_text=True)).group(1)
        assert "TeenJobs" in title, p

def test_404_page(client):
    r = client().get("/no-such-page"); assert r.status_code == 404 and "404" in r.get_data(as_text=True)

def test_sitemap_and_robots(client, make):
    _, uid = make.employer(); jid = make.job(uid)
    sm = client().get("/sitemap.xml").get_data(as_text=True)
    for p in ("/guides", "/accessibility", f"/job/{jid}"): assert p in sm
    rb = client().get("/robots.txt").get_data(as_text=True); assert "Disallow: /admin" in rb and "Sitemap:" in rb

def test_security_headers(client):
    r = client().get("/")
    assert "frame-ancestors" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"

def test_user_input_is_escaped(client):
    b = client().get("/jobs?q=%3Cscript%3Ealert(1)%3C/script%3E").get_data(as_text=True)
    assert "<script>alert(1)" not in b

def test_english_has_no_leftover_hebrew_on_guides(client):
    c = client().lang("en")
    for p in ("/guides", "/guides/work-hours", "/accessibility"):
        main = re.search(r'<main id="mn">(.*?)</main>', c.get(p).get_data(as_text=True), re.S).group(1)
        text = re.sub(r"<(script|style)[\s\S]*?</\1>|<[^>]+>", " ", main)
        assert not re.search(r"[֐-׿]{3,}", text), p

def test_home_experience(client, make, mod):
    _, uid = make.employer(); make.job(uid, title="מלצרות בבית קפה")
    c = client(); b = c.get("/").get_data(as_text=True)
    for part in ('class="ph-card"', 'id="p3d"', 'id="p3vv"', 'class="ph-pin"', 'data-scene="1"', 'id="rec"', 'class="fly k-jobs"', 'id="trust"', 'class="k-wage"',
                 'class="k-index"', 'id="how"', 'id="biz"', 'id="faq"', 'class="k-end"', 'src="/static/home.js?v=', 'href="/jobs"', 'action="/jobs"'):
        assert part in b, part
    assert "%.2f" % mod.YOUTH_HOURLY[16] in b                                     # טבלת שכר המינימום בדף הבית נלקחת מהקוד שבודק את המשרות
    for gone in ('class="ph-stats"', 'class="tape"', 'class="fin-p"', '👋', '🎉'):  # 12.0: בלי פסי סטטיסטיקה, סרט רץ, חלקיקים ואימוג'י
        assert gone not in b, gone
    js = c.get("/static/home.js"); assert js.status_code == 200 and "requestAnimationFrame" in js.get_data(as_text=True)
    main = re.search(r'<main id="mn">(.*?)</main>', client().lang("en").get("/").get_data(as_text=True), re.S).group(1)
    text = re.sub(r"<(script|style)[\s\S]*?</\1>|<[^>]+>", " ", main)
    for r in mod.q("SELECT j.title, e.business FROM jobs j JOIN employers e ON e.user_id=j.employer_id"):
        text = text.replace(r["title"], "").replace(r["business"], "")         # תוכן שמשתמשים כתבו נשאר כמו שהוא
    assert not re.search(r"[֐-׿]{3,}", text)          # כל הטקסט של האתר מתורגם לאנגלית

# ---------- חוק עבודת הנוער ----------
def test_wage_floor_by_age(mod):
    assert mod.wage_floor(14) == mod.wage_floor(15) == 26.07 and mod.wage_floor(16) == 27.94 and mod.wage_floor(17) == 30.92 and mod.wage_floor(18) == 35.40

def _job_form(mod, **kw):
    f = dict(title="מלצרות בבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="16", end_h="20",
             days_per_week="2", duration=mod.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="")
    f.update(kw); return f

def test_youth_law_validation(mod):
    with mod.app.test_request_context():
        assert not mod.validate_job(_job_form(mod))
        assert any("08:00" in e for e in mod.validate_job(_job_form(mod, min_age="15", start_h="7", end_h="11", jtype=mod.TYPES[0])))
        assert any("22:00" in e for e in mod.validate_job(_job_form(mod, end_h="23")))
        assert any("8 שעות" in e for e in mod.validate_job(_job_form(mod, start_h="9", end_h="18")))
        assert any("מינימום" in e for e in mod.validate_job(_job_form(mod, wage="20")))

def test_youth_rest_day_validation(mod):
    with mod.app.test_request_context():
        assert any("בשבת" in e for e in mod.validate_job(_job_form(mod, day=["ה", "ש"])))
        assert not mod.validate_job(_job_form(mod, min_age="18", day=["ה", "ש"]))           # בגירים: לא חוק עבודת הנוער
        assert any("כניסת השבת" in e for e in mod.validate_job(_job_form(mod, day=["ו"])))   # שישי 16:00-20:00
        assert not mod.validate_job(_job_form(mod, day=["ו"], start_h="10", end_h="15"))
        assert any("7 שעות" in e for e in mod.validate_job(_job_form(mod, day=["ו"], start_h="8", end_h="16")))
        assert not mod.validate_job(_job_form(mod, day=["א", "ג"]))

def test_job_templates_are_legal(mod):
    with mod.app.test_request_context():
        for k, x in mod.JOB_TPL.items():
            f = _job_form(mod, title=x["title"], jtype=x["jtype"], wage=str(x["wage"]), min_age=str(x["min_age"]), start_h=str(x["start_h"]),
                          end_h=str(x["end_h"]), days_per_week=str(x["dpw"]), description=x["description"])
            assert not mod.validate_job(f), k

# ---------- הרשמה, התחברות והגבלת קצב ----------
def test_register_inline_errors_keep_values(client, make):
    e = make.user(); c = client(ip="10.1.0.1")
    r = c.post("/register", {"name": "נועה", "email": e, "pw": "password1", "role": "teen", "agree": "1"}); b = r.get_data(as_text=True)
    assert r.status_code == 400 and "האימייל כבר רשום" in b and f'value="{e}"' in b
    r = c.post("/register", {"name": "נועה", "email": "new@t.test", "pw": "123", "role": "teen", "agree": "1"})
    assert r.status_code == 400 and "לפחות 8 תווים" in r.get_data(as_text=True)

def test_register_then_verify(client, mod, sent):
    c = client(ip="10.1.0.2"); r = c.post("/register", {"name": "מאיה", "email": "maya@t.test", "pw": "password1", "role": "teen", "agree": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/verify")
    assert any(to == "maya@t.test" for to, *_ in sent)

def test_register_rate_limit_per_ip(client):
    c = client(ip="10.2.0.1")
    for i in range(5): assert c.post("/register", {"name": "רון", "email": f"r{i}@lim.test", "pw": "password1", "agree": "1"}).status_code == 302
    r = c.post("/register", {"name": "רון", "email": "r9@lim.test", "pw": "password1", "agree": "1"})
    assert r.status_code == 400 and "יותר מדי חשבונות" in r.get_data(as_text=True)
    assert client(ip="10.2.0.2").post("/register", {"name": "רון", "email": "other@lim.test", "pw": "password1", "agree": "1"}).status_code == 302

def test_login_lockout_is_stored_in_db(client, make, mod):
    e = make.user(); c = client(ip="10.3.0.1")
    for _ in range(5): assert c.post("/login", {"email": e, "pw": "wrong-pass"}).status_code == 400
    assert c.post("/login", {"email": e, "pw": "password1", "agree": "1"}).status_code == 429      # נעול גם עם הסיסמה הנכונה
    assert mod.q("SELECT COUNT(*) c FROM hits", (), True)["c"] > 0
    assert e not in str([dict(r) for r in mod.q("SELECT k FROM hits")])                # המפתח מגובב, לא אימייל גלוי

def test_verification_code_limit(client, make, mod, sent):
    e = make.user(); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    with mod.app.test_request_context():
        for _ in range(8): mod.send_code(uid)
    assert sum(1 for to, *_ in sent if to == e) == 6

def test_forgot_password_limit(client, make, sent):
    e = make.user(); c = client(ip="10.4.0.1")
    for _ in range(4): c.post("/forgot", {"email": e})
    assert sum(1 for to, *_ in sent if to == e) == 3

def test_csrf_required(client, make):
    c = client(); c.login(make.user(), "teen")
    r = c.c.post("/alerts", data={"_t": "wrong", "city": "חיפה"}); assert r.status_code == 302

# ---------- התהליך המלא: פרסום, אישור, הגשה ----------
def test_full_job_flow(client, make, mod):
    biz, uid = make.employer(); e = client(ip="10.5.0.1").login(biz, "employer")
    r = e.post("/employer/job/0", _job_form(mod, title="מוכר/ת בגלידריה", day=["ה"]))
    jid = mod.q("SELECT id FROM jobs ORDER BY id DESC LIMIT 1", (), True)["id"]
    assert r.status_code == 302 and mod.q("SELECT approved FROM jobs WHERE id=?", (jid,), True)["approved"] == 0
    assert client().get(f"/job/{jid}").status_code == 404                     # לא מפורסמת לפני אישור
    adm = client().login("", admin=True); adm.post(f"/admin/job/{jid}", {"act": "approve", "id": str(jid)})
    assert client().get(f"/job/{jid}").status_code == 200
    teen = make.user(age=15); t = client().login(teen, "teen")
    t.post(f"/apply/{jid}", {"message": "היי, אשמח לעבוד אצלכם"})
    assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (jid,), True)          # מתחת לגיל המינימלי
    teen2 = make.user(age=16); t2 = client().login(teen2, "teen"); t2.post(f"/apply/{jid}", {"message": "היי, אשמח לעבוד אצלכם"})
    aid = mod.q("SELECT id FROM apps WHERE job_id=?", (jid,), True)["id"]
    assert "נועה" in e.get(f"/employer/job/{jid}/applicants").get_data(as_text=True)
    e.post(f"/employer/app/{aid}", {"status": mod.STATUSES[2]})
    assert mod.q("SELECT status FROM apps WHERE id=?", (aid,), True)["status"] == mod.STATUSES[2]
    other, _ = make.employer(); o = client().login(other, "employer")
    assert o.get(f"/employer/job/{jid}/applicants").status_code in (403, 404)

# ---------- התראות במייל ----------
def test_job_alerts(client, make, mod, sent):
    biz, uid = make.employer()
    match = make.user(age=17, city="רמת גן"); young = make.user(age=14, city="רמת גן"); far = make.user(age=17, city="אילת")
    for em, city in ((match, "רמת גן"), (young, "רמת גן"), (far, "אילת")): client().login(em, "teen").post("/alerts", {"city": city, "jtype": ""})
    jid = make.job(uid, city="רמת גן", approved=0)
    sent.clear(); client().login("", admin=True).post(f"/admin/job/{jid}", {"act": "approve", "id": str(jid)}); time.sleep(.5)
    to = [x[0] for x in sent if "משרה חדשה" in x[1]]
    assert to == [match]
    link = re.search(r"/alerts/off/(\S+)", [x[2] for x in sent if x[0] == match][0]).group(1)
    sent.clear(); client().login("", admin=True).post(f"/admin/job/{jid}", {"act": "approve", "id": str(jid)}); time.sleep(.3)
    assert not [x for x in sent if "משרה חדשה" in x[1]]                       # לא שולחים פעמיים
    client().get("/alerts/off/" + link)
    assert not mod.q("SELECT 1 FROM alerts a JOIN users u ON u.id=a.user_id WHERE u.email=?", (match,), True)

def test_alert_limits(client, make, mod):
    e = make.user(); c = client().login(e, "teen")
    for city in list(mod.CITY_URL)[:7]: c.post("/alerts", {"city": city, "jtype": ""})
    assert mod.q("SELECT COUNT(*) c FROM alerts a JOIN users u ON u.id=a.user_id WHERE u.email=?", (e,), True)["c"] == 5

# ---------- שונות ----------
def test_assistant_removed_and_map(client):
    c = client()
    r = c.get("/assistant")
    assert r.status_code == 301 and r.headers["Location"].endswith("/guides")
    assert 'href="/assistant"' not in c.get("/").get_data(as_text=True)
    assert c.get("/map").status_code == 200

def test_whatsapp_share(client, make):
    _, uid = make.employer(); jid = make.job(uid)
    assert "https://wa.me/?text=" in client().get(f"/job/{jid}").get_data(as_text=True)

def test_admin_is_protected(client):
    b = client().get("/admin").get_data(as_text=True)
    assert "קוד ניהול" in b and "צמיחה" not in b
    assert "צמיחה ב-14 הימים האחרונים" in client().login("", admin=True).get("/admin").get_data(as_text=True)

def test_server_error_emails_admin_once(client, mod, sent):
    r1 = client().get("/_test/boom"); r2 = client().get("/_test/boom")
    assert r1.status_code == r2.status_code == 500
    mails = [x for x in sent if x[0] == mod.ADMIN_EMAIL and "תקלה באתר" in x[1]]
    assert len(mails) == 1 and "RuntimeError" in mails[0][2]
