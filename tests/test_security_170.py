"""17.0: פריצות שנחסמו, מהירות ותיקונים. כל בדיקה כאן היא ניסיון תקיפה או תקלה אמיתית שהייתה באתר."""
import re, time, pytest

GOOD = "kelev-gesher-7"

@pytest.fixture
def boss(mod, monkeypatch):
    monkeypatch.setattr(mod, "ADMINS", {"boss@t.test"}); monkeypatch.setattr(mod, "LOGIN_CODE", False)
    mod.ex("DELETE FROM users WHERE email='boss@t.test'"); return "boss@t.test"

def test_admin_email_alone_gives_nothing(client, mod, boss, sent):
    c = client(ip="10.170.0.1")
    r = c.post("/register", {"name": "רוני", "email": boss, "pw": GOOD, "role": "teen", "agree": "1"})
    assert r.status_code == 302 and "/verify" in r.headers["Location"]
    with c.c.session_transaction() as s: assert "uid" not in s
    assert c.get("/admin/ui").status_code != 200
    c2 = client(ip="10.170.0.2").login(boss)                       # גם חיבור רגיל של הכתובת הזו, בלי הוכחת אימייל, לא נותן ניהול
    assert c2.get("/admin/ui").status_code != 200
    code = re.search(r"\d{6}", [b for t, _, b in sent if t == boss][-1]).group(0)
    assert c.post("/verify", {"code": code}).status_code == 302
    assert c.get("/admin/ui").status_code == 200

def test_admin_code_session_expires_and_dies_with_the_code(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "PROD", True); monkeypatch.setattr(mod, "ADMIN_CODE", "first-code-123456")
    c = client(ip="10.170.0.3")
    def put(**k):
        with c.c.session_transaction() as s: s.update({"admin": True, "ac": mod._tag("admin", "first-code-123456"), "aat": time.time(), **k})
    put(); assert c.get("/admin/ui").status_code == 200
    put(aat=time.time() - 5 * 3600); assert c.get("/admin/ui").status_code != 200
    put(); monkeypatch.setattr(mod, "ADMIN_CODE", "second-code-123456"); assert c.get("/admin/ui").status_code != 200

def test_password_change_signs_out_other_devices_everywhere(client, make, mod, sent):
    e = make.user(); a, b = client(ip="10.170.1.1").login(e, "teen"), client(ip="10.170.1.2").login(e, "teen")
    assert a.get("/account").status_code == 200 and b.get("/account").status_code == 200
    assert a.post("/account", {"act": "pw", "pw": "wrong", "new": "sus-yafe-9"}).status_code == 302
    a.post("/account", {"act": "pw", "pw": GOOD, "new": "12345678"}); assert mod.check_password_hash(mod.q("SELECT pw FROM users WHERE email=?", (e,), True)["pw"], GOOD)
    a.post("/account", {"act": "pw", "pw": GOOD, "new": "sus-yafe-9"})
    assert mod.check_password_hash(mod.q("SELECT pw FROM users WHERE email=?", (e,), True)["pw"], "sus-yafe-9")
    assert a.get("/account").status_code == 200
    assert "/login" in b.get("/account").headers.get("Location", "")
    assert any("הוחלפה" in s for t, s, _ in sent if t == e)

def test_cookie_never_holds_part_of_the_password_hash(client, make, mod):
    e = make.user(); c = client(ip="10.170.1.3").login(e, "teen"); c.get("/me")
    h = mod.q("SELECT pw FROM users WHERE email=?", (e,), True)["pw"]
    with c.c.session_transaction() as s: assert h[-10:] not in repr(dict(s)) and s["pv"]

def test_banned_user_is_out_on_every_route(client, make, mod):
    e = make.user(); c = client(ip="10.170.1.4").login(e, "teen"); mod.ex("UPDATE users SET banned=1 WHERE email=?", (e,))
    assert c.get("/account").status_code == 302
    with c.c.session_transaction() as s: assert "uid" not in s

@pytest.mark.parametrize("bad", ["//evil.com", "/\\evil.com", "/\\/evil.com", "https://evil.com", "/\tevil", "javascript:alert(1)", "/x\r\nSet-Cookie:a=b"])
def test_no_open_redirect(client, make, mod, bad):
    assert mod.safe_path(bad) == ""
    e = make.user(); c = client(ip="10.170.2.1").login(e, "teen")
    assert "evil" not in c.post("/alerts", {"city": "", "jtype": "", "back": bad}).headers.get("Location", "")

def test_safe_path_keeps_real_paths(mod):
    for p in ("/chat/5", "/jobs?city=x", "/me#alerts"): assert mod.safe_path(p) == p

