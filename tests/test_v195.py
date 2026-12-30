"""19.5: צ'אט חי בלי מייל על כל הודעה, טיוטה שלא נועלת את אזור העסק, עבודה שחוזרת בתאריך חדש, סגירת שיחה מסוכנת, עדכון להורה ולמעסיק."""
import time
import pytest

H = "http://localhost"
@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H); monkeypatch.setattr(mod, "il_hour", lambda: 7)
def loc(r): return r.headers["Location"].replace(H, "")
def to(sent, e): return [m for m in sent if m[0] == e]

@pytest.fixture
def P(client, make, mod):
    class P: pass
    p = P(); p.biz, p.buid = make.employer(); p.job = make.job(p.buid); p.teen = make.user(name="נועה"); p.mom = f"mom{p.job}@{p.buid}.test"
    p.tid = mod.q("SELECT id FROM users WHERE email=?", (p.teen,), True)["id"]; mod.ex("UPDATE users SET parent_email=?, bio='אוהבת לאפות עוגות' WHERE id=?", (p.mom, p.tid))
    mod.ex("INSERT INTO apps(user_id,job_id,status,told) VALUES(?,?,?,1)", (p.tid, p.job, mod.STATUSES[2])); p.aid = mod.q("SELECT id FROM apps WHERE job_id=? AND user_id=?", (p.job, p.tid), True)["id"]
    p.c = client(ip=f"10.195.0.{p.job % 250}").login(p.teen, "teen"); p.b = client(ip=f"10.195.1.{p.job % 250}").login(p.biz, "employer"); p.adm = client().login(None, admin=True)
    p.say = lambda c, t: c.post(f"/chat/{p.aid}", {"body": t, "ajax": "1"}); return p

# ---------- צ'אט ----------
def test_live_chat_sends_no_mail_per_message(P, sent, mod):
    sent.clear(); P.say(P.b, "שלום, מתי נוח לך?"); assert len(to(sent, P.teen)) == 1      # לא בשיחה: מייל
    P.c.get(f"/chat/{P.aid}"); sent.clear()
    for i in range(6):
        assert P.say(P.c, f"אפשר ביום {i}").status_code == 200; P.b.get(f"/chat/{P.aid}?after=0"); P.say(P.b, f"בסדר גמור {i}"); P.c.get(f"/chat/{P.aid}?after=0")
    assert not sent

def test_unread_after_leaving_still_gets_one_mail(P, sent, mod):
    mod.ex("UPDATE messages SET told=1")      # הודעות שנשארו מבדיקות אחרות
    P.c.get(f"/chat/{P.aid}"); sent.clear(); P.say(P.b, "הודעה ראשונה"); P.say(P.b, "הודעה שנייה"); assert not sent
    mod.chat_mails(); assert not sent
    mod.chat_mails(time.time() + 400); assert len(to(sent, P.teen)) == 1 and f"/chat/{P.aid}" in sent[0][2]; mod.chat_mails(time.time() + 900); assert len(sent) == 1

def test_three_dangerous_messages_close_the_chat(P, sent, mod):
    bad = "אל תספר להורים"; sent.clear()
    for _ in range(2): assert P.say(P.b, bad).status_code == 400
    assert P.say(P.b, "נתראה ביום ראשון").status_code == 200
    r = P.say(P.b, bad); assert "סגר את השיחה" in r.json["err"] and mod.q("SELECT shut FROM apps WHERE id=?", (P.aid,), True)["shut"] == 1
    assert P.say(P.b, "שלום").status_code == 400 and [m for m in sent if "נסגרה אוטומטית" in m[1]] and mod.q("SELECT 1 FROM cases WHERE app_id=? AND reason LIKE ?", (P.aid, "%3 הודעות%"), True)

