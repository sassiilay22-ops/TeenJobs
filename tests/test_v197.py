"""19.7–19.8: מתחת לגיל 16 חייבים אימייל של הורה, וההורה מאשר בלחיצה לפני ההגשה הראשונה."""
import re
import pytest

H = "http://localhost"
@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H)

def _kid(client, make, mod, age, n):
    _, uid = make.employer(); j = make.job(uid, min_age=14); e = make.user(age=age); u = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    return client(ip=f"10.197.0.{n}").login(e, "teen"), j, u, lambda: mod.q("SELECT 1 FROM apps WHERE user_id=?", (u,), True)
F = {"name": "נועה", "city": "חיפה", "skills": "", "experience": "", "bio": ""}

def test_under_16_needs_a_parent(client, make, mod, sent):
    c, j, u, applied = _kid(client, make, mod, 15, 1); h = c.get(f"/job/{j}").text; assert "אימייל של הורה לפני שמגישים" in h and f'action="/apply/{j}"' not in h
    r = c.post(f"/apply/{j}", {"message": "אשמח לעבוד אצלכם"}); assert r.headers["Location"].endswith("/me#edit") and not applied()
    r = c.post("/me", F); assert r.status_code == 400 and "צריך לכתוב אימייל של הורה" in r.text; sent.clear()
    r = c.post("/me", {**F, "parent_email": "mom197@t.test"}); assert r.headers["Location"].endswith(f"/job/{j}#apply") and "מחכים לאישור של ההורה" in c.get(f"/job/{j}").text      # חוזרים למשרה
    m = [x for x in sent if x[0] == "mom197@t.test"]; assert len(m) == 1 and "מתחת לגיל 16" in m[0][2]
    c.post(f"/apply/{j}", {"message": "אשמח לעבוד אצלכם"}); assert not applied(); ok = re.search(r"/parent/ok/\S+", m[0][2]).group(0); g = client(); h = g.get(ok).text
    assert "אני ההורה ואני מאשר" in h and "נועה" in h and 'href="/terms"' in h and not mod.q("SELECT parent_ok FROM users WHERE id=?", (u,), True)["parent_ok"]      # פתיחת הקישור לבד לא מאשרת
    sent.clear(); g.post(ok); g.post(ok); assert mod.q("SELECT parent_ok FROM users WHERE id=?", (u,), True)["parent_ok"] == mod.il_day() and len([x for x in sent if "ההורה אישר" in x[1]]) == 1
    assert "אשמח לעבוד אצלכם" in c.get(f"/job/{j}").text; c.post(f"/apply/{j}", {"message": ""}); assert applied()      # מה שנכתב נשמר עד האישור
    l = re.search(r"/parent/stop/\S+", m[0][2]).group(0); assert "מתחת לגיל 16" in client().get(l).text; client().post(l); mod.ex("DELETE FROM apps WHERE user_id=?", (u,))
    c.post(f"/apply/{j}", {"message": ""}); assert not applied(); r = c.post("/me", {**F, "parent_email": "mom197@t.test"}); assert r.status_code == 400 and "דברו עם ההורים" in r.text

def test_first_profile_save_counts_the_new_birth_date(client, make, mod):
    c, j, u, _ = _kid(client, make, mod, 15, 2); mod.ex("UPDATE users SET born=NULL, age=NULL WHERE id=?", (u,)); assert "חובה מתחת לגיל 16" in c.get("/me").text
    y = int(mod.il_day()[:4]); b = lambda n: {**F, "bd": "1", "bm": "1", "by": str(y - n)}; r = c.post("/me", b(15)); assert r.status_code == 400 and not mod.q("SELECT born FROM users WHERE id=?", (u,), True)["born"]
    assert c.post("/me", b(17)).status_code == 302

def test_from_16_it_is_optional(client, make, mod):
    c, j, u, applied = _kid(client, make, mod, 16, 3); assert "אימייל של הורה (לא חובה)" in c.get("/me").text and c.post("/me", F).status_code == 302; c.post(f"/apply/{j}", {"message": ""}); assert applied()

def test_english(client, make, mod):
    c, j, u, _ = _kid(client, make, mod, 14, 4); c.lang("en"); assert "Under 16, you need to add a parent" in c.get(f"/job/{j}").text and "Under 16, you can apply only after" in c.get("/me").text and "Under 16, you must add" in c.get("/terms").text

def _ok(mod, u): return mod.q("SELECT parent_ok FROM users WHERE id=?", (u,), True)["parent_ok"]
def test_new_address_needs_a_new_approval(client, make, mod, sent):
    c, j, u, applied = _kid(client, make, mod, 14, 5); sent.clear(); c.post("/me", {**F, "parent_email": "a198@t.test"}); old = re.search(r"/parent/ok/\S+", sent[-1][2]).group(0); client().post(old); assert _ok(mod, u)
    c.post("/me", {**F, "bio": "אוהבת לאפות", "parent_email": "a198@t.test"}); assert _ok(mod, u)      # שמירה רגילה לא מבטלת
    c.post("/me", {**F, "parent_email": "b198@t.test"}); assert not _ok(mod, u); client().post(old); assert not _ok(mod, u)      # הקישור הישן לא מאשר כתובת אחרת
    new = re.search(r"/parent/ok/\S+", sent[-1][2]).group(0); client().post(new); assert _ok(mod, u); stop = re.search(r"/parent/stop/\S+", sent[-2][2]).group(0); client().post(stop); assert not _ok(mod, u); client().post(new); assert not _ok(mod, u)
    assert client().post("/parent/ok/xxx").status_code == 302

def test_resend_is_limited(client, make, mod, sent):
    c, j, u, _ = _kid(client, make, mod, 15, 6); mod.ex("UPDATE users SET parent_email='old198@t.test' WHERE id=?", (u,)); assert 'action="/me/parent"' in c.get("/me").text and 'action="/me/parent"' in c.get(f"/job/{j}").text; sent.clear()
    for _ in range(6): c.post("/me/parent")
    assert len([x for x in sent if x[0] == "old198@t.test"]) == 3; r = c.post("/me", {**F, "parent_email": "x198@t.test"}); assert "כבר שלחנו היום" in c.get(r.headers["Location"]).text and not [x for x in sent if x[0] == "x198@t.test"]

def test_older_teens_are_not_asked(client, make, mod, sent):
    c, j, u, applied = _kid(client, make, mod, 17, 7); sent.clear(); c.post("/me", {**F, "parent_email": "m198@t.test"}); assert "/parent/ok/" not in sent[-1][2] and "/parent/stop/" in sent[-1][2]; c.post(f"/apply/{j}", {"message": ""}); assert applied()
    assert "/me/parent" not in c.get("/me").text; sent.clear(); c.post("/me/parent"); assert not sent

def test_waiting_in_english(client, make, mod):
    c, j, u, _ = _kid(client, make, mod, 15, 8); mod.ex("UPDATE users SET parent_email='e198@t.test' WHERE id=?", (u,)); c.lang("en")
    for x in ("/me", f"/job/{j}"): assert "Send the email to my parent again" in c.get(x).text
    with mod.app.test_request_context(): t = mod._parent_ok_ser().dumps([u, "e198@t.test"])
    h = client().lang("en").get(f"/parent/ok/{t}").text; assert "I am the parent and I approve" in h and "parent or guardian of" in h