def test_ip_uses_cloudflare_header_only_on_render(mod, monkeypatch):
    h = {"CF-Connecting-IP": "203.0.113.9"}
    with mod.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "10.1.1.1"}): assert mod.ip() == "10.1.1.1"
    monkeypatch.setenv("RENDER", "1")
    with mod.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "10.1.1.1"}): assert mod.ip() == "203.0.113.9"
    with mod.app.test_request_context("/", headers={"CF-Connecting-IP": "2001:db8:1:2:aaaa::1"}): x = mod.ip()
    with mod.app.test_request_context("/", headers={"CF-Connecting-IP": "2001:db8:1:2:bbbb::9"}): assert mod.ip() == x
    with mod.app.test_request_context("/", headers={"CF-Connecting-IP": "<x>"}, environ_base={"REMOTE_ADDR": "10.1.1.1"}): assert mod.ip() == "10.1.1.1"

def test_flood_is_stopped(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "PROD", True); monkeypatch.setattr(mod, "FLOOD_MAX", 5); mod._FLOOD.clear()
    c = client(ip="10.170.3.1"); codes = [c.get("/terms").status_code for _ in range(8)]; mod._FLOOD.clear()
    assert codes[0] == 200 and codes[-1] == 429

def test_cross_site_post_and_nul_are_refused(client, make):
    e = make.user(); c = client(ip="10.170.3.2").login(e, "teen")
    c.post("/logout", headers={"Sec-Fetch-Site": "cross-site"})
    with c.c.session_transaction() as s: assert s.get("uid")
    assert c.get("/jobs?q=%00").status_code == 400

@pytest.mark.parametrize("pw", ["password1", "12345678", "aaaaaaaa", "weak@t.test", "x" * 300])
def test_weak_passwords_refused(client, mod, pw):
    r = client(ip="10.170.3.%d" % (len(pw) % 200)).post("/register", {"name": "רוני", "email": "weak@t.test", "pw": pw, "role": "teen", "agree": "1"})
    assert r.status_code == 400 and not mod.q("SELECT 1 FROM users WHERE email='weak@t.test'")

def test_otp_guesses_are_capped(client, make, mod, sent):
    e = make.user(); c = client(ip="10.170.4.1"); c.post("/login", {"email": e, "pw": GOOD})
    code = re.search(r"\d{6}", sent[-1][1] + sent[-1][2]).group(0); bad = "111111" if code != "111111" else "222222"
    for _ in range(5): c.post("/verify", {"code": bad})
    c.post("/verify", {"code": code})
    with c.c.session_transaction() as s: assert "uid" not in s

def test_every_post_form_has_the_token_in_html(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); t = make.user()
    for c, urls in ((client(ip="10.170.5.1"), ["/jobs", "/login", "/register"]), (client(ip="10.170.5.2").login(t, "teen"), ["/me", "/account", "/jobs"]), (client(ip="10.170.5.3").login(e, "employer"), ["/employer", f"/employer/job/{j}"])):
        for u in urls:
            x = c.get(u); assert x.status_code == 200, u
            h = x.get_data(as_text=True)
            for f in re.findall(r'<form\b[^>]*method="post"[^>]*>(.{0,90})', h, re.S): assert 'name="_t" value="tok"' in f, u

def test_security_headers(client, mod):
    r = client().get("/"); h = r.headers
    assert h["Cross-Origin-Resource-Policy"] == "same-origin" and h["X-Permitted-Cross-Domain-Policies"] == "none" and "worker-src 'self'" in h["Content-Security-Policy"]
    assert "no-cache" in h["Cache-Control"]
    js = client().get("/s/app-%s.js" % mod.JS_V); assert "immutable" in js.headers["Cache-Control"] and "Set-Cookie" not in js.headers
    assert "immutable" in client().get("/static/topo.js?v=1").headers["Cache-Control"]

def test_speculation_rules_only_read_pages(client):
    r = client().get("/s/spec.json"); assert r.mimetype == "application/speculationrules+json"
    pats = re.findall(r'"href_matches": "([^"]+)"', r.get_data(as_text=True)); assert pats
    for p in pats: assert not p.startswith(("/lang", "/switch", "/logout", "/alerts", "/employer/", "/admin", "/pay", "/fav"))

def test_friendly_errors(client):
    r = client().get("/logout"); assert r.status_code == 405 and "הדף לא נפתח ישירות" in r.get_data(as_text=True)

def test_closed_job_explains(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); mod.ex("UPDATE jobs SET active=0 WHERE id=?", (j,))
    r = client().get(f"/job/{j}"); assert r.status_code == 404 and "המשרה הזו נסגרה" in r.get_data(as_text=True)
    j2 = make.job(uid, approved=0); assert "המשרה הזו נסגרה" not in client().get(f"/job/{j2}").get_data(as_text=True)

