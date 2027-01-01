"""18.0: חבילת תיקונים: חיפוש, חישובי שכר, טפסים ששומרים מה שהוקלד, קישורים מהמייל והורדת המידע."""
import json, re, time

def _uid(mod, e): return mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
def _html(r): return r.get_data(as_text=True)
def _jobs(c, qs): return re.findall(r'class="stretch" href="/job/(\d+)"', _html(c.get("/jobs?" + qs)))

def test_home_map_shows_real_jobs(client, make, mod):
    _, uid = make.employer(); make.job(uid, city="חיפה"); mod._QC.clear() if hasattr(mod, "_QC") else None
    with mod.app.test_request_context(): g = {k["cities"][0]: k["n"] for k in mod.map_groups({**{c: 0 for c in mod.HOME_TOWNS}, "חיפה": 3, "אילת": 2})}
    assert all(c in mod.CITY_POS for c in mod.HOME_TOWNS) and g["חיפה"] == 3 and g["ירושלים"] == 0
    for lang, w in (("he", "חיפה"), ("en", "Haifa")):
        h = _html(client().lang(lang).get("/")); m = h[h.index('class="hmp"'):]; m = m[:m.index("</a>")]; assert 'href="/map"' in m and w in m and "None" not in m
    assert "ibex" not in h and 'class="ey' not in h and client().get("/static/ibex-560.webp").status_code == 404      # 19.9: האייל הוסר

def test_search_words_wildcards_and_field(client, make, mod):
    _, uid = make.employer(business="גלידת הצפון"); jid = str(make.job(uid, title="מוכר גלידה חרוץ", city="נהריה", jtype=mod.TYPES[4])); c = client(ip="10.180.1.1")
    assert jid in _jobs(c, "q=גלידה מוכר")                 # סדר המילים לא חשוב
    assert jid in _jobs(c, "q=קמעונאות מוכר") and jid in _jobs(c, "q=נהריה גלידת")      # גם תחום ועיר
    assert not _jobs(c, "q=%25%25") and not _jobs(c, "q=___")                                   # % ו-_ הם תווים רגילים
    assert c.get("/jobs?q=()").status_code == 200 and c.get("/jobs?q=!").status_code == 200

def test_wage_filter_counts_monthly_jobs_per_hour(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid, title="עוזר משרד בודק")
    mod.ex("UPDATE jobs SET wage=2500, wage_period='month', start_h=16, end_h=20, days_per_week=5 WHERE id=?", (jid,))       # בערך 29 לשעה
    c = client(ip="10.180.1.2"); assert str(jid) not in _jobs(c, "q=בודק&wage=40") and str(jid) in _jobs(c, "q=בודק&wage=25")

def test_one_time_job_is_not_multiplied(mod):
    j = dict(wage=50, wage_period="hour", start_h=16, end_h=20, days_per_week=3, duration=mod.DURS[1])
    assert mod.month_est(j) == 200 and mod.month_est({**j, "wage_period": "job", "wage": 300}) == 300
    assert mod.month_est({**j, "duration": mod.DURS[0]}) == round(50 * 4 * 3 * 4.33)

def test_alert_mail_respects_max_age(client, make, mod, sent):
    _, uid = make.employer(); young, old = make.user(age=16, city="ערד"), make.user(age=20, city="ערד")
    for e in (young, old): client().login(e, "teen").post("/alerts", {"city": "ערד", "jtype": ""})
    jid = make.job(uid, city="ערד"); mod.ex("UPDATE jobs SET max_age=17 WHERE id=?", (jid,)); sent.clear()
    with mod.app.test_request_context(): mod.job_live(jid)
    time.sleep(.4)
    assert [m[0] for m in sent if "משרה חדשה" in m[1]] == [young]

def test_forms_keep_what_was_typed(client, make, mod):
    e = make.user(age=None); c = client(ip="10.180.2.1").login(e, "teen")
    r = c.post("/me", dict(name="נועה", bd="1", bm="1", by="1990", city="חיפה", skills="גיטרה וציור", experience="", bio="")); h = _html(r)
    assert r.status_code == 400 and "גיטרה וציור" in h and 'role="alert"' in h
    b = make.user(age=None); d = client(ip="10.180.2.2").login(b, "employer")
    r = d.post("/employer", dict(account_type="business", business="מאפיית השכונה", city="חיפה", category="", branches="1", about="מאפייה משפחתית ותיקה", reg_no="")); h = _html(r)
    assert r.status_code == 400 and "מאפיית השכונה" in h and "מאפייה משפחתית ותיקה" in h

