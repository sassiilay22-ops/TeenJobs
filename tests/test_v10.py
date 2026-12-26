"""גרסה 10.0: גיל מקסימלי, סינון לפי תאריך, ביטול מועמדות, אזהרת גיל ו-PWA."""
import json, time
import conftest
from conftest import A


def _form(**kw):
    f = dict(title="מלצרות בבית קפה", city="חיפה", jtype=A.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="16", end_h="20",
             days_per_week="2", duration=A.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="")
    f.update(kw); return f


def test_max_age_validation():
    with A.app.test_request_context():
        assert not any("מקסימלי" in e for e in A.validate_job(_form(max_age="")))
        assert not any("מקסימלי" in e for e in A.validate_job(_form(max_age="18")))
        assert any("מקסימלי" in e for e in A.validate_job(_form(max_age="15")))      # פחות מהמינימום
        assert any("מקסימלי" in e for e in A.validate_job(_form(max_age="25")))      # מעל 21


def test_max_age_saved_and_filtered(client, make):
    biz, uid = make.employer()
    e = client().login(biz, "employer")
    r = e.post("/employer/job/0", _form(title="משרה עד גיל 17", max_age="17"))
    assert r.status_code in (200, 302)
    j = A.q("SELECT id, max_age FROM jobs WHERE title=?", ("משרה עד גיל 17",), True)
    assert j and j["max_age"] == 17
    A.ex("UPDATE jobs SET approved=1, active=1 WHERE id=?", (j["id"],))
    assert "משרה עד גיל 17" in client().get("/jobs?age=16").get_data(as_text=True)
    assert "משרה עד גיל 17" not in client().get("/jobs?age=19").get_data(as_text=True)
    assert "גיל מקסימלי</small><b>17</b>" in client().get(f"/job/{j['id']}").get_data(as_text=True)
    assert 'גיל <bdi dir="ltr">16–17</bdi>' in client().get("/jobs").get_data(as_text=True)  # בכרטיס ברשימה (14.3: שורת פרטים אחת)


def test_age_warning_and_apply_block(client, make):
    _, uid = make.employer(); jid = make.job(uid, title="רק לגדולים", min_age=18)
    teen = make.user(age=15); c = client().login(teen, "teen")
    b = c.get(f"/job/{jid}").get_data(as_text=True)
    assert 'class="agew"' in b and "לא מתאימה לגיל שלך" in b and f'action="/apply/{jid}"' not in b
    c.post(f"/apply/{jid}")
    assert not A.q("SELECT 1 FROM apps WHERE job_id=?", (jid,), True)
    ok = client().login(make.user(age=18), "teen").get(f"/job/{jid}").get_data(as_text=True)
    assert 'class="agew"' not in ok and f'action="/apply/{jid}"' in ok


def test_posted_filter(client, make):
    _, uid = make.employer()
    old = make.job(uid, title="משרה ישנה מאוד"); make.job(uid, title="משרה טרייה מהיום")
    A.ex("UPDATE jobs SET created=? WHERE id=?", (time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - 20 * 86400)), old))
    b = client().get("/jobs?posted=7").get_data(as_text=True)
    assert "משרה טרייה מהיום" in b and "משרה ישנה מאוד" not in b
    assert "משרה ישנה מאוד" in client().get("/jobs?posted=30").get_data(as_text=True)


def test_withdraw(client, make):
    biz, uid = make.employer(); jid = make.job(uid, title="משרה לביטול")
    teen = make.user(age=16); c = client().login(teen, "teen")
    c.post(f"/apply/{jid}")
    aid = A.q("SELECT id FROM apps WHERE job_id=?", (jid,), True)["id"]
    assert f'/apps/{aid}/withdraw' in c.get("/me").get_data(as_text=True)
    n = len(conftest.SENT)
    assert client().login(make.user(), "teen").post(f"/apps/{aid}/withdraw").status_code == 404   # רק בעל/ת המועמדות
    c.post(f"/apps/{aid}/withdraw")
    assert A.q("SELECT status FROM apps WHERE id=?", (aid,), True)["status"] == A.WITHDRAWN
    assert any(biz in str(m) for m in conftest.SENT[n:])                                            # המעסיק קיבל עדכון
    assert f'/apps/{aid}/withdraw' not in c.get("/me").get_data(as_text=True)
    client().login(biz, "employer").post(f"/employer/app/{aid}", {"status": A.STATUSES[3]})
    assert A.q("SELECT status FROM apps WHERE id=?", (aid,), True)["status"] == A.WITHDRAWN          # המעסיק לא יכול לשנות


def test_employer_status_respects_withdrawn_row_with_stale_read(client, make, monkeypatch, sent):
    biz, uid = make.employer()
    jid = make.job(uid)
    teen = make.user()
    applicant = client().login(teen, "teen")
    employer = client().login(biz, "employer")
    applicant.post(f"/apply/{jid}")
    lookup = "SELECT a.*, j.employer_id FROM apps a JOIN jobs j ON j.id=a.job_id WHERE a.id=?"
    q = A.q
    aid = q("SELECT id FROM apps WHERE job_id=?", (jid,), True)["id"]
    snapshot = q(lookup, (aid,), True)
    A.ex("UPDATE users SET parent_email=? WHERE id=?", ("parent@t.test", snapshot["user_id"]))
    applicant.post(f"/apps/{aid}/withdraw")
    sent.clear()

    # Keep the database current while the employer sees an earlier snapshot.
    monkeypatch.setattr(A, "q", lambda sql, a=(), one=False: snapshot if sql == lookup else q(sql, a, one))
    result = employer.post(f"/employer/app/{aid}", {"status": A.STATUSES[3]})

    assert result.location == f"/employer/job/{jid}/applicants"
    assert q("SELECT status FROM apps WHERE id=?", (aid,), True)["status"] == A.WITHDRAWN
    assert not sent


def test_pwa(client, mod):
    c = client()
    m = c.get("/manifest.webmanifest"); data = json.loads(m.get_data(as_text=True))
    assert m.status_code == 200 and "manifest" in m.mimetype and data["start_url"].startswith("/") and data["icons"]
    sw = c.get("/sw.js"); js = sw.get_data(as_text=True)
    assert sw.status_code == 200 and "javascript" in sw.mimetype and "/offline" in js
    assert "/me" not in js and "/chat" not in js                                                     # לא שומר דפים אישיים
    assert c.get("/offline").status_code == 200
    home = c.get("/").get_data(as_text=True) + mod.SITE_JS
    assert 'rel="manifest"' in home and "serviceWorker" in home and 'id="tc" content="#020B10"' in home and data["theme_color"] == "#020B10"      # שורת המצב בצבע התפריט


def test_header_stays_on_scroll(client):
    """המחלקה sc שייכת לאנימציה ישנה עם opacity:0, ואסור לשים אותה על התפריט העליון."""
    assert "classList.toggle('sc'" not in client().get("/").get_data(as_text=True)
