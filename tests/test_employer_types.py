"""סיווג מעסיקים: עסק קטן / רשת / מעסיק פרטי, סניפים, הרשאות וניהול."""
import sqlite3
from types import SimpleNamespace

import pytest


def _emp(mod, uid):
    return mod.q("SELECT * FROM employers WHERE user_id=?", (uid,), True)

def _new_employer(make, mod, client, ip):
    e = make.user(name="דנה", age=None); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    return client(ip=ip).login(e, "employer"), uid

def _job(mod, **kw):
    f = dict(title="מלצרות בבית קפה", city="חיפה", jtype=mod.TYPES[5], wage="40", wage_period="hour", min_age="16", start_h="16", end_h="20",
             days_per_week="2", duration=mod.DURS[0], description="הגשה ללקוחות בבית קפה שכונתי ונעים", requirements="", day=["ה"])
    f.update(kw); return f

def _biz(**kw):
    f = dict(account_type="business", business="הקפה של דנה", city="חיפה", category="מסעדה / בית קפה", branches="1", about="")
    f.update(kw); return f


def test_classify_rules(mod):
    c = mod.classify
    assert c("private")["account_type"] == "private" and c("private")["business_size"] is None
    assert c("business", "1")["business_size"] == "small"
    assert c("business", "2-3")["business_size"] == "small"
    assert c("business", "4-10")["business_size"] == "enterprise"
    assert c("business", "11+")["business_size"] == "enterprise"
    assert c("business", "11+")["flags"]                       # רשת בלי מספר חברה → לבדיקה ידנית
    assert not c("business", "11+", "516034279")["flags"]
    assert c("private", reg_no="516034279")["flags"]          # "פרטי" עם מספר חברה → חשוד
    assert c("business", "bogus")["branch_count"] == "1"      # ערך לא מוכר לא עובר


def test_private_registration_flow(client, make, mod):
    c, uid = _new_employer(make, mod, client, "10.60.0.1")
    page = c.get("/employer?as=private").get_data(as_text=True)
    assert "מי מגייס?" in page and 'data-k="private"' in page
    r = c.post("/employer", {"account_type": "private", "business": "משפחת כהן", "city": "חיפה", "reg_no": "516034279", "about": ""})
    assert r.status_code == 302
    e = _emp(mod, uid)
    assert (e["account_type"], e["business_size"], e["branch_count"], e["reg_no"]) == ("private", None, None, "")   # לא שומרים מספר מאדם פרטי
    assert e["verification_status"] == "pending" and e["verified"] == 0 and e["subscription_plan"] == "free"
    d = c.get("/employer").get_data(as_text=True)
    assert "מעסיק פרטי" in d and "בקשת עזרה חדשה" in d and 'id="branches"' not in d
    form = c.get("/employer/job/0").get_data(as_text=True)
    assert mod.TYPES[0] in form and "מטבח ופיצה" not in form and "משרה של אדם פרטי" in form
    c.post("/employer/job/0", _job(mod, jtype="מטבח ופיצה"))             # עבודת עסק – נחסמת לאדם פרטי
    assert not mod.q("SELECT 1 FROM jobs WHERE employer_id=?", (uid,), True)
    c.post("/employer/job/0", _job(mod, title="בייביסיטר לשני ילדים", jtype=mod.TYPES[0], min_age="15", start_h="16", end_h="19",
                                    description="שמירה על שני ילדים אחרי הגן, משחקים וארוחת ערב קלה"))
    j = mod.q("SELECT * FROM jobs WHERE employer_id=?", (uid,), True)
    assert j and j["branch_id"] is None and j["approved"] == 0         # אדם פרטי לא מאומת: תמיד בדיקה ידנית
    assert c.post("/employer/branches", {"name": "סניף", "city": "חיפה"}).status_code == 403    # אין סניפים לאדם פרטי


def test_business_registration_and_reclassify(client, make, mod):
    c, uid = _new_employer(make, mod, client, "10.60.0.2")
    assert c.post("/employer", _biz(category="")).status_code == 400 and not _emp(mod, uid)    # בלי תחום – לא נשמר
    c.post("/employer", _biz(branches="2-3"))
    e = _emp(mod, uid)
    assert (e["account_type"], e["business_size"], e["branch_count"], e["category"]) == ("business", "small", "2-3", "מסעדה / בית קפה")
    assert not e["flagged"]
    c.post("/employer", _biz(branches="11+"))                       # מספר הסניפים השתנה → הסיווג מחושב מחדש
    e = _emp(mod, uid)
    assert e["business_size"] == "enterprise" and e["flagged"] and "סניפים" in e["review_flags"]
    assert e["verified"] == 0 and e["verification_status"] == "pending"     # אף פעם לא מאומת לבד
    d = c.get("/employer").get_data(as_text=True)
    assert "רשת / ארגון גדול" in d and "שיעור גיוס" in d