def test_missing_age_returns_to_the_job(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid); e = make.user(age=None); c = client(ip="10.180.3.1").login(e, "teen")
    h = _html(c.get(f"/job/{jid}")); assert "חסר תאריך הלידה שלך" in h and f'action="/apply/{jid}"' not in h
    r = c.post("/me", dict(name="נועה", bd="1", bm="1", by=str(int(mod.il_day()[:4]) - 17), city="חיפה", skills="", experience="", bio="")); assert r.headers["Location"].endswith(f"/job/{jid}")
    assert f'action="/apply/{jid}"' in _html(c.get(f"/job/{jid}"))

def test_too_young_has_no_apply_buttons(client, make):
    _, uid = make.employer(); jid = make.job(uid, min_age=18); c = client(ip="10.180.3.2").login(make.user(age=15), "teen")
    assert 'class="mbar"' not in _html(c.get(f"/job/{jid}")) and "לא מתאימה לגיל" in _html(c.get(f"/job/{jid}/peek"))

def test_applicants_show_bio_and_withdrawn(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid); e = make.user(age=17); u = _uid(mod, e)
    mod.ex("UPDATE users SET bio=? WHERE id=?", ("אוהב לעבוד עם אנשים", u)); t = client(ip="10.180.4.1").login(e, "teen"); t.post(f"/apply/{jid}", {"message": "אשמח לעבוד"})
    b = client(ip="10.180.4.2").login(biz, "employer"); h = _html(b.get(f"/employer/job/{jid}/applicants")); assert "אוהב לעבוד עם אנשים" in h and "הוגשה היום" in h
    aid = mod.q("SELECT id FROM apps WHERE user_id=?", (u,), True)["id"]; t.post(f"/apps/{aid}/withdraw")
    h = _html(b.get(f"/employer/job/{jid}/applicants")); assert "המועמדות בוטלה" in h and f'action="/employer/app/{aid}"' not in h
    t.post(f"/rate/{jid}", {"stars": "1", "comment": ""}); assert not mod.q("SELECT 1 FROM ratings WHERE user_id=?", (u,), True)

def test_download_my_data(client, make, mod):
    assert client().get("/account/export").status_code == 302
    biz, uid = make.employer(); jid = make.job(uid); e = make.user(name="יעל", age=17); other = make.user(name="אורי")
    c = client(ip="10.180.5.1").login(e, "teen"); c.post(f"/apply/{jid}", {"message": "אשמח לעבוד"})
    r = c.get("/account/export"); d = json.loads(_html(r)); assert "attachment" in r.headers["Content-Disposition"]
    assert d["profile"][0]["email"] == e and d["applications"][0]["message"] == "אשמח לעבוד"
    for bad in ('"pw"', "google_sub", other, biz): assert bad not in _html(r)
    assert client(ip="10.180.5.2").login(biz, "employer").get("/account/export").status_code == 200

def test_surprise_fits_age(client, make, mod):
    _, uid = make.employer(); make.job(uid, min_age=20); c = client(ip="10.180.6.1").login(make.user(age=16), "teen")
    for _ in range(8):
        m = re.search(r"/job/(\d+)", c.get("/surprise").headers["Location"])
        if m: assert mod.q("SELECT min_age FROM jobs WHERE id=?", (int(m[1]),), True)["min_age"] <= 16

def test_english_job_title_is_not_half_translated(client, make):
    _, uid = make.employer(); jid = make.job(uid, title="דוג ווקר בשעות הבוקר"); h = _html(client().lang("en").get(f"/job/{jid}"))
    assert "Dog walker בשעות" not in h and "<title>דוג ווקר בשעות הבוקר" in h

def test_switch_next_is_only_a_job(client, make):
    c = client(ip="10.180.7.1").login(make.user(), "employer")
    assert c.get("/switch/teen?next=/job/5").headers["Location"].endswith("/job/5")
    for bad in ("//evil.com/job/5", "https://evil.com", "/logout"): assert c.get("/switch/teen?next=" + bad).headers["Location"].endswith("/me")

def test_faq_structured_data(client):
    for lang in ("he", "en"):
        ld = json.loads(re.search(r'application/ld\+json"[^>]*>(.*?)</script>', _html(client().lang(lang).get("/faq")), re.S)[1])
        assert ld[0]["@type"] == "FAQPage" and len(ld[0]["mainEntity"]) == 11
