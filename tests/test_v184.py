"""18.4: בלי קישוטי חג, סינון פרטי קשר גם מחוץ לצ'אט, שיחה נסגרת אחרי ביטול, והודעות באנגלית."""
import re

def _id(mod, e): return mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]

def test_no_holiday_decorations(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "il_day", lambda t=None: "2026-12-26")
    pages = [client().get(p).get_data(as_text=True) for p in ("/", "/jobs")]
    monkeypatch.setattr(mod, "MAINTENANCE", True); pages.append(client().get("/").get_data(as_text=True))
    for h in pages: assert not re.search("xmas|חג מולד|class=.hat|class=.xt", h)
    assert "האתר בשיפוץ" in pages[2]

def test_contact_details_are_blocked_outside_chat_too(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); t = make.user(); tid = _id(mod, t); c = client().login(t, mode="teen")
    for bad in ("תתקשרו אליי 052-1234567", "כתבו לי ל noa@example.com", "wa.me/972521234567 זה הוואטסאפ שלי"):
        c.post(f"/apply/{j}", {"message": bad}); assert not mod.q("SELECT 1 FROM apps WHERE user_id=?", (tid,), True)
        assert bad in c.get(f"/job/{j}").get_data(as_text=True)          # מה שנכתב לא הולך לאיבוד
        r = c.post("/me", {"name": "נועה", "age": "16", "city": "חיפה", "skills": "", "experience": "", "bio": bad}); assert r.status_code == 400 and "לא כותבים בפרופיל" in r.get_data(as_text=True)
    assert c.post("/me", {"name": "נועה", "age": "16", "city": "חיפה", "skills": "אנגלית, מחשבים", "experience": "עבדתי שנתיים כבייביסיטר", "bio": "אוהבת ילדים"}).status_code == 302
    c.post(f"/apply/{j}", {"message": "היי, אשמח מאוד לעבוד אצלכם"}); assert mod.q("SELECT 1 FROM apps WHERE user_id=?", (tid,), True)
    mod.ex("UPDATE apps SET status=? WHERE user_id=?", (mod.STATUSES[3], tid)); c.post(f"/rate/{j}", {"stars": "5", "comment": "דברו איתי 0521234567"}); assert not mod.q("SELECT 1 FROM ratings WHERE user_id=?", (tid,), True)
    c.post(f"/rate/{j}", {"stars": "5", "comment": "מקום נעים מאוד"}); assert mod.q("SELECT 1 FROM ratings WHERE user_id=?", (tid,), True)

def test_chat_closes_after_withdraw(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); t = make.user(); tid = _id(mod, t); c, b = client().login(t, mode="teen"), client().login(e, mode="employer")
    c.post(f"/apply/{j}", {"message": ""}); aid = mod.q("SELECT id FROM apps WHERE user_id=?", (tid,), True)["id"]
    n = lambda: mod.q("SELECT COUNT(*) c FROM messages WHERE app_id=?", (aid,), True)["c"]
    b.post(f"/chat/{aid}", {"body": "שלום, מתי נוח לך"}); assert n() == 1
    c.post(f"/apps/{aid}/withdraw", {})
    for x in (b, c):
        assert x.post(f"/chat/{aid}", {"body": "עוד הודעה אחת", "ajax": "1"}).status_code == 400
        h = x.get(f"/chat/{aid}").get_data(as_text=True); assert "השיחה נסגרה" in h and 'id="cf"' not in h and "/report" in h
    assert n() == 1
    c.post(f"/apply/{j}", {"message": ""}); b.post(f"/chat/{aid}", {"body": "שמחים שחזרת אלינו"}); assert n() == 2      # הגישו שוב: השיחה נפתחת

def test_form_errors_in_english(mod):
    from flask import session
    with mod.app.test_request_context("/"):
        session["lang"] = "en"
        for m in (" בחרו לאיזה סניף שייכת המשרה.", "הסניף נוסף.", " שעות העבודה אינן תקינות.", "הקישור אינו תקין.", mod.NO_CONTACT_ME, mod.NO_CONTACT_APPLY): assert not re.search("[א-ת]", mod.tr(m)), m
