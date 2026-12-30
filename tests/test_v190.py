"""19.0: אישור אימייל, דיווחים, תאריך לידה, גיל 14, עבודה עם תאריך, מיילים מרוכזים, חשבונות שננטשו ודירוג."""
import datetime, re, threading, time
import pytest

PW = "kelev-gesher-7"
def _one(mod, sql, a=()): return mod.q(sql, a, True)
def _msgs(c):
    with c.c.session_transaction() as s: return " | ".join(x[1] for x in s.pop("_flashes", []))
def _id(mod, e): return _one(mod, "SELECT id FROM users WHERE email=?", (e,))["id"]
def day(mod, n): return mod.il_day(time.time() + n * 86400)

def form(mod, **kw):
    f = dict(title="מלצרות בבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="16", end_h="20", day="א",
             days_per_week="2", duration=mod.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="", vac="on", sat="on")
    f.update(kw); return f

@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: "http://localhost")      # העבודות ברקע רצות כאן בלי בקשה

@pytest.fixture
def fresh(client, make, mod):
    """נערה שנרשמה עכשיו ועוד לא אישרה את האימייל."""
    e = make.user(); mod.ex("UPDATE users SET email_ok=0, terms_at=? WHERE email=?", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), e)); return e

# ---------- אישור אימייל ----------
def test_register_then_confirm_before_applying(client, make, mod, monkeypatch, sent):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); _, uid = make.employer(); j = make.job(uid); c = client(ip="10.190.0.1")
    c.post("/register", {"name": "רונית", "email": "new190@t.test", "pw": PW, "role": "teen", "agree": "1"}); u = _id(mod, "new190@t.test")
    with c.c.session_transaction() as s: s["t"] = "tok"; s["mode"] = "teen"
    assert _one(mod, "SELECT email_ok FROM users WHERE id=?", (u,))["email_ok"] == 0 and c.get("/jobs").status_code == 200 and c.get(f"/job/{j}").status_code == 200      # גולשים חופשי
    mod.ex("UPDATE users SET born='2009-01-01', age=17 WHERE id=?", (u,)); sent.clear()
    r = c.post(f"/apply/{j}", {"message": "היי, אשמח לעבוד אצלכם"}); assert r.headers["Location"].endswith("/confirm") and not _one(mod, "SELECT 1 FROM apps WHERE user_id=?", (u,))
    assert [m[0] for m in sent] == ["new190@t.test"]; code = re.search("[0-9]{6}", sent[0][2]).group(0)
    h = c.get("/confirm").text; assert "new190@t.test" in h and 'name="code"' in h
    c.post("/confirm", {"code": "000000" if code != "000000" else "111111"}); assert "שגוי" in _msgs(c) and _one(mod, "SELECT email_ok FROM users WHERE id=?", (u,))["email_ok"] == 0
    r = c.post("/confirm", {"code": code}); assert r.headers["Location"].endswith(f"/job/{j}#apply") and "אשמח לעבוד אצלכם" in c.get(f"/job/{j}").text      # מה שנכתב נשמר
    c.post(f"/apply/{j}", {"message": "היי, אשמח לעבוד אצלכם"}); assert _one(mod, "SELECT 1 FROM apps WHERE user_id=?", (u,)) and c.get("/confirm").status_code == 302

def test_code_guessing_is_limited(client, make, mod, fresh, sent):
    c = client(ip="10.190.0.2").login(fresh, "teen"); c.post("/confirm", {"act": "send"}); code = re.search("[0-9]{6}", sent[-1][2]).group(0)
    for i in range(6): c.post("/confirm", {"code": "000001" if code != "000001" else "000002"})
    c.post("/confirm", {"code": code}); assert _one(mod, "SELECT email_ok FROM users WHERE email=?", (fresh,))["email_ok"] == 0

def test_unconfirmed_cannot_create_alerts(client, mod, fresh):
    c = client(ip="10.190.0.3").login(fresh, "teen"); r = c.post("/alerts", {"city": "חיפה", "jtype": ""})
    assert r.headers["Location"].endswith("/confirm") and not _one(mod, "SELECT 1 FROM alerts WHERE user_id=?", (_id(mod, fresh),))

