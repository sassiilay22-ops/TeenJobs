"""19.6: חוק עבודת הנוער, הפליה, תנאי שימוש, ביטול עסקה, פרטיות ודירוגים."""
import time
from datetime import date
import pytest

H = "http://localhost"
@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H)
def _id(mod, e): return mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
def _adm(client):
    a = client()
    with a.c.session_transaction() as s: s["admin"] = True
    return a
def form(mod, **k):
    return {**dict(title="עזרה בבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="45", wage_period="hour", min_age="16", start_h="16", end_h="20", day=["ג"], days_per_week="2",
                   duration=mod.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="", no_exp="on"), **k}

# ---------- חוק עבודת הנוער ----------
@pytest.mark.parametrize("a,ok", [
    ((15, 16, 19, ["ג"]), 0), ((15, 9, 14, ["ג"], True), 1), ((14, 9, 14, ["ג"], True), 1), ((15, 15, 21, ["ג"], True), 0), ((15, 7, 12, ["ו"], True), 0),
    ((16, 16, 20, ["ג"]), 1), ((16, 16, 21, ["ג"]), 0), ((17, 16, 22, ["ג"], True), 1), ((17, 16, 23, ["ג"], True), 0), ((17, 9, 14, ["ג"]), 0), ((17, 9, 14, ["ו"]), 1), ((17, 9, 14, ["ג"], True), 1),
    ((17, 16, 20, ["ש"]), 0), ((17, 16, 20, ["ש"], False, True), 1), ((17, 16, 20, list("אבגדהוש"), False, True), 0),
    ((17, 8, 16, ["ו"]), 0), ((17, 8, 15, ["ו"]), 1), ((17, 8, 16, ["ה"], True), 1), ((17, 8, 16, ["ו"], True), 0), ((18, 0, 24, list("אבגדהוש")), 1), ((16, 16, 20, []), 1)])
def test_law(mod, a, ok): assert (not mod.law_err(*a)) == bool(ok), mod.law_err(*a)

def test_one_time_job_uses_the_weekday(mod):
    day = lambda wd: next(d for d in (mod.il_day(time.time() + n * 86400) for n in range(2, 12)) if date.fromisoformat(d).weekday() == wd)      # 5 = שבת, 1 = שלישי, 4 = שישי
    with mod.app.test_request_context():
        v = lambda d, **k: " ".join(mod.validate_job(form(mod, duration=mod.DURS[1], on_date=d, day=[], **k)))
        assert "המנוחה השבועי" in v(day(5)) and not v(day(5), sat="on") and "הלימודים" in v(day(1), start_h="9", end_h="13") and not v(day(4), start_h="9", end_h="13")

def test_form_and_page_carry_the_flags(client, make, mod):
    e, uid = make.employer(); c = client(ip="10.196.0.1").login(e, "employer"); h = c.get("/employer/job/0").text
    assert 'name="vac"' in h and 'name="sat"' in h and 'name="max_age"' not in h and 'href="/terms#employers"' in h
    assert c.post("/employer/job/0", form(mod, day=["ש"])).status_code == 400
    assert c.post("/employer/job/0", form(mod, day=["ש"], sat="on", vac="on", max_age="18")).status_code == 302
    j = mod.q("SELECT * FROM jobs WHERE employer_id=?", (uid,), True); assert (j["sat"], j["vac"], j["max_age"], j["days"]) == (1, 1, None, "ש")
    mod.ex("UPDATE jobs SET approved=1 WHERE id=?", (j["id"],)); h = client().get(f"/job/{j['id']}").text; assert "יום המנוחה השבועי שלו" in h and "לוח משרות ולא המעסיק" in h
    c.post(f"/employer/job/{j['id']}", form(mod, day=["ש"], sat="on", min_age="18")); j = mod.q("SELECT * FROM jobs WHERE id=?", (j["id"],), True); assert (j["sat"], j["vac"]) == (0, 0)

def test_admin_sees_jobs_that_break_the_rules(client, make, mod):
    _, uid = make.employer(); bad, good = make.job(uid, title="משרה ישנה בבוקר"), make.job(uid, title="משרה תקינה"); mod.ex("UPDATE jobs SET start_h=16, end_h=20 WHERE id=?", (good,))
    h = _adm(client).get("/admin").text; s = h[h.index("שלא עומדות בכללי"):][:4000]; assert f"/admin/job/{bad}" in s and f'/admin/job/{good}"' not in s.split("כדאי להוריד")[0]

