"""9.9: מסנן צ'אט, עדכון להורה, מונה תנועה ומיילים, שמירה זמנית לאורחים, צ'אט חסכוני והעברת נתונים בין מסדים."""
import sqlite3, time
import pytest


def _chat(mod, make, client):
    e, emp_uid = make.employer(business="פיצה בדיקה")
    jid = make.job(emp_uid)
    t = make.user(name="יעל", age=16)
    tid = mod.q("SELECT id FROM users WHERE email=?", (t,), True)["id"]
    aid = mod.ex("INSERT INTO apps(user_id, job_id, message, status) VALUES(?,?,?,?)", (tid, jid, "", mod.STATUSES[0]))
    return client(ip="10.99.1.%d" % (aid % 250)).login(t, "teen"), client(ip="10.99.2.%d" % (aid % 250)).login(e, "employer"), aid, tid, jid


@pytest.mark.parametrize("msg,kind", [
    ("אפשר להתקשר אליי 052-123-4567", "contact"), ("הטלפון שלי 0521234567", "contact"), ("+972 52 123 4567", "contact"),
    ("כתבי לי ל test@gmail.com", "contact"), ("בואי לוואטסאפ wa.me/972521234567", "contact"),
    ("אל תספרי להורים שלך על זה", "risk"), ("תשלחי לי תמונה שלך", "risk"), ("שזה יישאר בינינו", "risk"),
    ("תעבירי לי 200 ₪ דמי רישום", "risk"), ("בוא אליי הביתה לראיון", "risk"),
    ("אתה מטומטם", "rude"), ("יא זונה", "rude"), ("fuck this", "rude"),
    ("נתראה ב-12/12/2026 ב-16:00, השכר 45 ₪ לשעה", None), ("המשמרת 9:00-15:00, מספר עובדים 3", None),
    ("שלום, אפשר לבוא לראיון ביום שלישי?", None), ("צריך להביא תעודת זהות?", None), ("המזין של המערכת", None)])
def test_chat_check(mod, msg, kind):
    assert mod.chat_check(msg)[0] == kind


def test_blocked_message_not_saved_and_admin_told(client, make, mod, sent):
    teen, emp, aid, *_ = _chat(mod, make, client)
    r = emp.post(f"/chat/{aid}", {"body": "אל תספרי להורים, שזה יישאר בינינו", "ajax": "1"})
    assert r.status_code == 400 and "לא בטוחה" in r.get_json()["err"]
    assert not mod.q("SELECT 1 FROM messages WHERE app_id=?", (aid,), True)
    assert any(to == mod.ADMIN_EMAIL and "חשודה" in s for to, s, _ in sent)
    r = teen.post(f"/chat/{aid}", {"body": "המספר שלי 054 765 4321", "ajax": "1"}); assert r.status_code == 400
    r = teen.post(f"/chat/{aid}", {"body": "תודה, אגיע מחר ב-16:00", "ajax": "1"}); assert r.status_code == 200
    assert mod.q("SELECT COUNT(*) c FROM messages WHERE app_id=?", (aid,), True)["c"] == 1


def test_poll_only_writes_when_needed(client, make, mod, monkeypatch):
    teen, emp, aid, *_ = _chat(mod, make, client)
    calls = []; real = mod.ex
    monkeypatch.setattr(mod, "ex", lambda sql, a=(): (calls.append(sql), real(sql, a))[1])
    teen.get(f"/chat/{aid}?after=0")
    assert not any("seen=1" in c for c in calls)            # אין הודעות חדשות – אין כתיבה
    emp.post(f"/chat/{aid}", {"body": "היי, מתי נוח לך?", "ajax": "1"}); calls.clear()
    assert teen.get(f"/chat/{aid}?after=0").get_json()["m"][0]["mine"] is False
    assert any("seen=1" in c for c in calls)


