"""19.3: עריכה קטנה לא מורידה משרה מהאתר, חיפוש חופשי מבין משפט רגיל, ומעסיק יודע למה המשרה שלו נדחתה."""
import re
import time
import pytest

H = "http://localhost"
@pytest.fixture(autouse=True)
def _site(mod, monkeypatch): monkeypatch.setattr(mod, "site", lambda: H)

TXT = "הגשה ללקוחות בבית קפה שכונתי ונעים"
def form(mod, **k):
    return {**dict(title="מלצרית לבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="9", end_h="15", day="ה", days_per_week="3",
                   duration=mod.DURS[0], description=TXT, requirements="", no_exp="1", vac="on", sat="on", phone="", address=""), **k}

@pytest.fixture
def biz(client, make, mod):
    """מעסיק עם משרה שעברה דרך הטופס ואושרה."""
    class B: pass
    b = B(); b.email, b.uid = make.employer(); b.c = client().login(b.email, "employer")
    b.c.post("/employer/job/0", form(mod)); b.id = mod.q("SELECT MAX(id) m FROM jobs WHERE employer_id=?", (b.uid,), True)["m"]
    b.row = lambda: mod.q("SELECT * FROM jobs WHERE id=?", (b.id,), True)
    b.reset = lambda: mod.ex("UPDATE jobs SET approved=1, active=1, hold=NULL WHERE id=?", (b.id,))
    b.save = lambda **k: b.c.post(f"/employer/job/{b.id}", form(mod, **k))
    b.reset(); return b

# ---------- עריכה ----------
def test_small_edits_keep_the_job_live(biz, sent, client):
    for k in ({}, {"wage": "45"}, {"end_h": "16"}, {"day": "ו"}, {"max_age": "19"}, {"description": TXT.replace(" ", "\r\n", 1)}, {"min_age": "17"}):
        biz.reset(); sent.clear(); biz.save(**k); assert biz.row()["approved"] == 1, k
        assert not [m for m in sent if "ממתינה לאישור" in m[1]], k
    assert "נשארת באתר" in biz.c.get("/employer").text and client().get(f"/job/{biz.id}").status_code == 200

def test_risky_edits_go_back_to_review(biz, sent, mod):
    for k in ({"title": "ברמנית לבית קפה"}, {"description": TXT + " מאוד"}, {"city": "אשדוד"}, {"phone": "50-123-4597"}, {"address": "הרצל 12"}, {"min_age": "15"}, {"wage": "90"},
              {"wage_period": "month", "wage": "9000"}, {"jtype": mod.TYPES[8]}):
        biz.reset(); biz.save(); biz.reset(); mod.ex("UPDATE jobs SET min_age=16, wage=40, title='מלצרית לבית קפה', description=?, city='חיפה', phone='', address='', wage_period='hour', jtype=? WHERE id=?", (TXT, mod.TYPES[5], biz.id))
        sent.clear(); mod.ex("DELETE FROM hits"); biz.save(**k); assert biz.row()["approved"] == 0, k
        assert [m for m in sent if "ממתינה לאישור" in m[1]], k

def test_held_or_pending_job_never_goes_live_by_itself(biz, mod):
    for st in ("approved=0", "approved=0, hold=1", "approved=-1, hold=1", "approved=1, hold=1"):
        mod.ex(f"UPDATE jobs SET {st} WHERE id=?", (biz.id,)); biz.save(); assert biz.row()["approved"] == 0, st

def test_paused_job_stays_paused_and_past_date_comes_back(biz, mod):
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (biz.id,)); biz.save(wage="41"); r = biz.row(); assert (r["approved"], r["active"]) == (1, 0)
    assert "עדיין מושהית" in biz.c.get("/employer").text
    old, new = mod.il_day(time.time() - 3 * 86400), mod.il_day(time.time() + 5 * 86400)
    mod.ex("UPDATE jobs SET on_date=?, duration=? WHERE id=?", (old, mod.DURS[1], biz.id)); biz.save(duration=mod.DURS[1], on_date=new, wage="41"); r = biz.row(); assert (r["approved"], r["active"], r["on_date"]) == (1, 1, new)

def test_form_errors(biz, mod, monkeypatch):
    for k in ({"wage": "nan"}, {"wage": "inf"}, {"wage": "x"}): assert biz.save(**k).status_code == 400 and biz.row()["wage"] == 40, k
    from werkzeug.datastructures import MultiDict
    monkeypatch.setattr(mod, "il_hour", lambda: 16)
    with mod.app.test_request_context():
        v = lambda d, e: "כבר עברו" in " ".join(mod.validate_job(MultiDict(form(mod, duration=mod.DURS[1], on_date=d, end_h=e))))
        assert v(mod.il_day(), "15") and not v(mod.il_day(), "17") and not v(mod.il_day(time.time() + 86400), "15")