# ---------- ניסוח המשרה ----------
@pytest.mark.parametrize("t,kind,ok", [("דרושים עובדים, רק יהודים", "private", 0), ("לא לערבים", "business", 0), ("ללא חרדים", "business", 0), ("עבודה לבנות בלבד", "business", 0), ("רק בנות", "business", 0), ("רק בנות", "private", 1),
    ("עבודה רק ערבים וסופי שבוע", "business", 1), ("ערבים בלבד, אחרי הלימודים", "business", 1), ("דרושה מלצרית חברותית", "business", 1), ("בגדי נשים וגברים", "business", 1), ("עוזרים לבנות מדפים", "business", 1), ("דובר ערבית", "business", 1),
    ("מתאים גם לנכים", "business", 1), ("לא מתאים לנכים", "business", 0), ("בלי ניסיון, צוות נערים", "business", 1), ("צריך לעבוד ביום שישי בלבד", "business", 1)])
def test_no_discrimination(mod, t, kind, ok): assert (not mod.ad_err({"title": t}, 18, kind)) == bool(ok), t
def test_no_modelling_under_18(mod):
    for t in ("דוגמנית לצילומי אופנה", "ליהוק לפרסומת", "Modeling job"): assert mod.ad_err({"title": t}, 17) and not mod.ad_err({"title": t}, 18), t
    for t in ("עזרה בחנות לדוגמה", "צילום לאינסטגרם של העסק", "הפצת פרסומות"): assert not mod.ad_err({"title": t}, 16), t

# ---------- תנאי שימוש ----------
def test_terms_have_everything(client, mod):
    for lang, w in (("he", "אנחנו לא המעסיק"), ("en", "We are not the employer")):
        h = client().lang(lang).get("/terms").text; assert w in h
        for a in ("about", "minors", "employers", "review", "content", "rules", "pay", "liability", "general", "owner"): assert f'id="{a}"' in h, a
        assert len(h.split('class="lgl-s"')) == 11
    h = client().get("/privacy").text; assert 'id="notice"' in h and "שום חוק לא מחייב" in h and "ואת כל המידע שלו מיד" not in h

def test_old_users_approve_the_new_terms(client, make, mod):
    e = make.user(); u = _id(mod, e); c = client(ip="10.196.1.1").login(e, "teen"); t0 = mod.q("SELECT terms_at FROM users WHERE id=?", (u,), True)["terms_at"]
    assert 'action="/terms/ok"' in c.get("/jobs").text and 'action="/terms/ok"' not in c.get("/terms").text and 'action="/terms/ok"' not in client().get("/jobs").text
    c.post("/terms/ok"); r = mod.q("SELECT terms_at, terms_v FROM users WHERE id=?", (u,), True); assert (r["terms_at"], r["terms_v"]) == (t0, mod.TERMS_DATE) and 'action="/terms/ok"' not in c.get("/jobs").text
    assert client().post("/terms/ok").status_code == 302

def test_new_users_are_up_to_date(client, mod):
    c = client(ip="10.196.1.2"); h = c.get("/register").text; assert "ומסכימים" in h and "/privacy#notice" in h
    c.post("/register", {"name": "רונית", "email": "new196@t.test", "pw": "kelev-gesher-7", "role": "teen", "agree": "1"}); assert mod.q("SELECT terms_v FROM users WHERE email='new196@t.test'", (), True)["terms_v"] == mod.TERMS_DATE

# ---------- ביטול עסקה ומחירים ----------
def test_cancel_request(client, make, mod, sent, monkeypatch):
    monkeypatch.setattr(mod, "SUPPORT_EMAIL", "team@t.test"); mod.ex("DELETE FROM hits"); g = client(ip="10.196.2.1"); assert 'href="/cancel"' in g.get("/").text and "ביטול עסקה" in g.get("/cancel").text
    assert "Cancel a purchase" in client().lang("en").get("/cancel").text and "/cancel" in g.get("/sitemap.xml").text
    f = {"name": "רונית לוי", "email": "stranger@t.test", "order": "ORD-1", "msg": "התחרטתי"}; sent.clear()
    assert "נשלחה" in g.post("/cancel", f).text and [m[0] for m in sent] == ["team@t.test"] and "ORD-1" in sent[0][2]      # אין מייל לכתובת זרה
    assert g.post("/cancel", {**f, "email": "x"}).status_code == 400 and g.post("/cancel", {**f, "name": ""}).status_code == 400
    e, uid = make.employer(); mod.ex("INSERT INTO payments(user_id,order_id,amount,currency,status) VALUES(?,?,?,?,?)", (uid, "ORD-196", "16.00", "ILS", "COMPLETED")); c = client(ip="10.196.2.2").login(e, "employer")
    assert "ORD-196" in c.get("/cancel").text and "ORD-196" not in g.get("/cancel").text; sent.clear(); c.post("/cancel", {**f, "email": e, "order": "ORD-196"}); assert {m[0] for m in sent} == {"team@t.test", e}
    for _ in range(6): r = g.post("/cancel", f)
    assert r.status_code == 429
    monkeypatch.setattr(mod, "send_mail", lambda *a: False); r = client(ip="10.196.2.3").post("/cancel", f); assert r.status_code == 502 and "ORD-1" in r.text      # לא אומרים שנשלח כשלא נשלח

