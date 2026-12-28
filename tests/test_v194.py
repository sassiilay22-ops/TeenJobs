"""19.4: מי שקבע להגיע יודע כשהמשרה יורדת, ההורה יודע על ביטול, התראה אחת ביום בלי לאבד משרות, הרשמה מתוך משרה והתראה."""
import re
import time
import pytest

H = "http://localhost"
@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H); monkeypatch.setattr(mod, "il_hour", lambda: 12)
def loc(r): return r.headers["Location"].replace(H, "")
def to(sent, e): return [m for m in sent if m[0] == e]

@pytest.fixture
def P(client, make, mod):
    """נער עם הורה, שהוזמן לראיון, ונער שרק הגיש."""
    class P: pass
    p = P(); p.biz, p.buid = make.employer(); p.job = make.job(p.buid); p.teen, p.other = make.user(name="נועה"), make.user(name="יואב"); p.mom = f"mom{p.job}@{p.buid}.test"
    uid = lambda e: mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]; p.tid = uid(p.teen); mod.ex("UPDATE users SET parent_email=? WHERE id=?", (p.mom, p.tid))
    for e, s in ((p.teen, 2), (p.other, 0)): mod.ex("INSERT INTO apps(user_id,job_id,status,told) VALUES(?,?,?,1)", (uid(e), p.job, mod.STATUSES[s]))
    p.aid = mod.q("SELECT id FROM apps WHERE job_id=? AND user_id=?", (p.job, p.tid), True)["id"]; p.c = client().login(p.teen, "teen"); p.adm = client().login(None, admin=True)
    p.act = lambda a, i=None, **k: p.adm.post("/admin", {"act": a, "id": str(i or p.job), **k}); return p

# ---------- משרה שיורדת לבדיקה ----------
@pytest.mark.parametrize("how", ["hide", "reject", "vstatus", "report"])
def test_hold_warns_who_is_booked(P, sent, mod, make, client, how):
    sent.clear()
    if how == "report":
        mod.ex("UPDATE employers SET verified=0 WHERE user_id=?", (P.buid,)); client(ip="10.194.1.1").login(make.user(), "teen").post(f"/report/{P.job}", {"reason": "x"})
    else: P.act(how, P.buid if how == "vstatus" else None, v="rejected")
    assert mod.q("SELECT hold FROM jobs WHERE id=?", (P.job,), True)["hold"] == 1
    assert [m for m in to(sent, P.teen) if "אל תגיעו" in m[2]] and [m for m in to(sent, P.mom) if "לא מגיעים" in m[2] and "/parent/stop/" in m[2]] and not to(sent, P.other)
    sent.clear(); P.act("hide"); assert not to(sent, P.teen)      # כבר יודע
    P.act("approve"); assert [m for m in to(sent, P.teen) if "הבדיקה הסתיימה" in m[1]] and to(sent, P.mom) and not to(sent, P.other)

def test_first_approval_sends_nothing_extra(P, sent, mod):
    mod.ex("UPDATE jobs SET approved=0 WHERE id=?", (P.job,)); sent.clear(); P.act("approve"); assert not to(sent, P.teen) and not to(sent, P.mom)

def test_parent_hears_when_it_is_off(P, sent, client):
    sent.clear(); P.c.post(f"/apps/{P.aid}/withdraw"); m = to(sent, P.mom); assert len(m) == 1 and "הראיון בוטל" in m[0][2]
    sent.clear(); client().login(P.other, "teen"); P.act("delete_job"); assert not to(sent, P.mom) and to(sent, P.other)

def test_parent_hears_when_job_is_deleted(P, sent, client):
    sent.clear(); client().login(P.biz, "employer").post(f"/employer/job/{P.job}/delete"); assert len(to(sent, P.mom)) == 1 and "כבר לא בתוקף" in to(sent, P.mom)[0][2]

# ---------- כניסה ----------
def test_reset_unlocks_login(client, make, mod, sent, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); e = make.user(); c = client(ip="10.194.2.1")
    for _ in range(5): c.post("/login", {"email": e, "pw": "wrong-pw-1"})
    assert c.post("/login", {"email": e, "pw": "kelev-gesher-7"}).status_code == 429
    sent.clear(); c.post("/forgot", {"email": e}); c.post(re.search(r"/reset/\S+", to(sent, e)[0][2])[0], {"pw": "gamal-yarok-55"})
    assert c.post("/login", {"email": e, "pw": "gamal-yarok-55"}).status_code == 302

def _reg(c, e, r=None):
    c.get(r or "/register"); r = c.post("/register", {"name": "רוני", "email": e, "pw": "kelev-gesher-7", "role": "teen", "agree": "1"}); return c.get(loc(r))

