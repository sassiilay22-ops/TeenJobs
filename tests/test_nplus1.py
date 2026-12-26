"""N+1: מספר השאילתות של משימות הרקע ושל מחיקת עסק לא גדל עם מספר השורות."""
import time
import pytest

@pytest.fixture
def count(mod, monkeypatch):
    log = []
    orig = mod._run
    monkeypatch.setattr(mod, "_run", lambda sql, a=(): (log.append(sql), orig(sql, a))[1])
    return log

def _seed(mod, make, n, old):
    _, uid = make.employer()
    jids = [make.job(uid, title="משרה %d" % i) for i in range(n)]
    for i, jid in enumerate(jids):
        t = make.user(); tid = mod.q("SELECT id FROM users WHERE email=?", (t,), True)["id"]
        mod.ex("INSERT INTO apps(user_id,job_id,message,status,created,nudge) VALUES(?,?,?,?,?,0)", (tid, jid, "היי", "התקבלה", old))
        if i % 2: mod.ex("INSERT INTO messages(app_id,sender_id,body,t) VALUES((SELECT MAX(id) FROM apps),?,?,?)", (uid, "שלום", time.time()))
        mod.ex("INSERT INTO favs(user_id,job_id) VALUES(?,?)", (tid, jid))
        mod.ex("INSERT INTO drafts(token,data,created) VALUES(?,?,?)", ("d%d_%d" % (uid, i), "{}", old))
    mod.ex("UPDATE jobs SET renewed=? WHERE employer_id=?", (int(time.time()) - 40 * mod.DAY, uid))
    return uid, jids

def _queries(mod, make, count, n, fn):
    old = "2020-01-01 00:00:00"
    uid, jids = _seed(mod, make, n, old)
    del count[:]
    with mod.app.test_request_context(): fn(uid)
    return len(count), uid, jids

@pytest.mark.parametrize("name", ["stale_jobs", "nudge_apps", "purge_drafts", "purge_employer"])
def test_constant_queries(mod, make, count, name, email_site):
    fns = {"stale_jobs": lambda uid: mod.stale_jobs(), "nudge_apps": lambda uid: mod.nudge_apps(),
           "purge_drafts": lambda uid: mod.purge_drafts(), "purge_employer": lambda uid: mod.purge_jobs("employer_id=?", (uid,))}
    small, _, _ = _queries(mod, make, count, 2, fns[name])
    big, uid, jids = _queries(mod, make, count, 12, fns[name])
    assert big == small, (name, small, big)

def test_batched_jobs_still_do_the_work(mod, make, count, email_site):
    uid, jids = _seed(mod, make, 4, "2020-01-01 00:00:00")
    ctx = mod.app.test_request_context(); ctx.push()
    mod.stale_jobs()
    assert all(mod.q("SELECT stale_sent FROM jobs WHERE id=?", (j,), True)["stale_sent"] for j in jids)
    mod.nudge_apps()
    nudges = [r["nudge"] for r in mod.q("SELECT a.nudge FROM apps a WHERE a.job_id IN (%s) ORDER BY a.id" % ",".join("?" * 4), tuple(jids))]
    assert nudges == [1, 2, 1, 2]          # המעסיק ענה בצ'אט למועמדויות 2 ו-4
    mod.purge_drafts()
    assert not mod.q("SELECT 1 FROM drafts WHERE token LIKE ?", ("d%d_%%" % uid,), True)
    mod.purge_jobs("employer_id=?", (uid,))
    assert not mod.q("SELECT 1 FROM jobs WHERE employer_id=?", (uid,), True)
    assert not mod.q("SELECT 1 FROM apps WHERE job_id IN (%s)" % ",".join("?" * 4), tuple(jids), True)
    assert not mod.q("SELECT 1 FROM favs WHERE job_id IN (%s)" % ",".join("?" * 4), tuple(jids), True)
    ctx.pop()

def test_stat_flush_is_one_query(mod, count):
    with mod._ST_LOCK:
        mod._ST["c"] = {("2026-12-24", "k%d" % i): 1 for i in range(50)}
    del count[:]
    mod.stat_flush(force=True)
    assert len(count) == 1
    assert mod.q("SELECT n FROM stats WHERE d='2026-12-24' AND k='k7'", (), True)["n"] == 1