def test_old_accounts_and_reset_link(client, make, mod, fresh, sent):
    _, uid = make.employer(); j = make.job(uid); old = make.user(); client(ip="10.190.0.4").login(old, "teen").post(f"/apply/{j}", {"message": ""})
    assert _one(mod, "SELECT 1 FROM apps WHERE user_id=?", (_id(mod, old),))      # חשבון מלפני העדכון לא נחסם
    c = client(ip="10.190.0.5"); sent.clear(); c.post("/forgot", {"email": fresh}); l = re.search(r"/reset/\S+", sent[-1][2]).group(0)
    c.post(l, {"pw": "gesher-kelev-99"}); assert _one(mod, "SELECT email_ok FROM users WHERE email=?", (fresh,))["email_ok"] == 1

def test_failed_code_mail_is_not_shown_as_sent(client, mod, fresh, monkeypatch):
    monkeypatch.setattr(mod, "send_mail", lambda *a: False); monkeypatch.setattr(mod, "DEV_MODE", False)
    c = client(ip="10.190.0.6").login(fresh, "teen"); c.post("/confirm", {"act": "send"}); h = c.get("/confirm").text; assert "שלחנו קוד בן" not in h and "לא הצלחנו לשלוח" in h

# ---------- דיווחים ----------
def _live(mod, j): return _one(mod, "SELECT approved FROM jobs WHERE id=?", (j,))["approved"] == 1
def test_new_account_report_does_not_hide(client, make, mod, fresh, sent):
    _, uid = make.employer(verified=0); j = make.job(uid); sent.clear(); client(ip="10.190.1.1").login(fresh, "teen").post(f"/report/{j}", {"reason": "מסוכן"})
    assert _live(mod, j) and any("דיווח על משרה" in m[1] for m in sent)      # הצוות יודע מיד
    client(ip="10.190.1.2").login(make.user(), "teen").post(f"/report/{j}", {"reason": "מסוכן"}); assert not _live(mod, j)

def test_one_person_cannot_take_down_many(client, make, mod):
    _, uid = make.employer(verified=0); js = [make.job(uid) for _ in range(5)]; c = client(ip="10.190.1.3").login(make.user(), "teen")
    for j in js: c.post(f"/report/{j}", {"reason": "סתם"})
    assert [_live(mod, j) for j in js] == [False, False, True, True, True]
    client(ip="10.190.1.4").login(make.user(), "teen").post(f"/report/{js[4]}", {"reason": "מסוכן"}); assert not _live(mod, js[4])      # עוד אדם, מרשת אחרת

def test_verified_job_needs_different_networks(client, make, mod):
    _, uid = make.employer(); j = make.job(uid)
    for i in range(4): client(ip="10.190.1.5").login(make.user(), "teen").post(f"/report/{j}", {"reason": "x"})
    assert _live(mod, j); client(ip="10.190.1.6").login(make.user(), "teen").post(f"/report/{j}", {"reason": "x"}); assert not _live(mod, j)

def test_approved_after_report_is_not_hidden_again_by_one(client, make, mod):
    _, uid = make.employer(verified=0); j = make.job(uid); client(ip="10.190.1.7").login(make.user(), "teen").post(f"/report/{j}", {"reason": "x"}); assert not _live(mod, j)
    a = client()
    with a.c.session_transaction() as s: s["admin"] = True
    a.post("/admin", {"act": "approve", "id": str(j)}); assert _live(mod, j)
    client(ip="10.190.1.8").login(make.user(), "teen").post(f"/report/{j}", {"reason": "x"}); assert _live(mod, j)

# ---------- גיל ----------
def test_age_follows_the_birth_date(client, make, mod):
    assert mod.age_of("2010-06-15", "2026-06-14") == 15 and mod.age_of("2010-06-15", "2026-06-15") == 16 and mod.age_of("2012-02-29", "2026-02-28") == 13 and mod.age_of("x") is None
    assert mod.born_of({"bd": "31", "bm": "2", "by": "2010"}) == "" and mod.born_of({"bd": "5", "bm": "2", "by": "2010"}) == "2010-02-05"
    e = make.user(age=15); mod.ex("UPDATE users SET born=? WHERE email=?", (mod.il_day(time.time() - 17.5 * 365.25 * 86400), e)); mod.refresh_ages(); g = lambda: _one(mod, "SELECT age FROM users WHERE email=?", (e,))["age"]
    assert g() == 17; mod.ex("UPDATE users SET age=15 WHERE email=?", (e,)); client().login(e, "teen").get("/me"); assert g() == 17