def test_user_cannot_set_protected_fields(client, make, mod):
    c, uid = _new_employer(make, mod, client, "10.60.0.3")
    c.post("/employer", _biz(verified="1", verification_status="verified", subscription_plan="enterprise", business_size="enterprise", flagged="0"))
    e = _emp(mod, uid)
    assert e["verified"] == 0 and e["verification_status"] == "pending" and e["subscription_plan"] == "free" and e["business_size"] == "small"
    c.post("/admin", {"act": "vstatus", "id": str(uid), "v": "verified"})             # לא מנהל: לא קורה כלום
    assert _emp(mod, uid)["verified"] == 0


def test_branch_limits_and_idor(client, make, mod):
    c, uid = _new_employer(make, mod, client, "10.60.0.4")
    c.post("/employer", _biz(branches="1"))
    c.post("/employer/branches", {"name": "הסניף בחיפה", "city": "חיפה", "address": "הרצל 12", "phone": "04-856-2391"})
    c.post("/employer/branches", {"name": "סניף נוסף", "city": "חיפה"})            # מעבר למכסה של סניף אחד
    bs = mod.q("SELECT * FROM branches WHERE employer_id=?", (uid,))
    assert len(bs) == 1 and bs[0]["phone"] == "+97248562391"
    bid = bs[0]["id"]
    assert c.post("/employer/branches", {"name": "x", "city": "חיפה"}).status_code == 302 and len(mod.q("SELECT id FROM branches WHERE employer_id=?", (uid,))) == 1
    # מעסיק אחר לא יכול לגעת בסניף
    o, ouid = _new_employer(make, mod, client, "10.60.0.5")
    o.post("/employer", _biz(business="המאפייה של רון", branches="2-3"))
    for act in ("toggle", "delete", "save"):
        assert o.post(f"/employer/branch/{bid}", {"act": act, "name": "נפרץ", "city": "חיפה"}).status_code == 404
    assert mod.q("SELECT name, active FROM branches WHERE id=?", (bid,), True)["name"] == "הסניף בחיפה"
    o.post("/employer/job/0", _job(mod, branch_id=str(bid)))                       # לא יכול לשייך משרה לסניף של אחר
    assert not mod.q("SELECT 1 FROM jobs WHERE employer_id=?", (ouid,), True)
    # אי אפשר להוריד את מספר הסניפים מתחת לסניפים הפעילים, ואי אפשר לעבור לפרטי עם סניף פעיל
    o.post("/employer/branches", {"name": "סניף א", "city": "חיפה"}); o.post("/employer/branches", {"name": "סניף ב", "city": "חיפה"})
    o.post("/employer", _biz(business="המאפייה של רון", branches="1"))
    assert _emp(mod, ouid)["branch_count"] == "2-3"
    o.post("/employer", {"account_type": "private", "business": "רון", "city": "חיפה"})
    assert _emp(mod, ouid)["account_type"] == "business"
    # השבתה ומחיקה של הסניף שלך
    c.post(f"/employer/branch/{bid}", {"act": "toggle"}); assert mod.q("SELECT active FROM branches WHERE id=?", (bid,), True)["active"] == 0
    c.post(f"/employer/branch/{bid}", {"act": "delete"}); assert not mod.q("SELECT 1 FROM branches WHERE id=?", (bid,), True)


