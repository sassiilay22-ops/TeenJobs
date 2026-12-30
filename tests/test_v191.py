"""19.1: משרה שנסגרה נשארת גלויה למי שהגיש, דירוג לפי מעסיק, תזכורת לפני עבודה, וקרבה לפי אזור."""
import re, time
import pytest

DAY = 86400
def _one(mod, sql, a=()): return mod.q(sql, a, True)
def _id(mod, e): return _one(mod, "SELECT id FROM users WHERE email=?", (e,))["id"]
def day(mod, n): return mod.il_day(time.time() + n * DAY)
def form(mod, **kw):
    f = dict(title="מלצרות בבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="16", end_h="20", day="א",
             days_per_week="2", duration=mod.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="", vac="on", sat="on")
    f.update(kw); return f

@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: "http://localhost")

@pytest.fixture
def pair(client, make, mod):
    class P: pass
    p = P(); p.biz, p.uid = make.employer(); p.job = make.job(p.uid); p.teen = make.user(name="נועה כהן"); p.tid = _id(mod, p.teen)
    mod.ex("UPDATE jobs SET phone='0521234567', address='הרצל 12' WHERE id=?", (p.job,))
    p.tc = client(ip="10.191.0.1").login(p.teen, "teen"); p.tc.post(f"/apply/{p.job}", {"message": ""}); p.ec = client(ip="10.191.0.2").login(p.biz, "employer")
    p.app = _one(mod, "SELECT id FROM apps WHERE job_id=? AND user_id=?", (p.job, p.tid))["id"]
    p.status = lambda i: p.ec.post(f"/employer/app/{p.app}", {"status": mod.STATUSES[i]})
    return p

@pytest.fixture
def adm(client):
    c = client()
    with c.c.session_transaction() as s: s["admin"] = True
    return c

# ---------- משרה שנסגרה ----------
def test_hired_teen_still_sees_a_closed_job(pair, client, make, mod):
    pair.status(3); pair.ec.post(f"/employer/job/{pair.job}/toggle"); r = pair.tc.get(f"/job/{pair.job}"); h = r.text
    for w in ("הרצל 12", "052", "סגורה למועמדים חדשים", f"/chat/{pair.app}", f'action="/report/{pair.job}"', "<h2>דירוג</h2>"): assert w in h, w
    assert r.status_code == 200 and "הרצל 12" in h and "052" in h and "סגורה למועמדים חדשים" in h and f"/chat/{pair.app}" in h and f'action="/report/{pair.job}"' in h and "<h2>דירוג</h2>" in h
    assert "noindex" in h and "JobPosting" not in h
    for c in (client(), client(ip="10.191.0.3").login(make.user(), "teen")):      # אחרים לא רואים
        r = c.get(f"/job/{pair.job}"); assert r.status_code == 404 and "הרצל 12" not in r.text
    pair.tc.post(f"/rate/{pair.job}", {"stars": "4", "comment": "היה נחמד מאוד"}); assert _one(mod, "SELECT 1 FROM ratings WHERE job_id=?", (pair.job,))

def test_withdrawn_teen_does_not_see_closed_job(pair, mod):
    pair.tc.post(f"/apps/{pair.app}/withdraw"); pair.ec.post(f"/employer/job/{pair.job}/toggle"); assert pair.tc.get(f"/job/{pair.job}").status_code == 404

def test_job_under_review_is_explained(pair, client, mod, adm):
    adm.post("/admin", {"act": "hide", "id": str(pair.job)}); r = pair.tc.get(f"/job/{pair.job}"); assert r.status_code == 404 and "בבדיקה" in r.text and f"/chat/{pair.app}" in r.text and "הרצל 12" not in r.text
    assert "בבדיקה" not in client().get(f"/job/{pair.job}").text

def test_approval_does_not_reopen_a_paused_job(pair, mod, adm, sent):
    a = lambda: _one(mod, "SELECT active, approved FROM jobs WHERE id=?", (pair.job,)); pair.ec.post(f"/employer/job/{pair.job}/toggle"); pair.ec.post(f"/employer/job/{pair.job}", form(mod)); sent.clear()
    adm.post("/admin", {"act": "approve", "id": str(pair.job)}); assert (a()["active"], a()["approved"]) == (0, 1)
    m = next(m for m in sent if m[0] == pair.biz); assert "מפורסמת עכשיו" not in m[2] and "מושהית" in m[2]