def test_parent_email_flow(client, make, mod, sent):
    teen, emp, aid, tid, jid = _chat(mod, make, client)
    r = teen.post("/me", {"name": "יעל", "age": "16", "city": "חיפה", "skills": "", "experience": "", "bio": "", "parent_email": "mom@t.test"})
    assert r.status_code == 302 and mod.q("SELECT parent_email FROM users WHERE id=?", (tid,), True)["parent_email"] == "mom@t.test"
    hello = [b for to, s, b in sent if to == "mom@t.test"]; assert hello and "/parent/stop/" in hello[0]
    sent.clear(); emp.post(f"/employer/app/{aid}", {"status": mod.STATUSES[1]})
    assert not [1 for to, *_ in sent if to == "mom@t.test"]          # "נצפתה" – לא מעדכנים הורה
    emp.post(f"/employer/app/{aid}", {"status": mod.STATUSES[2]})
    m = [(s, b) for to, s, b in sent if to == "mom@t.test"]; assert m and "ראיון" in m[0][0] and "פיצה בדיקה" in m[0][1]
    tok = m[0][1].split("/parent/stop/")[1].split()[0]
    x = client(); x.get("/parent/stop/" + tok)
    assert mod.q("SELECT parent_email FROM users WHERE id=?", (tid,), True)["parent_email"] == "mom@t.test"      # רק הלחיצה מסירה
    x.post("/parent/stop/" + tok)
    assert mod.q("SELECT parent_email FROM users WHERE id=?", (tid,), True)["parent_email"] is None
    r = teen.post("/me", {"name": "יעל", "age": "16", "city": "חיפה", "skills": "", "experience": "", "bio": "", "parent_email": "לא מייל"})
    assert mod.q("SELECT parent_email FROM users WHERE id=?", (tid,), True)["parent_email"] is None


def test_traffic_counter(client, mod):
    mod.stat_flush(force=True); today = mod.il_day()
    before = {r["k"]: r["n"] for r in mod.q("SELECT k, n FROM stats WHERE d=?", (today,))}
    c = client(ip="10.99.3.1")
    c.get("/", headers={"Referer": "https://www.google.com/search?q=x", "User-Agent": "Mozilla/5.0"})
    c.get("/jobs", headers={"Referer": "http://localhost/", "User-Agent": "Mozilla/5.0"})
    c.get("/", headers={"User-Agent": "Googlebot/2.1"})
    mod.stat("mail", 3)
    t = mod.admin_traffic()
    after = {r["k"]: r["n"] for r in mod.q("SELECT k, n FROM stats WHERE d=?", (today,))}
    d = lambda k: after.get(k, 0) - before.get(k, 0)
    assert d("views") == 2 and d("visits") == 1 and d("src:Google") == 1 and d("mail") == 3
    assert t["mail_today"] >= 3 and t["limit"] == mod.MAIL_DAY_LIMIT
    page = client().login(None, admin=True).get("/admin").get_data(as_text=True)
    assert "תנועה ומיילים" in page and "Google" in page


def test_guest_cache_keeps_own_csrf_token(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "CACHE_TTL", 60); mod._PC.clear()
    a, b = client(ip="10.99.4.1"), client(ip="10.99.4.2")
    with b.c.session_transaction() as s: s["t"] = "other-token"
    p1 = a.get("/jobs").get_data(as_text=True)
    p2 = b.get("/jobs").get_data(as_text=True)
    assert mod._PC                                            # הוגש מהזיכרון
    assert "other-token" in p2 and "'tok'" not in p2          # עם האסימון של הגולש השני
    e, uid = make.employer(); make.job(uid, title="משרה שנוספה עכשיו")
    assert "משרה שנוספה עכשיו" in b.get("/jobs").get_data(as_text=True)                # משרה חדשה מוחקת את הדפים השמורים מיד
    assert "משרה שנוספה עכשיו" in client().login(e).get("/jobs").get_data(as_text=True)   # מחוברים תמיד מקבלים דף חדש
    mod._PC.clear()


def test_copy_tables_between_databases(tmp_path, mod):
    src, dst = sqlite3.connect(tmp_path / "a.db"), sqlite3.connect(tmp_path / "b.db")
    for c in (src, dst): c.executescript(mod.SCHEMA)
    dst.execute("INSERT INTO settings(k,v) VALUES('grandfather_94','1')")
    src.execute("INSERT INTO users(id,email,pw,name) VALUES(5,'a@t.test','x','דנה')")
    src.execute("INSERT INTO settings(k,v) VALUES('grandfather_94','1')")
    src.execute("INSERT INTO hits(k,t) VALUES('x',1)"); src.commit()
    done = mod.copy_tables(src.cursor(), False, dst.cursor(), False); dst.commit()
    assert done["users"] == 1 and "hits" not in done
    assert dst.execute("SELECT email FROM users WHERE id=5").fetchone()[0] == "a@t.test"
    assert dst.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 1
    assert mod.copy_from_old_db() is None                     # בלי COPY_FROM_DATABASE_URL לא קורה כלום