def test_no_application_without_birth_date_or_over_21(client, make, mod):
    _, uid = make.employer(); j = make.job(uid); e = make.user(); mod.ex("UPDATE users SET born=NULL WHERE email=?", (e,)); c = client(ip="10.190.2.1").login(e, "teen")
    assert "/me" in c.post(f"/apply/{j}", {"message": ""}).headers["Location"]
    o = make.user(age=23); client(ip="10.190.2.2").login(o, "teen").post(f"/apply/{j}", {"message": ""}); assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (j,))

def test_admin_fixes_birth_date(client, make, mod):
    e = make.user(age=15); a = client()
    with a.c.session_transaction() as s: s["admin"] = True
    a.post("/admin", {"act": "set_born", "id": str(_id(mod, e)), "born": day(mod, -int(18.5 * 365.25))}); assert _one(mod, "SELECT age FROM users WHERE email=?", (e,))["age"] == 18
    a.post("/admin", {"act": "set_born", "id": str(_id(mod, e)), "born": "abc"}); assert _one(mod, "SELECT age FROM users WHERE email=?", (e,))["age"] == 18

# ---------- גיל 14 ועבודה עם תאריך ----------
def test_age_14_only_in_vacations(mod):
    with mod.app.test_request_context("/"):
        x = dict(min_age="14", jtype=mod.TYPES[0], wage="45"); assert any("חופשות" in e for e in mod.validate_job(form(mod, vac="", **x)))
        assert not mod.validate_job(form(mod, vac="on", **x)) and mod.validate_job(form(mod, vac="", **{**x, "min_age": "15"})) and not mod.validate_job(form(mod, **{**x, "min_age": "15"}))

def test_one_time_job_needs_a_real_date(mod, monkeypatch):
    monkeypatch.setattr(mod, "il_hour", lambda: 8)      # שהבדיקה לא תלויה בשעה שבה מריצים אותה
    with mod.app.test_request_context("/"):
        bad = lambda d: [e for e in mod.validate_job(form(mod, duration=mod.DURS[1], on_date=d)) if "תאריך" in e or "חצי שנה" in e]
        assert bad("") and bad("2020-01-01") and bad("abc") and bad(day(mod, 300)) and not bad(day(mod, 0)) and not bad(day(mod, 30))

def test_one_time_job_life(client, make, mod, sent):
    e, uid = make.employer(); b = client(ip="10.190.3.1").login(e, "employer"); d = day(mod, 5)
    b.post("/employer/job/0", form(mod, duration=mod.DURS[1], on_date=d)); j = _one(mod, "SELECT * FROM jobs WHERE employer_id=?", (uid,)); jid = j["id"]
    wd = "אבגדהוש"[(datetime.date.fromisoformat(d).weekday() + 1) % 7]; assert (j["on_date"], j["days"], j["days_per_week"]) == (d, wd, 0)
    mod.ex("UPDATE jobs SET approved=1 WHERE id=?", (jid,)); sh = "/".join(reversed(d.split("-")))
    for u in (f"/job/{jid}", f"/job/{jid}/peek", "/jobs"): assert sh in client().get(u).text, u
    assert f'"validThrough": "{d}T' in client().get(f"/job/{jid}").text or f'"validThrough":"{d}T' in client().get(f"/job/{jid}").text
    assert d in b.get(f"/employer/job/{jid}").text      # התאריך חוזר לטופס
    mod.past_jobs(); assert _one(mod, "SELECT active FROM jobs WHERE id=?", (jid,))["active"] == 1
    y = day(mod, -1); mod.ex("UPDATE jobs SET on_date=? WHERE id=?", (y, jid)); t = make.user(); client(ip="10.190.3.2").login(t, "teen").post(f"/apply/{jid}", {"message": ""}); assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (jid,))
    mod.past_jobs(); a = lambda: _one(mod, "SELECT active FROM jobs WHERE id=?", (jid,))["active"]; assert a() == 0
    b.post(f"/employer/job/{jid}/toggle"); assert a() == 0 and "כבר עבר" in _msgs(b)
    b.post(f"/employer/job/{jid}", form(mod, duration=mod.DURS[1], on_date=day(mod, 9))); assert a() == 1

