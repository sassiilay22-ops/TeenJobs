"""18.3: משרה עם נתונים חסרים (למשל ממסד ישן) לא מפילה אף דף, ותזכורת לעדכון שכר המינימום."""
import datetime, re
import pytest

@pytest.mark.parametrize("cols", [("wage",), ("min_age",), ("start_h",), ("end_h",), ("wage", "min_age", "start_h", "end_h", "days", "duration", "wage_period", "days_per_week", "city", "jtype", "description", "requirements")])
def test_job_with_missing_fields_breaks_nothing(client, make, mod, cols):
    e, uid = make.employer(); a, b = make.job(uid, title="משרה פגומה"), make.job(uid, title="משרה תקינה"); t = make.user(); tid = mod.q("SELECT id FROM users WHERE email=?", (t,), True)["id"]
    try:
        for c in cols: mod.ex(f"UPDATE jobs SET {c}=NULL WHERE id=?", (a,))
        mod._PC.clear(); mod.pub_note("UPDATE jobs")
        teen = client().login(t, mode="teen"); biz = client().login(e, mode="employer")
        for lang in ("he", "en"):
            for c, ps in ((client(), ("/", "/jobs", "/jobs?sort=wage", "/jobs?min=30", f"/job/{a}", f"/job/{a}/peek", f"/compare?ids={a},{b}", "/map", "/sitemap.xml")),
                          (teen, ("/", "/jobs", "/jobs?sort=rel", "/me", f"/job/{a}")), (biz, ("/employer", f"/employer/job/{a}")), (client().login(None, admin=True), ("/admin",))):
                c.get("/lang/" + lang)
                for p in ps:
                    r = c.get(p); assert r.status_code == 200, (cols, lang, p, r.status_code)
                    assert not re.search(r">[^<]*\bNone\b", re.sub(r"<script.*?</script>", "", r.get_data(as_text=True), flags=re.S)), (cols, lang, p)
                    if p == f"/job/{a}":
                        h = r.get_data(as_text=True); assert "None" not in h.replace("none", "") and ("לא צוין" if lang == "he" else "ot specified") in h
        assert teen.post(f"/apply/{a}", {"message": ""}).status_code == 302
        aid = mod.q("SELECT id FROM apps WHERE user_id=? AND job_id=?", (tid, a), True)["id"]
        mod.ex("UPDATE users SET parent_email='p@t.test' WHERE id=?", (tid,))
        for st in mod.STATUSES[1:4]: assert biz.post(f"/employer/app/{aid}", {"status": st}).status_code == 302
        assert teen.get("/me").status_code == 200
    finally:
        for x in (a, b): mod.ex("DELETE FROM jobs WHERE id=?", (x,))
        mod._PC.clear()

def test_wage_reminder(client, mod, monkeypatch):
    a = client().login(None, admin=True)
    monkeypatch.setattr(mod, "WAGE_FROM", datetime.date(datetime.date.today().year + 1, 4, 1)); assert "לבדוק את שכר המינימום" not in a.get("/admin").get_data(as_text=True)
    monkeypatch.setattr(mod, "WAGE_FROM", datetime.date(2020, 4, 1)); assert "לבדוק את שכר המינימום" in a.get("/admin").get_data(as_text=True)

def test_guide_title_has_no_year(client):
    for lang in ("he", "en"):
        c = client(); c.get("/lang/" + lang); h = c.get("/guides/youth-minimum-wage").get_data(as_text=True)
        assert "2026" not in h.split("<title>")[1].split("</title>")[0] and "2026" not in h.split("<h1")[1].split("</h1>")[0]
