"""19.7: מתחת לגיל 16 חייבים אימייל של הורה כדי להגיש מועמדות."""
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
    r = c.post("/me", {**F, "parent_email": "mom197@t.test"}); assert r.headers["Location"].endswith(f"/job/{j}#apply") and "אשמח לעבוד אצלכם" in c.get(f"/job/{j}").text      # חוזרים למשרה, ומה שנכתב נשמר
    m = [x for x in sent if x[0] == "mom197@t.test"]; assert len(m) == 1 and "מתחת לגיל 16" in m[0][2] and "/terms#minors" in m[0][2]
    c.post(f"/apply/{j}", {"message": ""}); assert applied()
    l = re.search(r"/parent/stop/\S+", m[0][2]).group(0); assert "מתחת לגיל 16" in client().get(l).text; client().post(l); mod.ex("DELETE FROM apps WHERE user_id=?", (u,))
    c.post(f"/apply/{j}", {"message": ""}); assert not applied(); r = c.post("/me", {**F, "parent_email": "mom197@t.test"}); assert r.status_code == 400 and "דברו עם ההורים" in r.text

def test_first_profile_save_counts_the_new_birth_date(client, make, mod):
    c, j, u, _ = _kid(client, make, mod, 15, 2); mod.ex("UPDATE users SET born=NULL, age=NULL WHERE id=?", (u,)); assert "חובה מתחת לגיל 16" in c.get("/me").text
    y = int(mod.il_day()[:4]); b = lambda n: {**F, "bd": "1", "bm": "1", "by": str(y - n)}; r = c.post("/me", b(15)); assert r.status_code == 400 and not mod.q("SELECT born FROM users WHERE id=?", (u,), True)["born"]
    assert c.post("/me", b(17)).status_code == 302

def test_from_16_it_is_optional(client, make, mod):
    c, j, u, applied = _kid(client, make, mod, 16, 3); assert "אימייל של הורה (לא חובה)" in c.get("/me").text and c.post("/me", F).status_code == 302; c.post(f"/apply/{j}", {"message": ""}); assert applied()

def test_english(client, make, mod):
    c, j, u, _ = _kid(client, make, mod, 14, 4); c.lang("en"); assert "Under 16, you need to add a parent" in c.get(f"/job/{j}").text and "Under 16, this is required" in c.get("/me").text and "Under 16, you must add" in c.get("/terms").text
