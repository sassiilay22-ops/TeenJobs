"""19.2: טופס שלא נקלט לא נעלם, קישורים מהמייל נפתחים במצב הנכון, הרשמה מתוך משרה חוזרת למשרה, הורה שביקש להפסיק."""
import time
import pytest

H = "http://localhost"
def _one(mod, sql, a=()): return mod.q(sql, a, True)
def _id(mod, e): return _one(mod, "SELECT id FROM users WHERE email=?", (e,))["id"]
def loc(r): return r.headers["Location"].replace(H, "")
def ses(c):
    with c.c.session_transaction() as s: return dict(s)

@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H)

@pytest.fixture
def job(make):
    class J: pass
    j = J(); j.biz, j.uid = make.employer(); j.id = make.job(j.uid); return j

# ---------- הרשמה והתחברות ----------
def test_signup_from_a_job_returns_to_the_job(client, job, mod, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False)
    c = client(ip="10.192.0.1"); c.get(f"/login?next=/job/{job.id}"); c.get("/register")
    r = c.post("/register", {"name": "רוני", "email": "r192@t.test", "pw": "kelev-gesher-7", "role": "teen", "agree": "1"})
    r = c.get(loc(r)); assert loc(r) == f"/job/{job.id}" and c.get(loc(r)).status_code == 200
    c = client(ip="10.192.0.2"); c.get(f"/login?next=/job/{job.id}")      # נרשם כמעסיק: אין לו מה לחפש במשרה
    r = c.post("/register", {"name": "דני", "email": "r193@t.test", "pw": "kelev-gesher-7", "role": "employer", "agree": "1"})
    assert loc(r) == "/switch/employer"

def test_role_next_is_stable_and_safe(mod):
    with mod.app.test_request_context():
        from flask import session
        session["next"] = "/job/5"; session["next"] = mod.role_next("teen"); assert session["next"] == "/switch/teen?next=/job/5"
        assert mod.role_next("teen") == "/switch/teen?next=/job/5" and mod.role_next("employer") == "/switch/employer"
        session["next"] = "//evil.com/job/5"; assert mod.role_next("teen") == "/switch/teen"

def test_guest_post_goes_back_to_the_job_after_login(client, job, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); e = make.user()
    for url in (f"/apply/{job.id}", f"/fav/{job.id}"):
        c = client(ip="10.192.0.3"); r = c.post(url, {"message": "שלום"}); assert loc(r) == f"/login?next=/job/{job.id}"
        c.get(loc(r)); r = c.post("/login", {"email": e, "pw": "kelev-gesher-7", "_t": ses(c)["t"]}); assert loc(r) == f"/job/{job.id}"

# ---------- מצב ----------
def test_mail_link_switches_mode(client, job, make, mod):
    u = f"/employer/job/{job.id}/applicants"
    for mode in ("teen", None):
        c = client().login(job.biz, mode); r = c.get(u); assert r.status_code == 200 and ses(c)["mode"] == "employer"
        assert ("עברתם למצב מעסיק" in r.text) == (mode == "teen")
    c = client().login(make.user(), "teen"); assert c.get(u).status_code == 404      # משרה של מישהו אחר עדיין סגורה
    c = client().login(job.biz, "teen").lang("en"); assert "Switched to employer mode." in c.get(u).text

def test_post_in_the_other_mode_is_not_run(client, job, make, mod):
    e = make.user(); c = client().login(e, "employer"); r = c.post(f"/apply/{job.id}", {"message": "שלום"}, headers={"Referer": f"{H}/job/{job.id}"})
    assert loc(r) == f"/job/{job.id}" and not _one(mod, "SELECT 1 FROM apps WHERE user_id=?", (_id(mod, e),))
    h = c.get(loc(r)).text; assert "לחצו שוב" in h and " data-lost>" in h and ses(c)["mode"] == "teen"
    c.post(f"/apply/{job.id}", {"message": "שלום"}); assert _one(mod, "SELECT 1 FROM apps WHERE user_id=?", (_id(mod, e),))

# ---------- טופס שלא נקלט ----------
def test_expired_page_marks_the_form_page_once(client, make):
    c = client().login(make.user(), "teen"); r = c.post("/me", {"_t": "old", "bio": "x"}, headers={"Referer": H + "/me"}); assert loc(r) == "/me"
    assert " data-lost>" not in c.get("/account").text      # רק בדף שבו הטופס
    assert " data-lost>" in c.get("/me").text and " data-lost>" not in c.get("/me").text

