"""בדיקות לתהליכים שעוד לא נבדקו: פרופיל, שמירת משרות, דירוג, דיווח, איפוס סיסמה, מחיקת חשבון ועריכת משרות."""
import re, time

def _uid(mod, email): return mod.q("SELECT id FROM users WHERE email=?", (email,), True)["id"]

def test_profile_save_and_validation(client, make, mod):
    e = make.user(age=16); c = client().login(e, "teen")
    ok = dict(name="יעל", age="17", city="חיפה", skills="אנגלית טובה", experience="", bio="")
    c.post("/me", ok)
    u = mod.q("SELECT name, age, skills FROM users WHERE email=?", (e,), True)
    assert (u["name"], u["age"], u["skills"]) == ("יעל", 17, "אנגלית טובה")
    c.post("/me", {**ok, "age": "30"})
    assert mod.q("SELECT age FROM users WHERE email=?", (e,), True)["age"] == 17        # גיל מחוץ לטווח לא נשמר
    assert c.get("/me").status_code == 200

def test_fav_toggle(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid)
    e = make.user(); c = client().login(e, "teen"); u = _uid(mod, e)
    c.post(f"/fav/{jid}"); assert mod.q("SELECT 1 FROM favs WHERE user_id=? AND job_id=?", (u, jid), True)
    c.post(f"/fav/{jid}"); assert not mod.q("SELECT 1 FROM favs WHERE user_id=? AND job_id=?", (u, jid), True)
    c.post("/fav/999999"); assert not mod.q("SELECT 1 FROM favs WHERE user_id=? AND job_id=999999", (u,), True)   # משרה שלא קיימת

def test_rating_only_after_applying(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid)
    e = make.user(age=17); c = client().login(e, "teen"); u = _uid(mod, e)
    c.post(f"/rate/{jid}", {"stars": "5", "comment": "מקום מעולה"})
    assert not mod.q("SELECT 1 FROM ratings WHERE user_id=?", (u,), True)
    c.post(f"/apply/{jid}", {"message": "היי, אשמח לעבוד אצלכם"})
    c.post(f"/rate/{jid}", {"stars": "9", "comment": "מקום מעולה"})
    assert mod.q("SELECT stars FROM ratings WHERE user_id=?", (u,), True)["stars"] == 5

def test_report_hides_unverified_job(client, make, mod, sent):
    _, uid = make.employer(verified=0); jid = make.job(uid)
    client().login(make.user(), "teen").post(f"/report/{jid}", {"reason": "חשוד"})
    assert mod.q("SELECT approved FROM jobs WHERE id=?", (jid,), True)["approved"] == 0
    assert client().get(f"/job/{jid}").status_code == 404

def test_password_reset_flow(client, make, mod, sent):
    e = make.user(); mod.ex("DELETE FROM hits")
    sent.clear(); client(ip="10.7.0.1").post("/forgot", {"email": e}); time.sleep(.3)
    link = re.search(r"/reset/(\S+)", [m for m in sent if m[0] == e][0][2]).group(1)
    c = client(ip="10.7.0.2")
    assert c.get("/reset/" + link).status_code == 200
    c.post("/reset/" + link, {"pw": "newpassword9"})
    pw = mod.q("SELECT pw FROM users WHERE email=?", (e,), True)["pw"]
    assert mod.check_password_hash(pw, "newpassword9")
    r = c.get("/reset/" + link); assert r.status_code == 302                       # הקישור לא עובד פעם שנייה