def test_no_fake_old_price(client, make, mod):
    assert "<s>" not in client().get("/pricing").text and "<s>" not in client().lang("en").get("/pricing").text
    e, uid = make.employer(); mod.ex("UPDATE employers SET paid=0, free_ok=0 WHERE user_id=?", (uid,)) if "free_ok" in mod.q("SELECT * FROM employers WHERE user_id=?", (uid,), True).keys() else mod.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    c = client(ip="10.196.2.9").login(e, "employer")
    for u in ("/employer", "/employer/pay"): assert "<s>" not in c.get(u).text and 'class="was"' not in c.get(u).text

def test_owner_details(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "OWNER", [("שם", "דנה בדיקה"), ("כתובת", "הנמל 3")]); monkeypatch.setattr(mod, "OWNER_MISS", ["טלפון"]); mod._PAGES.clear() if hasattr(mod, "_PAGES") else None
    for u in ("/cancel", "/terms", "/privacy"): assert "דנה בדיקה" in _adm(client).get(u).text, u
    assert "חסר: טלפון" in _adm(client).get("/admin").text and "הנמל 3" in mod.deal_doc() and "/cancel" in mod.deal_doc()

# ---------- פרטיות ודירוגים ----------
def test_employer_sees_first_name_until_hired(client, make, mod, sent):
    b, uid = make.employer(); j = make.job(uid); e = make.user(name="נועה קורנפלד"); t = client(ip="10.196.3.1").login(e, "teen"); t.post(f"/apply/{j}", {"message": "אשמח לעבוד"}); c = client(ip="10.196.3.2").login(b, "employer")
    a = mod.q("SELECT id FROM apps WHERE job_id=?", (j,), True)["id"]; us = (f"/employer/job/{j}/applicants", f"/chat/{a}", "/employer")
    for u in us: assert "קורנפלד" not in c.get(u).text, u
    assert "נועה" in c.get(us[0]).text; sent.clear(); mod._HERE.clear(); t.post(f"/chat/{a}", {"body": "שלום, מתי מתחילים?"}); assert sent and not [m for m in sent if "קורנפלד" in m[1] + m[2]]
    mod.ex("UPDATE apps SET status=? WHERE id=?", (mod.STATUSES[3], a)); assert "נועה קורנפלד" in c.get(us[0]).text and "נועה קורנפלד" in c.get(us[1]).text

def test_admin_removes_a_rating(client, make, mod):
    _, uid = make.employer(); j = make.job(uid); u = _id(mod, make.user(name="דנה")); mod.ex("INSERT INTO ratings(user_id, job_id, stars, comment) VALUES(?,?,?,?)", (u, j, 1, "תגובה פוגעת")); g = client(); h = g.get(f"/job/{j}").text
    assert "תגובה פוגעת" in h and "rate_del" not in h; g.post("/admin", {"act": "rate_del", "id": str(u), "job": str(j)}); assert mod.q("SELECT 1 FROM ratings WHERE job_id=?", (j,))
    a = _adm(client); assert "rate_del" in a.get(f"/job/{j}").text; a.post("/admin", {"act": "rate_del", "id": str(u), "job": str(j)}); assert not mod.q("SELECT 1 FROM ratings WHERE job_id=?", (j,))

def test_mail_footer_and_export(client, make, mod):
    with mod.app.test_request_context():
        assert "אימייל של הורה" in mod.mail_html("x", "שלום\n/parent/stop/abc") and "לפי חוק עבודת הנוער" not in mod.mail_html("x", "שלום") and "נרשמת" not in mod.mail_html("x", "שלום")
    _, uid = make.employer(); j = make.job(uid); c = client(ip="10.196.4.1").login(make.user(), "teen"); c.post(f"/report/{j}", {"reason": "סיבה לדיווח 196"}); assert "סיבה לדיווח 196" in c.post("/account/export").text or "סיבה לדיווח 196" in c.get("/account/export").text
