"""בדיקות לתכונות של גרסה 11.7: התאמה, מחשבון, השוואה, "נצפתה", שכפול, תשובות מוכנות, דפי עיר+תחום, מסך התעוררות."""
import re


def _uid(mod, e): return mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]


def test_fit_score_rules(mod):
    u = {"age": 16, "city": "חיפה", "experience": ""}
    j = {"min_age": 15, "max_age": None, "city": "חיפה", "no_exp": 1, "created": "2000-01-01 00:00:00"}
    assert mod.fit_score(u, j) == 95                                    # גיל + אותה עיר + מתחילים + לא חדשה
    assert mod.fit_score(u, {**j, "city": "נשר"}) == 80                # אותו מחוז (חיפה)
    assert mod.fit_score(u, {**j, "city": "אילת"}) == 65               # רחוק
    assert mod.fit_score(u, {**j, "min_age": 17}) <= 25                # לא מתאים לגיל: אף פעם לא "מתאים"
    assert mod.fit_score({**u, "age": None}, j) is None                 # בלי גיל אין ציון
    assert mod.fit_score(None, j) is None


def test_fit_shown_to_teen_only_and_sort(client, make, mod):
    _, uid = make.employer()
    far = make.job(uid, title="משרה רחוקה", city="אילת")
    near = make.job(uid, title="משרה קרובה", city="חיפה")
    e = make.user(age=16, city="אילת"); c = client().login(e, "teen")
    b = c.get("/jobs?sort=rel").get_data(as_text=True)
    assert 'class="fit' in b
    assert b.index("משרה רחוקה") < b.index("משרה קרובה")             # המשרה בעיר שלו קודם
    assert 'class="fit' not in client().get("/jobs").get_data(as_text=True)   # אורח: בלי ציון


def test_job_page_has_earnings_calculator(client, make):
    _, uid = make.employer(); jid = make.job(uid)                        # 40 ₪ לשעה, 9–15
    b = client().get(f"/job/{jid}").get_data(as_text=True)
    assert 'id="cr"' in b and "כמה ארוויח בחודש?" in b
    assert 'data-wage="40' in b and 'data-hrs="6"' in b
    assert "השכר עומד בשכר המינימום" in b
    assert "How much will I earn" in client().lang("en").get(f"/job/{jid}").get_data(as_text=True)


def test_month_estimate(mod):
    j = {"wage_period": "hour", "wage": 40, "start_h": 9, "end_h": 15, "days_per_week": 2}
    assert mod.month_est(j) == round(40 * 6 * 2 * 4.33)
    assert mod.month_est({**j, "wage_period": "month", "wage": 2500}) == 2500
    assert mod.month_est({**j, "wage_period": "job", "wage": 100}) == round(100 * 2 * 4.33)


def test_compare_page(client, make):
    _, uid = make.employer()
    a = make.job(uid, title="משרה ראשונה"); b = make.job(uid, title="משרה שנייה")
    hidden = make.job(uid, title="משרה לא מאושרת", approved=0)
    r = client().get(f"/compare?ids={a},{b},{hidden},abc")
    page = r.get_data(as_text=True)
    assert r.status_code == 200 and "משרה ראשונה" in page and "משרה שנייה" in page and "משרה לא מאושרת" not in page
    assert "<table" in page and 'name="robots" content="noindex' in page
    assert "<table" not in client().get("/compare").get_data(as_text=True)
    assert 'data-cmp="%d"' % a in client().get("/jobs").get_data(as_text=True)


def test_applicants_view_marks_viewed(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid)
    e = make.user(age=17); t = client().login(e, "teen")
    t.post(f"/apply/{jid}", {"message": "היי, אשמח לעבוד"})
    assert mod.q("SELECT status FROM apps WHERE job_id=?", (jid,), True)["status"] == mod.STATUSES[0]
    client().login(biz, "employer").get(f"/employer/job/{jid}/applicants")
    assert mod.q("SELECT status FROM apps WHERE job_id=?", (jid,), True)["status"] == mod.STATUSES[1]


