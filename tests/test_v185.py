"""18.5: מהירות. רשימות בלי התיאור המלא, פחות פניות למסד, תבניות שנבנות לפי הצורך, ורקע קל יותר."""
import re, time

def _count(mod, monkeypatch):
    log, orig = [], mod._run
    monkeypatch.setattr(mod, "_run", lambda sql, a=(): (log.append(sql), orig(sql, a))[1]); return log
def _id(mod, e): return mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]

def test_every_sort_works(client, make):
    e, uid = make.employer(); make.job(uid, title="מיון"); t = client().login(make.user(), mode="teen")
    for c in (client(), t):
        for srt in ("new", "pay", "near", "rel"):
            for q_ in ("", "&q=מיון", "&wage=30"): assert c.get(f"/jobs?sort={srt}{q_}").status_code == 200, (srt, q_)

def test_highest_pay_first(client, make, mod):
    e, uid = make.employer(); a, b = make.job(uid, title="שכרגבוה א"), make.job(uid, title="שכרגבוה ב")
    mod.ex("UPDATE jobs SET wage=90, wage_period='hour' WHERE id=?", (a,)); mod.ex("UPDATE jobs SET wage=50, wage_period='hour' WHERE id=?", (b,))
    h = client().get("/jobs?q=שכרגבוה&sort=pay").get_data(as_text=True); assert 0 < h.index("שכרגבוה א") < h.index("שכרגבוה ב")

def test_lists_do_not_fetch_descriptions(client, make, mod, monkeypatch):
    e, uid = make.employer(); j = make.job(uid); c = client().login(make.user(), mode="teen"); log = _count(mod, monkeypatch)
    for p in ("/", "/jobs", "/me"): c.get(p)
    assert log and not [x for x in log if "j.*" in x and "JOIN employers" in x]
    assert "תיאור המשרה" in c.get(f"/job/{j}").get_data(as_text=True)

def test_opening_pages_writes_only_when_needed(client, make, mod, monkeypatch):
    e, uid = make.employer(); j = make.job(uid); t = make.user(); c, b = client().login(t, mode="teen"), client().login(e, mode="employer")
    c.post(f"/apply/{j}", {"message": ""}); aid = mod.q("SELECT id FROM apps WHERE user_id=?", (_id(mod, t),), True)["id"]
    h = b.get(f"/employer/job/{j}/applicants").get_data(as_text=True); assert mod.STATUSES[1] in h
    assert mod.q("SELECT status FROM apps WHERE id=?", (aid,), True)["status"] == mod.STATUSES[1]
    b.post(f"/chat/{aid}", {"body": "שלום, מתי נוח לך"}); c.get(f"/chat/{aid}"); assert mod.q("SELECT seen FROM messages WHERE app_id=?", (aid,), True)["seen"] == 1
    log = _count(mod, monkeypatch); b.get(f"/employer/job/{j}/applicants"); c.get(f"/chat/{aid}"); b.get(f"/chat/{aid}")
    assert not [x for x in log if x.startswith("UPDATE apps") or x.startswith("UPDATE messages")]

def test_admin_is_paged_and_light(client, make, mod, monkeypatch):
    es = [make.employer() for _ in range(3)]
    for i in range(60): mod.ex("INSERT INTO employers(user_id,business,city,verified,paid,account_type) VALUES(?,?,?,1,1,'private')", (900000 + i, f"עסקעמוד {i}", "חיפה")); mod.ex("INSERT INTO users(id,email,pw,name) VALUES(?,?,'x','א')", (900000 + i, f"pg{i}@t.t"))
    try:
        c = client().login(make.user(), admin=True); log = _count(mod, monkeypatch); one = c.get("/admin?ek=private").get_data(as_text=True); assert len(log) < 26      # 19.6: ועוד שאילתה אחת לרשימת המשרות שלא עומדות בחוק
        two = c.get("/admin?ek=private&ep=2").get_data(as_text=True); assert one.count('value="delete_emp"') == 50 and "ep=2" in one
        names = lambda h: set(re.findall(r"עסקעמוד \d+", h)); assert names(two) and not names(one) & names(two) and len(names(one) | names(two)) == 60
        for p in ("0", "-4", "999", "x"): assert c.get("/admin?ep=" + p).status_code == 200
    finally:
        mod.ex("DELETE FROM employers WHERE user_id>=900000"); mod.ex("DELETE FROM users WHERE id>=900000")

def test_english_templates_are_built_on_demand(mod):
    t = mod._Tpls(); assert not t.en and "en/home" in t and "en/none" not in t and len(list(t)) == len(t)
    assert "extends 'en/base'" in t["en/home"] and list(t.en) == ["en/home"]
    mod.warm_templates(0); assert all(n in mod.app.jinja_env.list_templates() for n in ("home", "en/admin"))

def test_background_and_service_worker(client):
    js = client().get("/static/topo.js?v=2").get_data(as_text=True); assert "RGBA16F" in js and "return E(q)" in js      # ויש גם מסלול למכשיר ישן
    sw = client().get("/sw.js").get_data(as_text=True); assert "navigationPreload.enable()" in sw and "e.preloadResponse" in sw