# ---------- דירוגים ----------
def test_ratings_follow_the_employer(pair, client, make, mod):
    pair.status(3); pair.tc.post(f"/rate/{pair.job}", {"stars": "2", "comment": "לא שילמו בזמן"}); j2 = make.job(pair.uid, title="משרה חדשה שלנו"); _, other = make.employer(); j3 = make.job(other)
    h = client().get(f"/job/{j2}").text; assert "לא שילמו בזמן" in h and "2.0" in h and "לא שילמו" not in client().get(f"/job/{j3}").text
    pair.ec.post(f"/employer/job/{pair.job}/delete"); mod.purge_gone(time.time() + 40 * DAY)      # מחיקת המשרה לא מוחקת ביקורת
    assert "לא שילמו בזמן" in client(ip="10.191.0.9").get(f"/job/{j2}?x=1").text

# ---------- עבודה חד-פעמית ----------
def _dated(mod, p, n): mod.ex("UPDATE jobs SET duration=?, on_date=? WHERE id=?", (mod.DURS[1], day(mod, n), p.job))
def test_waiting_applicants_hear_when_the_date_passed(pair, client, make, mod, sent):
    h = make.user(); client(ip="10.191.1.1").login(h, "teen").post(f"/apply/{pair.job}", {"message": ""}); pair.status(3); _dated(mod, pair, -1); sent.clear()
    mod.past_jobs(); mod.past_mails(); mod.past_mails(); a = [m for m in sent if m[0] == pair.teen]; b = [m for m in sent if m[0] == h]
    assert len(a) == 1 and "איך היה" in a[0][1] and f"/job/{pair.job}" in a[0][2] and len(b) == 1 and "נסגרה" in b[0][1]

def test_reminder_the_day_before(pair, mod, sent):
    pair.status(3); _dated(mod, pair, 2); sent.clear(); mod.work_reminders(); assert not sent
    _dated(mod, pair, 1); mod.work_reminders(); mod.work_reminders(); t = [m for m in sent if m[0] == pair.teen]; e = [m for m in sent if m[0] == pair.biz]
    assert len(t) == 1 and "הרצל 12" in t[0][2] and "מחר" in t[0][1] and len(e) == 1 and "נועה" in e[0][2]

def test_cannot_apply_after_it_started(client, make, mod, monkeypatch):
    _, uid = make.employer(); j = make.job(uid); mod.ex("UPDATE jobs SET duration=?, on_date=? WHERE id=?", (mod.DURS[1], day(mod, 0), j)); e = make.user(); c = client(ip="10.191.1.2").login(e, "teen")
    monkeypatch.setattr(mod, "il_hour", lambda: 10); c.post(f"/apply/{j}", {"message": ""}); assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (j,))      # מתחילה ב-9
    monkeypatch.setattr(mod, "il_hour", lambda: 7); c.post(f"/apply/{j}", {"message": ""}); assert mod.q("SELECT 1 FROM apps WHERE job_id=?", (j,))

def test_finished_job_is_not_monthly_income(pair, mod):
    pair.status(3); _dated(mod, pair, 3); assert "הכנסה חודשית משוערת" in pair.tc.get("/me").text; _dated(mod, pair, -3); assert "הכנסה חודשית משוערת" not in pair.tc.get("/me").text

# ---------- המשרה אוישה ----------
def test_filled_job_answers_everyone(pair, client, make, mod, sent):
    e = make.user(); client(ip="10.191.3.1").login(e, "teen").post(f"/apply/{pair.job}", {"message": ""}); u = f"/employer/job/{pair.job}/filled"; act = lambda: _one(mod, "SELECT active FROM jobs WHERE id=?", (pair.job,))["active"]
    pair.ec.post(u); assert act() == 1; pair.status(3); assert u in pair.ec.get(f"/employer/job/{pair.job}/applicants").text
    assert client(ip="10.191.3.2").login(make.employer()[0], "employer").post(u).status_code == 404 and act() == 1
    sent.clear(); pair.ec.post(u); assert act() == 0 and [m[0] for m in sent] == [e] and "אוישה" in sent[0][1]
    st = {r["user_id"]: r["status"] for r in mod.q("SELECT user_id, status FROM apps WHERE job_id=?", (pair.job,))}; assert st[pair.tid] == mod.STATUSES[3] and st[_id(mod, e)] == mod.STATUSES[4]
    assert u not in pair.ec.get(f"/employer/job/{pair.job}/applicants").text