# ---------- מיילים ----------
def test_employer_gets_one_mail_then_a_digest(client, make, mod, sent):
    e, uid = make.employer(); j1, j2 = make.job(uid, title="קופאית"), make.job(uid, title="סדרן"); sent.clear()
    for i in range(6): client(ip=f"10.190.4.{i}").login(make.user(), "teen").post(f"/apply/{j1 if i < 4 else j2}", {"message": ""})
    n = lambda: [m for m in sent if m[0] == e]; assert len(n()) == 1
    mod.app_digest(); assert len(n()) == 1      # עוד לא עברו 3 שעות
    mod.hits_clear("newapp:%d" % uid); mod.app_digest(); m = n()[-1]; assert len(n()) == 2 and "5 מועמדויות" in m[1] and "קופאית (3)" in m[2] and "סדרן (2)" in m[2]
    mod.hits_clear("newapp:%d" % uid); mod.app_digest(); assert len(n()) == 2

def test_paused_job_tells_who_is_waiting(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); t, h = make.user(), make.user()
    for i, x in enumerate((t, h)): client(ip=f"10.190.5.{i}").login(x, "teen").post(f"/apply/{j}", {"message": ""})
    mod.ex("UPDATE apps SET status=? WHERE user_id=?", (mod.STATUSES[4], _id(mod, h))); b = client(ip="10.190.5.9").login(e, "employer"); sent.clear()
    b.post(f"/employer/job/{j}/toggle"); mod.paused_mails(); assert not sent
    b.post(f"/employer/job/{j}/toggle"); mod.paused_mails(time.time() + 4000); assert not sent      # חזר בו תוך שעה
    b.post(f"/employer/job/{j}/toggle"); mod.paused_mails(time.time() + 4000); mod.paused_mails(time.time() + 8000); assert [m[0] for m in sent] == [t]

def test_employer_hears_when_hired_teen_deletes_account(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); t = make.user(name="יואב"); c = client(ip="10.190.6.1").login(t, "teen"); c.post(f"/apply/{j}", {"message": ""}); u = _id(mod, t)
    mod.ex("UPDATE apps SET status=? WHERE user_id=?", (mod.STATUSES[3], u)); sent.clear(); c.post("/account", {"act": "delete", "pw": PW, "confirm": "מחיקה"})
    assert not _one(mod, "SELECT 1 FROM users WHERE id=?", (u,)) and [m for m in sent if m[0] == e and "יואב" in m[1]]

def _drain(mod):
    for t in threading.enumerate():
        if t is not threading.current_thread() and t.daemon and not t.name.startswith("pytest"): t.join(3)

@pytest.fixture
def real_mail(mod, monkeypatch):
    """פונקציות המייל האמיתיות (conftest מחליף אותן), עם שליחה מדומה."""
    src = open(mod.__file__, encoding="utf-8").read(); f = src[src.index("def mail_async("):src.index("_MQ = {")]; box = dict(up=True, out=[])
    def send(*m): mod._ML.drop = False; box["out"].append(m) if box["up"] else None; return box["up"]
    monkeypatch.setattr(mod, "send_mail", send); ns = mod.__dict__; old = {k: ns[k] for k in ("mail_async", "mail_many")}; exec(compile(f, "mail", "exec"), ns)
    mod.ex("DELETE FROM mailq"); mod.ex("DELETE FROM stats"); mod._ST["c"].clear(); yield box
    ns.update(old); mod.ex("DELETE FROM mailq"); mod.ex("DELETE FROM stats")

def test_mail_is_saved_before_sending(mod, real_mail, monkeypatch):
    n = lambda: _one(mod, "SELECT COUNT(*) c FROM mailq")["c"]
    class Dead:      # השרת נעצר לפני שהמייל יצא
        def __init__(self, **k): pass
        def start(self): pass
    with monkeypatch.context() as m: m.setattr(mod.threading, "Thread", Dead); mod.mail_async("a@t.test", "s", "b"); mod.mail_many([("c@t.test", "s", "b"), ("d@t.test", "s", "b")])
    assert n() == 3 and not real_mail["out"] and mod.mail_retry(time.time() + 400) == 3 and n() == 0 and len(real_mail["out"]) == 3
    mod.mail_async("e@t.test", "s", "b"); _drain(mod); assert real_mail["out"][-1][0] == "e@t.test" and n() == 0