def test_account_delete_removes_everything(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid)
    e = make.user(age=17); c = client().login(e, "teen"); u = _uid(mod, e)
    c.post(f"/apply/{jid}", {"message": "היי, אשמח לעבוד אצלכם"}); c.post(f"/fav/{jid}"); c.post("/alerts", {"city": "חיפה", "jtype": ""})
    c.post("/account", {"pw": "wrong-password"})
    assert mod.q("SELECT 1 FROM users WHERE id=?", (u,), True)
    c.post("/account", {"pw": "kelev-gesher-7"})
    for t, col in (("users", "id"), ("apps", "user_id"), ("favs", "user_id"), ("alerts", "user_id"), ("otps", "uid")):
        assert not mod.q(f"SELECT 1 FROM {t} WHERE {col}=?", (u,), True), t
    # מעסיק שמוחק חשבון: המשרות שלו והמועמדויות אליהן נמחקות
    client().login(biz, "employer").post("/account", {"pw": "kelev-gesher-7"})
    assert not mod.q("SELECT 1 FROM jobs WHERE id=?", (jid,), True)
    assert not mod.q("SELECT 1 FROM employers WHERE user_id=?", (uid,), True)

def test_employer_edit_and_toggle(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid); c = client(ip="10.8.0.1").login(biz, "employer")
    assert c.get(f"/employer/job/{jid}").status_code == 200
    c.post(f"/employer/job/{jid}/toggle"); assert mod.q("SELECT active FROM jobs WHERE id=?", (jid,), True)["active"] == 0
    c.post(f"/employer/job/{jid}/toggle"); assert mod.q("SELECT active FROM jobs WHERE id=?", (jid,), True)["active"] == 1
    other, _ = make.employer(); o = client().login(other, "employer")
    o.post(f"/employer/job/{jid}/toggle"); assert mod.q("SELECT active FROM jobs WHERE id=?", (jid,), True)["active"] == 1   # מעסיק אחר לא יכול
    assert o.get(f"/employer/job/{jid}").status_code == 404
    assert c.get("/employer").status_code == 200

def _edited_job(mod):
    return dict(title="מלצרות במשמרת בוקר", city="חיפה", jtype=mod.TYPES[5], wage="40",
                min_age="16", start_h="9", end_h="15", duration=mod.DURS[0],
                description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="")


def test_owned_job_edit_returns_to_moderation(client, make, mod, sent):
    biz, uid = make.employer()
    jid = make.job(uid)
    data = _edited_job(mod)
    r = client().login(biz, "employer").post(f"/employer/job/{jid}", data)
    assert r.status_code == 302 and r.headers["Location"] == "/employer"
    row = mod.q("SELECT title, approved FROM jobs WHERE id=?", (jid,), True)
    assert (row["title"], row["approved"]) == (data["title"], 0)
    assert any(data["title"] in body for _, _, body in sent)


def test_job_edit_stops_if_save_updates_no_row(client, make, mod, sent, monkeypatch):
    biz, uid = make.employer()
    jid = make.job(uid)
    original = dict(mod.q("SELECT * FROM jobs WHERE id=?", (jid,), True))
    monkeypatch.setattr(mod, "ex_n", lambda sql, args: 0)
    reviewed = []
    monkeypatch.setattr(mod, "ai_review", lambda *args: reviewed.append(args))
    r = client().login(biz, "employer").post(f"/employer/job/{jid}", _edited_job(mod))
    assert r.status_code == 404
    assert dict(mod.q("SELECT * FROM jobs WHERE id=?", (jid,), True)) == original
    assert not reviewed and not sent


def test_logout(client, make):
    c = client().login(make.user(), "teen"); assert c.get("/me").status_code == 200
    c.post("/logout"); assert c.get("/me").status_code == 302

def test_unpaid_employer_cannot_post(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", True)
    biz, uid = make.employer(); mod.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    c = client().login(biz, "employer")
    assert c.get("/employer/job/0").status_code == 200          # 11.9: המשרה הראשונה בחינם
    make.job(uid)
    r = c.get("/employer/job/0")                                # מהמשרה השנייה: צריך לשלם
    assert r.status_code == 302 and "/employer/pay" in r.headers["Location"]
    monkeypatch.setattr(mod, "FIRST_JOB_FREE", False); mod.ex("DELETE FROM jobs WHERE employer_id=?", (uid,))
    assert "/employer/pay" in c.get("/employer/job/0").headers.get("Location", "")    # אפשר לכבות את "הראשונה בחינם"