# ---------- טיוטה ----------
def test_draft_does_not_lock_the_dashboard(P, client, mod):
    with P.b.c.session_transaction() as s: s["draft"] = "drf195"
    mod.ex("INSERT INTO drafts(token, data) VALUES('drf195', ?)", ('{"title": "מלצרות לערב חג", "day": []}',))
    assert loc(P.b.get("/employer")) == "/employer/job/0"; r = P.b.get("/employer"); assert r.status_code == 200 and "מלצרות לערב חג" in r.text and "/employer/draft/del" in r.text and f"/employer/job/{P.job}/applicants" in r.text
    assert "מלצרות לערב חג" in P.b.get("/employer/job/0").text; P.b.post("/employer/draft/del"); assert "מלצרות לערב חג" not in P.b.get("/employer").text and not mod.q("SELECT 1 FROM drafts WHERE token='drf195'")

# ---------- עבודה שחוזרת בתאריך חדש ----------
def test_redated_job_is_a_new_round(P, sent, mod):
    day = lambda n: mod.il_day(time.time() + n * 86400); mod.ex("UPDATE jobs SET on_date=?, duration=?, active=0 WHERE id=?", (day(-3), mod.DURS[1], P.job)); mod.ex("UPDATE apps SET status=?, hired=1 WHERE id=?", (mod.STATUSES[3], P.aid))
    j = mod.q("SELECT * FROM jobs WHERE id=?", (P.job,), True); sent.clear()
    r = P.b.post(f"/employer/job/{P.job}", dict(title=j["title"], city=j["city"], jtype=j["jtype"], wage="40", wage_period="hour", min_age="16", start_h="9", end_h="15", days_per_week="2", duration=mod.DURS[1], on_date=day(5), description=j["description"], requirements="", no_exp="on", vac="on", sat="on"))
    assert r.status_code == 302 and mod.q("SELECT on_date FROM jobs WHERE id=?", (P.job,), True)["on_date"] == day(5); assert not to(sent, P.teen) and not to(sent, P.mom)
    mod.ex("UPDATE jobs SET approved=1, active=1 WHERE id=?", (P.job,)); assert "משמרות קרובות" not in P.c.get("/me").text
    h = P.c.get(f"/job/{P.job}").text; assert f'action="/apply/{P.job}"' in h and f'action="/rate/{P.job}"' in h
    P.c.post(f"/apply/{P.job}", {"message": ""}); a = mod.q("SELECT status, rem, hired FROM apps WHERE id=?", (P.aid,), True); assert a["status"] == mod.STATUSES[0] and not a["rem"] and a["hired"] == 1

def test_finished_work_is_not_cancelled(P, sent, mod):
    mod.ex("UPDATE apps SET rem=2, status=? WHERE id=?", (mod.STATUSES[3], P.aid)); sent.clear(); P.b.post(f"/employer/job/{P.job}/delete"); assert not to(sent, P.teen) and not to(sent, P.mom)

# ---------- מי עוד צריך לדעת ----------
def test_filled_tells_parent_of_invited(P, sent, mod, make):
    o = make.user(); mod.ex("INSERT INTO apps(user_id,job_id,status) SELECT id,?,? FROM users WHERE email=?", (P.job, mod.STATUSES[3], o)); sent.clear()
    P.b.post(f"/employer/job/{P.job}/filled"); assert len(to(sent, P.teen)) == 1 and len(to(sent, P.mom)) == 1 and "הראיון כבר לא בתוקף" in to(sent, P.mom)[0][2] and not to(sent, o)

def test_ban_teen_tells_employer(P, sent):
    sent.clear(); P.adm.post("/admin", {"act": "ban", "id": str(P.tid)}); m = to(sent, P.biz); assert len(m) == 1 and "כבר לא פעיל" in m[0][2] and "נחסם" not in m[0][2]

def test_withdrawn_profile_is_hidden(P):
    u = f"/employer/job/{P.job}/applicants"; assert "אוהבת לאפות" in P.b.get(u).text; P.c.post(f"/apps/{P.aid}/withdraw"); h = P.b.get(u).text; assert "אוהבת לאפות" not in h and "המועמדות בוטלה" in h and "גיל <b>" not in h

def test_views_count_only_my_jobs(P, mod):
    mod.ex("INSERT INTO stats(d,k,n) VALUES(?,?,7)", (mod.il_day(), f"jv:{P.job}")); mod.ex("INSERT INTO stats(d,k,n) VALUES(?,'jv:99999',5)", (mod.il_day(),)); assert "<b>7</b> צפיות" in P.b.get("/employer").text