def test_parent_hears_when_the_hire_is_cancelled(pair, mod, sent):
    mod.ex("UPDATE users SET parent_email='p@t.test' WHERE id=?", (pair.tid,)); pair.status(3); sent.clear(); pair.status(4)
    assert [m for m in sent if m[0] == "p@t.test" and "לא בתוקף" in m[2] and "/parent/stop/" in m[2]]

def test_hired_teen_quits(pair, mod, sent):
    pair.status(3); sent.clear(); pair.tc.post(f"/apps/{pair.app}/withdraw"); assert any(m[0] == pair.biz and "חשוב" in m[1] for m in sent)
    pair.ec.post(f"/employer/job/{pair.job}/toggle"); h = pair.tc.get(f"/job/{pair.job}").text; assert "<h2>דירוג</h2>" in h and "/apply/" not in h

# ---------- מיילים ----------
def test_status_mails_say_what_to_do(pair, mod, sent):
    get = lambda: next(m[2] for m in sent if m[0] == pair.teen)
    sent.clear(); pair.status(2); assert f"/chat/{pair.app}" in get() and "ראיון" in get()
    sent.clear(); pair.status(3); assert "הרצל 12" in get() and f"/chat/{pair.app}" in get()
    sent.clear(); pair.status(4); assert "/jobs" in get() and "הרצל 12" not in get()

def test_withdraw_does_not_flood_the_employer(client, make, mod, sent):
    b, uid = make.employer(); j = make.job(uid); e = make.user(); c = client(ip="10.191.2.1").login(e, "teen"); g = lambda: _one(mod, "SELECT id FROM apps WHERE job_id=?", (j,))["id"]; sent.clear()
    for _ in range(5): c.post(f"/apply/{j}", {"message": ""}); c.post(f"/apps/{g()}/withdraw")
    assert len([m for m in sent if m[0] == b and "בוטלה" in m[1]]) == 1

def test_withdraw_before_the_employer_knew_is_silent(client, make, mod, sent):
    b, uid = make.employer(); j = make.job(uid); client(ip="10.191.2.2").login(make.user(), "teen").post(f"/apply/{j}", {"message": ""}); e = make.user(); c = client(ip="10.191.2.3").login(e, "teen"); c.post(f"/apply/{j}", {"message": ""}); sent.clear()
    c.post(f"/apps/{_one(mod, 'SELECT id FROM apps WHERE user_id=?', (_id(mod, e),))['id']}/withdraw"); assert not [m for m in sent if m[0] == b]

def test_no_nudge_for_a_job_under_review(pair, mod, sent):
    mod.ex("UPDATE jobs SET hold=1, approved=0 WHERE id=?", (pair.job,)); sent.clear(); mod.nudge_apps(time.time() + 4 * DAY); assert not [m for m in sent if m[0] == pair.biz]

def test_alerts_skip_unconfirmed_mail(client, make, mod, sent):
    _, uid = make.employer(); j = make.job(uid, city="אילת"); a, b = make.user(), make.user()
    for e in (a, b): mod.ex("INSERT INTO alerts(user_id,city,jtype) VALUES(?,'אילת','')", (_id(mod, e),))
    mod.ex("UPDATE users SET email_ok=0 WHERE email=?", (b,)); sent.clear(); mod.job_live(j); assert a in [m[0] for m in sent] and b not in [m[0] for m in sent]

# ---------- חיפוש וכללים ----------
def test_near_means_the_whole_area(client, make, mod):
    _, uid = make.employer(); far, near, same = make.job(uid, city="אילת", title="רחוק מאוד"), make.job(uid, city="רמת גן", title="באזור שלי"), make.job(uid, city="תל אביב-יפו", title="בעיר שלי"); make.job(uid, city="אילת", title="רחוק מאוד")
    e = make.user(city="תל אביב-יפו")
    with mod.app.test_request_context("/jobs"):
        from flask import session
        session["uid"] = _id(mod, e); ids = [j["id"] for j in mod.search_jobs({"sort": "near"})]
    assert ids.index(same) < ids.index(near) < ids.index(far)

def test_adult_jobs_may_end_late(mod):
    with mod.app.test_request_context("/"):
        bad = lambda age: [e for e in mod.validate_job(form(mod, min_age=age, start_h="18", end_h="24", wage="45")) if "22:00" in e]
        assert not bad("18") and bad("17")