def test_copy_job_prefills_form_only_for_owner(client, make):
    biz, uid = make.employer(); jid = make.job(uid, title="מלצרות בערב")
    c = client().login(biz, "employer")
    r = c.get(f"/employer/job/{jid}/copy"); assert r.headers["Location"].endswith("/employer/job/0")
    page = c.get("/employer/job/0").get_data(as_text=True)
    assert 'value="מלצרות בערב"' in page and "זה עותק של" in page
    other, _ = make.employer(business="עסק אחר")
    assert client().login(other, "employer").get(f"/employer/job/{jid}/copy").status_code == 404


def test_quick_replies_for_employer_only(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid)
    e = make.user(name="נועה", age=17); t = client().login(e, "teen")
    t.post(f"/apply/{jid}", {"message": "היי"})
    aid = mod.q("SELECT id FROM apps WHERE job_id=?", (jid,), True)["id"]
    emp_page = client().login(biz, "employer").get(f"/chat/{aid}").get_data(as_text=True)
    assert 'class="qrep"' in emp_page and "הזמנה לראיון" in emp_page and "היי נועה" in emp_page
    assert 'class="qrep"' not in t.get(f"/chat/{aid}").get_data(as_text=True)


def test_city_type_landing_and_sitemap(client, make, mod):
    _, uid = make.employer(); make.job(uid, city="חיפה", jtype=mod.TYPES[5])
    slug = mod.TYPE_URL[mod.TYPES[5]].rsplit("/", 1)[1]
    r = client().get(f"/jobs/city/חיפה/{slug}"); page = r.get_data(as_text=True)
    assert r.status_code == 200 and "לבני נוער בחיפה" in page and "noindex" not in page
    assert client().get(f"/jobs/city/חיפה/לא-קיים").status_code == 404
    assert f"/jobs/city/חיפה/{slug}" in client().get("/jobs/city/חיפה").get_data(as_text=True)    # קישור פנימי
    import urllib.parse
    assert urllib.parse.quote(f"/jobs/city/חיפה/{slug}") in client().get("/sitemap.xml").get_data(as_text=True)


def test_waking_page_and_service_worker(client):
    r = client().get("/waking"); b = r.get_data(as_text=True)
    assert r.status_code == 200 and "מתעורר" in b and "/health" in b and "noindex" in b
    n = re.search(r"'nonce-([^']+)'", r.headers["Content-Security-Policy"]).group(1)
    assert f'<script nonce="{n}">' in b
    sw = client().get("/sw.js").get_data(as_text=True)
    assert "WAKE='/waking'" in sw and "4000" in sw


def test_friendly_404_and_robots(client):
    b = client().get("/no-such-page").get_data(as_text=True)
    assert 'class="err-n"' in b and 'href="/jobs"' in b and 'href="/surprise"' in b
    rb = client().get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /compare" in rb and "Disallow: /waking" in rb


def test_form_fields_have_accessible_names(client):
    b = client().get("/jobs").get_data(as_text=True)
    assert '<select aria-label="ימים בשבוע (עד)" name="dpw"' in b
    import re as _re
    for tag in _re.findall(r"<label>[^<]+</label>\s*<(?:input|select|textarea)[^>]*>", b):
        assert "aria-label=" in tag


def test_teal_palette_and_tj_logo(client, mod):
    assert mod._pal("#6B1D2E") != "#6B1D2E" and mod._pal("#DC2626") == "#DC2626"      # בורדו הופך לטורקיז, אדום של שגיאה נשאר
    assert mod._pal("#ffffff") == "#ffffff" and mod._pal("#3678FF") == "#3678FF"      # לבן וכחול לא משתנים
    assert "#6B1D2E" not in mod.CSS and "#FBF5EC" not in mod.CSS
    b = client().get("/").get_data(as_text=True)
    assert '<span class="mark" aria-hidden="true">TJ</span>' in b and "logo-96" not in mod.CSS