def test_expired_session_keeps_the_page(client, job, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); e, other = make.user(), make.user()
    for who, back in ((e, True), (other, False)):      # מי שהתחבר במקומו לא מקבל את הטקסט שלו
        c = client(ip="10.192.0.4").login(e, "teen")
        with c.c.session_transaction() as s: s["lt"] = time.time() - 8 * 86400
        r = c.post("/me", {"bio": "x"}, headers={"Referer": H + "/me"}); assert loc(r) == "/login?next=/me"
        assert "צריך להתחבר" in c.get(loc(r)).text
        r = c.post("/login", {"email": who, "pw": "kelev-gesher-7", "_t": ses(c)["t"]}); assert loc(r) == "/me"
        assert (" data-lost>" in c.get("/me").text) == back

def test_foreign_referrer_is_ignored(client, make):
    c = client(); r = c.post("/me", {"bio": "x"}, headers={"Referer": "https://evil.com/job/1"}); assert loc(r) == "/login?next=/me"
    assert client().get("/me?a=1&b=2").headers["Location"].endswith("/login?next=/me%3Fa%3D1%26b%3D2")

def test_browser_code(client, mod):
    js = mod.SITE_JS; assert "delete f.dataset.s2" in js and "sessionStorage.setItem(K" in js and "[type=password]" in js
    sw = client().get("/sw.js").text; assert "startsWith('/auth/')" in sw and "W.set(u.href" in sw and sw.count("{") == sw.count("}")

# ---------- הורה ----------
def test_parent_who_stopped_cannot_be_added_again(client, make, mod, sent):
    e = make.user(name="נועה"); uid = _id(mod, e); c = client(ip="10.192.0.5").login(e, "teen"); f = {"name": "נועה", "city": "חיפה", "parent_email": "mom192@t.test"}
    c.post("/me", f); tok = [b for to, s, b in sent if to == "mom192@t.test"][0].split("/parent/stop/")[1].split()[0]
    client().post("/parent/stop/" + tok); sent.clear()
    r = c.post("/me", {**f, "parent_email": "MOM192@t.test"}); assert r.status_code == 400 and "שלא נשלח לשם" in r.text and not sent
    assert _one(mod, "SELECT parent_email FROM users WHERE id=?", (uid,))["parent_email"] is None
    assert "mom192" not in mod.get_setting("noparent:%d" % uid)      # הכתובת עצמה לא נשמרת
    assert c.post("/me", {**f, "parent_email": "dad192@t.test"}).status_code == 302 and [1 for m in sent if m[0] == "dad192@t.test"]
    e2 = make.user(name="אורי"); assert client(ip="10.192.0.6").login(e2, "teen").post("/me", {**f, "name": "אורי"}).status_code == 302      # אח או אחות: הורה בפני עצמו
    mod.delete_user(uid, e); assert mod.get_setting("noparent:%d" % uid) is None

# ---------- שמורות ומשמרות ----------
def test_saved_job_that_closed_is_shown_and_removable(client, job, make, mod):
    e = make.user(); j2 = make.job(job.uid, title="עוזרת בגן ילדים"); c = client().login(e, "teen"); c.post(f"/fav/{job.id}"); c.post(f"/fav/{j2}")
    assert "כבר לא פתוח" not in c.get("/me").text
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (job.id,)); h = c.get("/me").text; assert "משרה ששמרת כבר לא פתוחה:" in h and 'action="/fav/clean"' in h
    c.post("/fav/clean"); h = c.get("/me").text; assert "כבר לא פתוח" not in h
    assert [r["job_id"] for r in mod.q("SELECT job_id FROM favs WHERE user_id=?", (_id(mod, e),))] == [j2]

def test_no_invented_dates_for_monthly_work(client, job, make, mod):
    e = make.user(); c = client().login(e, "teen"); c.post(f"/apply/{job.id}", {"message": ""})
    mod.ex("UPDATE apps SET status=? WHERE job_id=?", (mod.STATUSES[3], job.id)); assert "משמרות קרובות" in c.get("/me").text
    mod.ex("UPDATE jobs SET days_per_week=-1 WHERE id=?", (job.id,)); assert "משמרות קרובות" not in c.get("/me").text