def test_enterprise_jobs_by_branch(client, make, mod):
    c, uid = _new_employer(make, mod, client, "10.60.0.6")
    c.post("/employer", _biz(business="פיצה רשת הצפון", branches="4-10", reg_no="516034279"))
    assert _emp(mod, uid)["business_size"] == "enterprise"
    c.post("/employer/branches", {"name": "סניף חיפה", "city": "חיפה"}); c.post("/employer/branches", {"name": "סניף עכו", "city": "עכו"})
    b1, b2 = [r["id"] for r in mod.q("SELECT id FROM branches WHERE employer_id=? ORDER BY id", (uid,))]
    c.post("/employer/job/0", _job(mod))                                              # רשת עם סניפים: חובה לבחור סניף
    assert not mod.q("SELECT 1 FROM jobs WHERE employer_id=?", (uid,), True)
    c.post("/employer/job/0", _job(mod, branch_id=str(b2), city="עכו", title="מלצרות בסניף עכו"))
    j = mod.q("SELECT * FROM jobs WHERE employer_id=?", (uid,), True)
    assert j["branch_id"] == b2
    d = c.get("/employer").get_data(as_text=True)
    assert "כל הסניפים" in d and "סניף עכו" in d and "משרות הסניף" in d
    assert "מלצרות בסניף עכו" not in c.get(f"/employer?branch={b1}").get_data(as_text=True)
    assert "מלצרות בסניף עכו" in c.get(f"/employer?branch={b2}").get_data(as_text=True)
    mod.ex("UPDATE jobs SET approved=1 WHERE id=?", (j["id"],))
    pub = client().get(f"/job/{j['id']}").get_data(as_text=True)
    assert "סניף עכו" in pub and "מעסיק פרטי" not in pub
    assert "מלצרות בסניף עכו" in client().get("/jobs").get_data(as_text=True)       # החיפוש ממשיך לעבוד


def test_existing_employer_keeps_working(client, make, mod):
    biz, uid = make.employer()                         # כמו עסק שנרשם לפני 9.3: העמודות החדשות ריקות
    assert _emp(mod, uid)["account_type"] is None
    c = client(ip="10.60.0.7").login(biz, "employer")
    d = c.get("/employer").get_data(as_text=True)
    assert d.count("חסרים פרטים:") == 1 and "מאומת" in d                  # תזכורת להשלים פרטים, האימות נשמר
    r = c.post("/employer/job/0", _job(mod, title="מוכר/ת בגלידריה"))
    assert r.status_code == 302 and mod.q("SELECT 1 FROM jobs WHERE employer_id=? AND title=?", (uid, "מוכר/ת בגלידריה"), True)
    c.post("/employer", {"business": "הקפה של דנה", "city": "חיפה", "reg_no": "", "about": ""})     # טופס ישן בלי הבחירה
    e = _emp(mod, uid)
    assert e["verified"] == 1 and e["account_type"] == "business" and e["business_size"] == "small"


def test_admin_review_tools(client, make, mod, sent):
    c, uid = _new_employer(make, mod, client, "10.60.0.8")
    c.post("/employer", _biz(business="גלידה של יעל", branches="11+")); c.post("/employer/branches", {"name": "סניף מרכז", "city": "חיפה", "address": "הנמל 5"})
    adm = client().login("", admin=True)
    page = adm.get("/admin?ek=flagged").get_data(as_text=True)
    assert "גלידה של יעל" in page and "לבדיקה" in page and "סניף מרכז" in page and "הנמל 5" in page
    assert "גלידה של יעל" not in adm.get("/admin?ek=private").get_data(as_text=True)
    sent.clear()
    adm.post("/admin", {"act": "vstatus", "id": str(uid), "v": "verified"})
    e = _emp(mod, uid); assert e["verified"] == 1 and e["verification_status"] == "verified" and sum("אומת" in s for _, s, _ in sent) == 1
    adm.post("/admin", {"act": "vstatus", "id": str(uid), "v": "rejected"})
    e = _emp(mod, uid); assert e["verified"] == 0 and e["verification_status"] == "rejected"
    adm.post("/admin", {"act": "vstatus", "id": str(uid), "v": "hacked"})
    assert _emp(mod, uid)["verification_status"] == "rejected"
    adm.post("/admin", {"act": "plan", "id": str(uid), "plan": "enterprise"}); assert _emp(mod, uid)["subscription_plan"] == "enterprise"
    adm.post("/admin", {"act": "size", "id": str(uid), "size": "small"}); assert _emp(mod, uid)["business_size"] == "small"
    adm.post("/admin", {"act": "unflag", "id": str(uid)}); assert not _emp(mod, uid)["flagged"]
    adm.post("/admin", {"act": "delete_emp", "id": str(uid)})
    assert not mod.q("SELECT 1 FROM branches WHERE employer_id=?", (uid,), True)


def test_profile_save_preserves_concurrent_admin_decision(client, make, mod, monkeypatch):
    email, uid = make.employer()
    c = client(ip="10.60.1.1").login(email, "employer")
    adm = client().login("", admin=True)
    classify = mod.classify

    def classify_after_decision(*args, **kwargs):
        adm.post("/admin", {"act": "unverify", "id": str(uid)})
        return classify(*args, **kwargs)

    monkeypatch.setattr(mod, "classify", classify_after_decision)
    monkeypatch.setattr(mod, "verify_async", lambda *args: None)
    c.post("/employer", _biz(about="בית קפה שכונתי"))
    e = _emp(mod, uid)
    assert (e["about"], e["verified"], e["verification_status"]) == ("בית קפה שכונתי", 0, "pending")