def test_urgent_mail_uses_the_reserve_and_expires(mod, real_mail):
    n = lambda: _one(mod, "SELECT COUNT(*) c FROM mailq")["c"]
    mod.ex("INSERT INTO stats(d, k, n) VALUES(?,'mail',?)", (mod.il_day(), mod.MAIL_DAY_LIMIT - 20))
    mod.mail_async("n@t.test", "s", "b"); _drain(mod); assert not real_mail["out"] and n() == 1      # רגיל מחכה למחר
    mod.mail_async("u@t.test", "s", "b", keep=2700); _drain(mod); assert [m[0] for m in real_mail["out"]] == ["u@t.test"]
    real_mail["up"] = False; mod.mail_async("u2@t.test", "s", "b", keep=2700); _drain(mod); assert n() == 2; real_mail["up"] = True
    assert mod.mail_retry(time.time() + 400) == 1 and real_mail["out"][-1][0] == "u2@t.test"
    real_mail["up"] = False; mod.mail_async("u3@t.test", "s", "b", keep=2700); _drain(mod); real_mail["up"] = True; mod.mail_retry(time.time() + 3000); assert real_mail["out"][-1][0] == "u2@t.test" and n() == 1      # הקישור כבר לא תקף

def test_forgot_tells_the_truth(client, make, mod, monkeypatch):
    c = client(ip="10.190.7.1"); e = make.user(); monkeypatch.setitem(mod._MAIL_BAD, "t", time.time()); c.post("/forgot", {"email": e}); a = _msgs(c); c.post("/forgot", {"email": "nobody190@t.test"}); assert "תקלה" in a and a == _msgs(c)
    monkeypatch.setitem(mod._MAIL_BAD, "t", 0.0); monkeypatch.setattr(mod, "mail_used", lambda: mod.MAIL_DAY_LIMIT); c.post("/forgot", {"email": e}); assert "מכסת" in _msgs(c)

# ---------- חשבונות שננטשו ----------
def test_idle_accounts_are_warned_then_deleted(client, make, mod, sent):
    now = int(time.time()); D = 86400; e, back, active = make.user(), make.user(), make.user(); biz, uid = make.employer(); make.job(uid); mod.ex("UPDATE users SET seen=?", (now,))
    for x in (e, back, biz): mod.ex("UPDATE users SET seen=? WHERE email=?", (now - 731 * D, x))
    has = lambda x: bool(_one(mod, "SELECT 1 FROM users WHERE email=?", (x,))); sent.clear(); mod.idle_users(now); mod.idle_users(now + 3600)
    assert sorted(m[0] for m in sent) == sorted([e, back]) and has(e)      # עסק עם משרה פעילה לא מקבל אזהרה
    client(ip="10.190.8.1").login(back, "teen").get("/me"); assert _one(mod, "SELECT warned FROM users WHERE email=?", (back,))["warned"] is None
    mod.idle_users(now + 29 * D); assert has(e); mod.idle_users(now + 31 * D); assert not has(e) and has(back) and has(active) and has(biz)

def test_old_accounts_start_counting_today(make, mod, sent):
    e = make.user(); mod.ex("UPDATE users SET seen=NULL WHERE email=?", (e,)); sent.clear(); mod.idle_users(); assert not [m for m in sent if m[0] == e] and _one(mod, "SELECT seen FROM users WHERE email=?", (e,))["seen"]

def test_new_pages_in_english(client, mod, make, fresh):
    c = client(ip="10.190.9.1").login(fresh, "teen").lang("en"); mod.ex("UPDATE users SET born=NULL WHERE email=?", (fresh,))
    for u in ("/confirm", "/me"):
        h = c.get(u).text; m = re.sub(r"<(script|style)[\s\S]*?</\1>|<option[\s\S]*?</option>", "", h); x = re.findall(r">([^<>]*[א-ת]{3,}[^<>]*)<", m); assert not [t for t in x if t.strip() not in ("נועה", "עברית") and "מלצר" not in t and "הקפה" not in t and "סדרן" not in t], (u, x)