# ---------- סיבת דחייה ----------
def test_employer_sees_why(biz, client, sent, mod):
    adm = client().login(None, admin=True); mod.ex("UPDATE jobs SET approved=0 WHERE id=?", (biz.id,)); assert 'name="why"' in adm.get("/admin").text and 'name="why"' in adm.get(f"/admin/job/{biz.id}").text
    sent.clear(); adm.post("/admin", {"act": "reject", "id": str(biz.id), "why": "חסרה כתובת <b>"})
    assert any("הסיבה: חסרה כתובת <b>" in m[2] and f"/employer/job/{biz.id}" in m[2] for m in sent if m[0] == biz.email)
    for u in ("/employer", f"/employer/job/{biz.id}"): h = biz.c.get(u).text; assert "חסרה כתובת &lt;b&gt;" in h, u
    assert "Why it wasn&#39;t approved" in client().login(biz.email, "employer").lang("en").get("/employer").text.replace("wasn't", "wasn&#39;t")
    biz.save(address="הרצל 12"); assert biz.row()["why"] is None and biz.row()["approved"] == 0
    sent.clear(); adm.post("/admin", {"act": "reject", "id": str(biz.id)}); assert biz.row()["why"] is None and any(m[0] == biz.email and "הסיבה" not in m[2] for m in sent)

# ---------- חיפוש ----------
@pytest.fixture
def found(client, make, mod):
    _, uid = make.employer(); t = mod.TYPES
    ids = {make.job(uid, title="בייביסיטר לילדה", city="תל אביב-יפו", jtype=t[0]): "baby", make.job(uid, title="מלצרית למסעדה", city="חיפה", jtype=t[5]): "wait",
           make.job(uid, title="דוגווקר בשכונה", city="קריית אתא", jtype=t[1], min_age=18): "dog", make.job(uid, title="חוג ג'ודו", city="באר שבע", jtype=t[3]): "judo"}
    mod.ex("UPDATE jobs SET description='עוזרים למאמן עם יוקר' WHERE title LIKE 'חוג%'")
    def f(text):
        with mod.app.test_request_context(): return {ids[r["id"]] for r in mod.search_jobs({"q": text}) if r["id"] in ids}
    return f

@pytest.mark.parametrize("text,want", [
    ("בייביסיטר בתל אביב", {"baby"}), ("בייבי סיטר", {"baby"}), ("babysitter tel aviv", {"baby"}), ("שמרטפית", {"baby"}), ("לילדים", {"baby"}),
    ("עבודה בחיפה", {"wait"}), ("משרות לנוער בחיפה", {"wait"}), ("מלצר", {"wait"}), ("waiter haifa", {"wait"}), ("Haifa", {"wait"}), ("מלצר באשדוד", set()),
    ("בקרית אתא", {"dog"}), ("קריית-אתא", {"dog"}), ("דוג ווקר", {"dog"}), ("dog walker", {"dog"}), ("Beer Sheva", {"judo"}), ("ג'ודו", {"judo"}), ("בוקר", set()),
    ("מלצר בן 15", set()), ("דוגווקר לבני 18", {"dog"}), ("דוגווקר בן 16", set()), ("אין כזה דבר", set()), ("%%", set()), ("עבודה", {"baby", "wait", "dog", "judo"})])
def test_search_understands_people(found, mod, text, want):
    if text == "מלצר בן 15": mod.ex("UPDATE jobs SET min_age=16 WHERE title='מלצרית למסעדה'")
    assert found(text) == want

def test_search_never_breaks(client):
    c = client()
    for t in ("()", "'", '"', "!", "%", "_", "\\", "ב", "בב", "קרית", "גיל", "גיל 16", "a" * 300, "ש " * 40, "💼", "OR 1=1 --", "ְְ", "-", "תל", "בן 99"): assert c.get("/jobs", query_string={"q": t}).status_code == 200, t

def test_help_chat_knows_spelled_cities(mod):
    with mod.app.test_request_context():
        for t in ("עבודה בקרית אתא", "jobs in kiryat ata", "עבודה בקריית-אתא"): assert "קריית אתא" in mod.help_answer(t)["a"], t