@pytest.mark.parametrize("change", ["identity", "description", "revoke", "reject", "queued_revoke", "none"])
def test_background_review_requires_current_revision(client, make, mod, monkeypatch, change):
    c, uid = _new_employer(make, mod, client, "10.60.1.2")
    adm = client().login("", admin=True)
    queued, reviewed = [], []

    def thread(target, daemon):
        if target.__qualname__ == "verify_async.<locals>.run":
            return SimpleNamespace(start=lambda: queued.append(target))
        return real_thread(target=target, daemon=daemon)

    real_thread = mod.threading.Thread
    monkeypatch.setattr(mod, "threading", SimpleNamespace(Thread=thread))
    monkeypatch.setattr(mod, "AI_AUTO_VERIFY", True)
    monkeypatch.setattr(mod, "registry_check", lambda reg: ("private", "Registry fixture"))

    def review(*args, **kwargs):
        reviewed.append(True)
        if change == "identity":
            c.post("/employer", _biz(business="המאפייה של רון"))
        elif change == "description":
            c.post("/employer", _biz(about="בית קפה שכונתי"))
        elif change == "revoke":
            adm.post("/admin", {"act": "unverify", "id": str(uid)})
        elif change == "reject":
            adm.post("/admin", {"act": "vstatus", "id": str(uid), "v": "rejected"})
        return "approve", 0, "Review fixture", {}

    monkeypatch.setattr(mod, "ai_review", review)
    c.post("/employer", _biz())
    if change == "queued_revoke":
        adm.post("/admin", {"act": "unverify", "id": str(uid)})
    queued.pop(0)()
    e = _emp(mod, uid)
    if change == "queued_revoke":
        assert not reviewed
    else:
        assert reviewed == [True]
    if change == "none":
        assert (e["verified"], e["verification_status"], e["ai_ok"]) == (1, "verified", 1)
    else:
        assert (e["verified"], e["verification_status"], e["ai_ok"]) == (
            0, "rejected" if change == "reject" else "pending", 0)
        assert "Review fixture" not in (e["ai_note"] or "")


def test_migration_is_safe_and_repeatable(mod):
    db = sqlite3.connect(mod.DB)
    db.execute("INSERT INTO users(email,pw,name) VALUES('legacy@t.test','x','ותיק')")
    lid = db.execute("SELECT id FROM users WHERE email='legacy@t.test'").fetchone()[0]
    db.execute("INSERT INTO employers(user_id,business,city,reg_no,verified,paid,about) VALUES(?,?,?,?,1,1,?)", (lid, "גינון של משה", "חיפה", "פרטי", "גינון בשכונה"))
    db.commit(); db.close()
    mod.init_db(); mod.init_db()                       # פעמיים: אסור שיישבר או ישנה משהו
    e = _emp(mod, lid)
    assert (e["account_type"], e["verification_status"], e["subscription_plan"]) == ("private", "verified", "free")
    assert (e["business"], e["about"], e["reg_no"], e["verified"], e["paid"]) == ("גינון של משה", "גינון בשכונה", "פרטי", 1, 1)   # שום מידע קיים לא נדרס
    db = sqlite3.connect(mod.DB)
    try:
        db.execute("UPDATE employers SET verification_status='hacked' WHERE user_id=?", (lid,)); db.commit(); ok = False
    except sqlite3.IntegrityError: ok = True
    finally: db.close()
    assert ok                                             # המסד עצמו דוחה ערכים לא חוקיים


def test_inline_scripts_parse(client, make, mod, tmp_path):
    """הסקריפטים בדפי המעסיק תקינים (שגיאת תחביר אחת משביתה את כל הטופס). רץ רק כשיש node במחשב."""
    import re, shutil, subprocess, pytest
    node = shutil.which("node")
    if not node: pytest.skip("node לא מותקן")
    c, uid = _new_employer(make, mod, client, "10.60.0.9")
    c.post("/employer", _biz(branches="4-10")); c.post("/employer/branches", {"name": "סניף חיפה", "city": "חיפה"})
    for url in ("/employer", "/employer/job/0"):
        for i, js in enumerate(re.findall(r"<script(?: nonce=\"[^\"]+\")?>(.*?)</script>", c.get(url).get_data(as_text=True), re.S)):
            p = tmp_path / f"s{i}.js"; p.write_text(js, encoding="utf-8")
            r = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
            assert r.returncode == 0, (url, r.stderr[:300])
