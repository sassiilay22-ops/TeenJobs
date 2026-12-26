"""9.6: משרות ישנות יורדות לבד (אחרי שאלה למעסיק), ומועמדויות בלי תשובה מקבלות תזכורת.
מסד הבדיקות משותף לכל הבדיקות, אז כל בדיקה מסתכלת רק על המיילים שנשלחו לאנשים שהיא עצמה יצרה."""
import re, time

DAY = 86400


def _job(make, mod, name):
    biz, uid = make.employer(business=name); jid = make.job(uid)
    mod.ex("UPDATE jobs SET approved=1, active=1 WHERE id=?", (jid,))
    with mod.app.test_request_context(): mod.job_live(jid)       # כמו כשמשרה עולה לאוויר
    return biz, uid, jid

def _j(mod, jid): return mod.q("SELECT active, renewed, stale_sent FROM jobs WHERE id=?", (jid,), True)

def _run(mod, fn, days):
    with mod.app.test_request_context(): fn(now=time.time() + days * DAY)

def _to(sent, who, word): return [b for to, s, b in sent if to == who and word in s]


def test_old_job_asks_then_hides_then_keep_link_restores(client, make, mod, sent):
    biz, uid, jid = _job(make, mod, "בית הקפה הישן")
    _run(mod, mod.stale_jobs, 10); assert not _to(sent, biz, "עדיין רלוונטית")                 # 10 ימים: כלום
    _run(mod, mod.stale_jobs, 31); ask = _to(sent, biz, "עדיין רלוונטית"); assert len(ask) == 1
    _run(mod, mod.stale_jobs, 33); assert _j(mod, jid)["active"] == 1 and len(_to(sent, biz, "עדיין רלוונטית")) == 1
    _run(mod, mod.stale_jobs, 39); assert _j(mod, jid)["active"] == 0                           # לא ענה: ירדה
    assert _to(sent, biz, "הורדה מהאתר")
    link = re.search(r"/job/keep/\S+", ask[0]).group(0)
    assert client().get(link).status_code == 302                                               # בלי להתחבר
    j = _j(mod, jid); assert j["active"] == 1 and j["stale_sent"] is None and j["renewed"] >= time.time() - 60
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (jid,))
    client().get("/job/keep/garbage"); assert _j(mod, jid)["active"] == 0                     # קישור מזויף לא עושה כלום
    mod.ex("UPDATE jobs SET active=1 WHERE id=?", (jid,))


def test_old_jobs_from_before_update_start_fresh(make, mod, sent):
    biz, uid = make.employer(business="משרה מלפני העדכון"); jid = make.job(uid)
    mod.ex("UPDATE jobs SET approved=1, active=1, renewed=NULL, stale_sent=NULL WHERE id=?", (jid,))
    _run(mod, mod.stale_jobs, 400)                       # גם אם המשרה ישנה מאוד: לא שולחים מיד, השעון מתחיל עכשיו
    assert not _to(sent, biz, "עדיין רלוונטית") and _j(mod, jid)["renewed"] and _j(mod, jid)["active"] == 1


def test_keep_requires_current_job_identity(client, make, mod, sent):
    biz, _, jid = _job(make, mod, "משרה עם קישור חידוש")
    _run(mod, mod.stale_jobs, 31)
    link = re.search(r"/job/keep/\S+", _to(sent, biz, "עדיין רלוונטית")[0]).group(0)
    c = client()
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (jid,))
    before = dict(_j(mod, jid))

    legacy = mod._keep_ser().dumps(jid)
    assert c.get(f"/job/keep/{legacy}").location == "/employer"
    assert dict(_j(mod, jid)) == before

    # A signed link with a stale identity must leave the current row untouched.
    mod.ex("UPDATE jobs SET renewal_nonce=? WHERE id=?", ("different-identity", jid))
    assert c.get(link).location == "/"
    assert dict(_j(mod, jid)) == before


def test_unanswered_application_reminders(client, make, mod, sent):
    biz, uid, jid = _job(make, mod, "פיצה ליד הים")
    e = make.user(name="עומר", age=16)
    client(ip="10.96.0.1").login(e, "teen").post(f"/apply/{jid}", {"message": "אשמח לעבוד אצלכם"})
    assert mod.q("SELECT nudge FROM apps WHERE job_id=?", (jid,), True)["nudge"] == 0
    _run(mod, mod.nudge_apps, 1); assert not _to(sent, biz, "מחכים לתשובה")
    _run(mod, mod.nudge_apps, 4); m = _to(sent, biz, "מחכים לתשובה"); assert len(m) == 1 and f"/employer/job/{jid}/applicants" in m[0]
    _run(mod, mod.nudge_apps, 5); assert len(_to(sent, biz, "מחכים לתשובה")) == 1             # רק פעם אחת
    assert not _to(sent, e, "עדכון על המועמדות")
    _run(mod, mod.nudge_apps, 15); assert len(_to(sent, e, "עדכון על המועמדות")) == 1
    _run(mod, mod.nudge_apps, 30); assert len(_to(sent, e, "עדכון על המועמדות")) == 1


def test_answered_applications_get_no_reminder(client, make, mod, sent):
    biz, uid, jid = _job(make, mod, "מאפייה בעיר")
    e1, e2 = make.user(name="שירה", age=16), make.user(name="איתי", age=17)
    for i, e in enumerate((e1, e2)): client(ip=f"10.96.0.{10+i}").login(e, "teen").post(f"/apply/{jid}", {"message": ""})
    a1, a2 = [r["id"] for r in mod.q("SELECT id FROM apps WHERE job_id=? ORDER BY id", (jid,))]
    mod.ex("UPDATE apps SET status='זימון לראיון' WHERE id=?", (a1,))                            # ענה בסטטוס
    mod.ex("INSERT INTO messages(app_id, sender_id, body, t, seen) VALUES(?,?,?,?,0)", (a2, uid, "היי", time.time()))   # ענה בצ'אט
    _run(mod, mod.nudge_apps, 20)
    assert not _to(sent, biz, "מחכים לתשובה") and not _to(sent, e1, "עדכון") and not _to(sent, e2, "עדכון")


def test_old_applications_are_not_nudged(make, mod, sent):
    biz, uid, jid = _job(make, mod, "חנות ותיקה")
    e = make.user(name="נגה", age=15); tu = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    mod.ex("INSERT INTO apps(user_id, job_id, message) VALUES(?,?,?)", (tu, jid, ""))             # מועמדות מלפני העדכון (nudge ריק)
    _run(mod, mod.nudge_apps, 60)
    assert not _to(sent, biz, "מחכים לתשובה") and not _to(sent, e, "עדכון")


def test_toggle_back_on_restarts_clock(client, make, mod):
    biz, uid, jid = _job(make, mod, "גלידריה")
    mod.ex("UPDATE jobs SET active=0, renewed=1, stale_sent=5 WHERE id=?", (jid,))
    c = client(ip="10.96.0.20").login(biz, "employer"); c.post(f"/employer/job/{jid}/toggle")
    j = _j(mod, jid); assert j["active"] == 1 and j["stale_sent"] is None and j["renewed"] > 1000