def test_login_returns_to_chat_link(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "LOGIN_CODE", False); e = make.user(); c = client(ip="10.170.6.1"); c.get("/login?next=/chat/77")
    assert c.post("/login", {"email": e, "pw": GOOD}).headers["Location"] == "/chat/77"

def test_apply_again_after_withdraw_and_double_click(client, make, mod, sent):
    e, uid = make.employer(); j = j = make.job(uid); t = make.user(); c = client(ip="10.170.6.2").login(t, "teen")
    c.post(f"/apply/{j}", {"message": "אשמח לעבוד אצלכם"}); aid = mod.q("SELECT id FROM apps WHERE job_id=?", (j,), True)["id"]
    n = len([1 for x, *_ in sent if x == e]); c.post(f"/apply/{j}", {"message": "אשמח לעבוד אצלכם מאוד"}); assert len([1 for x, *_ in sent if x == e]) == n
    c.post(f"/apps/{aid}/withdraw"); c.post(f"/apply/{j}", {"message": "שוב מגישים"})
    a = mod.q("SELECT status, message FROM apps WHERE id=?", (aid,), True); assert a["status"] == mod.STATUSES[0] and a["message"] == "שוב מגישים"

def test_cannot_apply_to_own_job(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); mod.ex("UPDATE users SET age=17 WHERE id=?", (uid,))
    client(ip="10.170.6.3").login(e, "teen").post(f"/apply/{j}", {"message": ""}); assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (j,))

def test_pagination(client, make, mod):
    e, uid = make.employer()
    for i in range(35): make.job(uid, title="עימוד %d" % i, city="אילת")
    c = client(); p1 = c.get("/jobs?city=אילת").get_data(as_text=True); p2 = c.get("/jobs?city=אילת&page=2").get_data(as_text=True)
    assert p1.count('class="jb"') == 30 and 'rel="next"' in p1 and 'rel="prev"' in p2 and p2.count('class="jb"') >= 5
    a, b = (set(re.findall(r'class="stretch" href="/job/(\d+)"', x)) for x in (p1, p2)); assert not a & b
    for bad in ("0", "-3", "abc", "99999999", "²"): assert c.get("/jobs?page=" + bad).status_code == 200

@pytest.mark.parametrize("u", ["/jobs?age=²", "/jobs?dpw=²", "/compare?ids=²,1", "/compare?ids=99999999999999999999,1", "/jobs?posted=²", "/jobs?wage=nan", "/jobs?wage=inf", "/jobs?j=x"])
def test_odd_input_never_breaks(client, u): assert client().get(u).status_code == 200

def test_public_cache_updates_after_write_and_never_mixes_users(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "QC_TTL", 60); monkeypatch.setattr(mod, "CACHE_TTL", 60); mod._PC.clear(); mod._QC.clear()
    e, uid = make.employer(); j = make.job(uid, title="לפני השינוי"); g = client(ip="10.170.7.1")
    assert "לפני השינוי" in g.get(f"/job/{j}").get_data(as_text=True)
    mod.ex("UPDATE jobs SET title='אחרי השינוי' WHERE id=?", (j,))
    assert "אחרי השינוי" in g.get(f"/job/{j}").get_data(as_text=True)
    mod.ex("UPDATE jobs SET phone='0501234567' WHERE id=?", (j,))
    t = make.user(name="שםפרטי"); assert "0501234567" in client(ip="10.170.7.2").login(t, "teen").get(f"/job/{j}").get_data(as_text=True).replace("-", "")
    p = g.get(f"/job/{j}").get_data(as_text=True); assert "שםפרטי" not in p and "0501234567" not in p.replace("-", "")
    mod.ex("UPDATE jobs SET active=0 WHERE id=?", (j,)); assert g.get(f"/job/{j}").status_code == 404
    mod._PC.clear(); mod._QC.clear()

def test_warm_pages_do_not_touch_the_database(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "QC_TTL", 60); monkeypatch.setattr(mod, "CACHE_TTL", 60); mod._PC.clear()
    e, uid = make.employer(); j = make.job(uid); g = client(ip="10.170.7.3"); urls = ("/", "/jobs", f"/job/{j}", "/map", "/faq", "/guides")
    for u in urls: g.get(u)
    log = []; orig = mod._run; monkeypatch.setattr(mod, "_run", lambda s, a=(): (log.append(s), orig(s, a))[1])
    for u in urls: assert g.get(u).status_code == 200
    assert not [s for s in log if "stats" not in s and "pub_ver" not in s]