def test_register_link_on_job_returns_to_job(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); j = make.job(make.employer()[1]); c = client(ip="10.194.3.1"); u = f"/register?role=teen&next=/job/{j}"
    assert u in c.get(f"/job/{j}").text.replace("&amp;", "&"); assert loc(_reg(c, "r194a@t.test", u)) == f"/job/{j}"
    c = client(ip="10.194.3.2"); assert "evil" not in loc(_reg(c, "r194b@t.test", "/register?role=teen&next=//evil.com"))

def test_guest_alert_survives_signup_and_confirm(client, mod, monkeypatch, sent):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); c = client(ip="10.194.4.1"); t = mod.TYPES[0]
    h = c.get("/jobs", query_string={"city": "חיפה", "jtype": t}).text; u = re.search(r'href="(/alerts/new\?[^"]+)"', h)[1].replace("&amp;", "&")
    assert loc(c.get(u)) == "/register?role=teen"; r = _reg(c, "r194c@t.test"); assert loc(r) == "/alerts/new"
    h = c.get("/alerts/new").text; assert "חיפה" in h and "בייביסיטר" in h; uid = mod.q("SELECT id FROM users WHERE email='r194c@t.test'", (), True)["id"]
    n = lambda: [(r["city"], r["jtype"]) for r in mod.q("SELECT city, jtype FROM alerts WHERE user_id=?", (uid,))]; assert not n()
    with c.c.session_transaction() as s: s["t"] = "tok"
    sent.clear(); assert loc(c.post("/alerts/new")) == "/confirm" and not n(); code = re.search(r"\d{6}", to(sent, "r194c@t.test")[0][1])[0]
    assert loc(c.post("/confirm", {"code": code})) == "/me#alerts" and n() == [("חיפה", t)]

def test_unconfirmed_alert_from_search_is_kept(client, make, mod, sent):
    e = make.user(); mod.ex("UPDATE users SET email_ok=0 WHERE email=?", (e,)); c = client(ip="10.194.4.2").login(e, "teen"); sent.clear()
    assert loc(c.post("/alerts", {"city": "חיפה", "jtype": "", "back": "/jobs"})) == "/confirm"; c.post("/confirm", {"code": re.search(r"\d{6}", to(sent, e)[0][1])[0]})
    assert mod.q("SELECT COUNT(*) c FROM alerts a JOIN users u ON u.id=a.user_id WHERE u.email=?", (e,), True)["c"] == 1

# ---------- התראות ----------
@pytest.fixture
def al(make, mod):
    mod.ex("DELETE FROM alerts"); mod.ex("DELETE FROM alertq"); mod.ex("DELETE FROM stats"); _, uid = make.employer(); e = make.user(); mod._ST["c"].clear()
    mod.ex("INSERT INTO alerts(user_id,city,jtype) SELECT id,'חיפה','' FROM users WHERE email=?", (e,))
    def new(title, **k):
        j = make.job(uid, title=title, **k); mod.ex("DELETE FROM alert_log WHERE job_id=?", (j,)); mod.job_live(j); return j
    return e, new

def test_one_alert_mail_a_day(al, mod, sent, monkeypatch):
    e, new = al; sent.clear(); new("ראשונה"); assert len(to(sent, e)) == 1; sent.clear()
    b, c, d, x = new("שנייה"), new("שלישית"), new("רביעית"), new("בעיר אחרת", city="אילת"); mod.alert_digest(); assert not to(sent, e)
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (c,)); later = time.time() + 21 * 3600
    monkeypatch.setattr(mod, "il_hour", lambda: 3); mod.alert_digest(later); assert not to(sent, e)
    monkeypatch.setattr(mod, "il_hour", lambda: 12); mod.alert_digest(later); m = to(sent, e); assert len(m) == 1 and "2 משרות חדשות" in m[0][1] and f"/job/{b}" in m[0][2] and f"/job/{d}" in m[0][2]
    assert f"/job/{c}" not in m[0][2] and "אילת" not in m[0][2] and "/alerts/off/" in m[0][2]; mod.alert_digest(later + 90000); assert len(to(sent, e)) == 1

def test_no_quota_means_later_not_never(al, mod, sent):
    e, new = al; mod.ex("INSERT INTO stats(d, k, n) VALUES(?,'mail',?)", (mod.il_day(), mod.MAIL_DAY_LIMIT)); sent.clear(); j = new("אין מכסה"); mod.alert_digest(); assert not to(sent, e)
    mod.ex("DELETE FROM stats"); mod.alert_digest(); m = to(sent, e); assert len(m) == 1 and f"/job/{j}" in m[0][2]

def test_queue_respects_changes(al, mod, sent):
    e, new = al; new("א"); new("ב"); sent.clear(); mod.ex("DELETE FROM alerts"); mod.alert_digest(time.time() + 21 * 3600); assert not to(sent, e)
    uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]; assert mod.q("SELECT 1 FROM alertq WHERE user_id=?", (uid,)); mod.delete_user(uid, e); assert not mod.q("SELECT 1 FROM alertq WHERE user_id=?", (uid,))
