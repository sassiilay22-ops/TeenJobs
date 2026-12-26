"""בדיקות לחיזוק האבטחה של גרסה 11.3."""
import re


def _csp(r): return r.headers["Content-Security-Policy"]


def test_every_inline_script_has_this_pages_nonce(client):
    r = client().get("/")
    n = re.search(r"'nonce-([^']+)'", _csp(r)).group(1)
    page = r.get_data(as_text=True)
    tags = re.findall(r"<script(?![^>]*application/ld\+json)[^>]*>", page)
    assert tags and all(f'nonce="{n}"' in t for t in tags)


def test_nonce_changes_every_request(client):
    c = client()
    a = re.search(r"'nonce-([^']+)'", _csp(c.get("/"))).group(1)
    b = re.search(r"'nonce-([^']+)'", _csp(c.get("/"))).group(1)
    assert a != b


def test_no_inline_event_handlers_in_any_template(mod):
    for name, src in mod.T_all.items():
        assert not re.search(r"\son(click|submit|change|input|error|load)=\"", src), name


def test_csp_blocks_plugins_and_base_hijack(client):
    csp = _csp(client().get("/jobs"))
    for part in ("object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'"):
        assert part in csp


def test_injected_script_in_job_text_gets_no_nonce(client, make):
    _, uid = make.employer()
    jid = make.job(uid, title='<script>alert(1)</script>')
    page = client().get(f"/job/{jid}").get_data(as_text=True)
    assert "&lt;script&gt;alert(1)" in page and "<script nonce" not in page.split("&lt;script&gt;alert(1)")[0][-40:]


def test_reset_links_ignore_forged_host(mod, monkeypatch):
    monkeypatch.setattr(mod, "PROD", True)
    monkeypatch.setattr(mod, "PUBLIC_URL", "")
    monkeypatch.setattr(mod, "_HOSTS", ["teenjobs.example"])
    with mod.app.test_request_context("/forgot", base_url="https://evil.example"):
        assert mod.site() == "https://teenjobs.example"
    with mod.app.test_request_context("/forgot", base_url="https://teenjobs.example"):
        assert mod.site() == "https://teenjobs.example"


def test_short_admin_code_is_refused(mod, client, monkeypatch):
    monkeypatch.setattr(mod, "ADMIN_CODE", "1234")
    c = client(ip="10.77.0.1")
    c.post("/admin", {"code": "1234"})
    with c.c.session_transaction() as s: assert not s.get("admin")


def test_long_admin_code_works_and_alerts(mod, client, sent, monkeypatch):
    monkeypatch.setattr(mod, "ADMIN_CODE", "a-long-admin-code-123")
    c = client(ip="10.77.0.2")
    c.post("/admin", {"code": "a-long-admin-code-123"})
    with c.c.session_transaction() as s: assert s.get("admin")
    assert any("כניסה ללוח הניהול" in m[1] for m in sent)


def test_admin_mailbox_required_for_dashboard_and_chat(mod, client, sent, make, monkeypatch):
    email = "mailbox-admin@t.test"
    monkeypatch.setattr(mod, "ADMINS", {email})
    monkeypatch.setattr(mod, "LOGIN_CODE", False)
    monkeypatch.setattr(mod, "DEV_MODE", False)
    _, eid = make.employer()
    jid = make.job(eid)
    teen = make.user()
    tid = mod.q("SELECT id FROM users WHERE email=?", (teen,), True)["id"]
    aid = mod.ex("INSERT INTO apps(user_id,job_id,message) VALUES(?,?,?)", (tid, jid, "שלום"))
    chat = f"/chat/{aid}"
    c = client(ip="10.77.0.3")
    r = c.post("/register", {"email": email.upper(), "name": "דניאל", "pw": "password1", "agree": "1"})
    assert r.headers["Location"] == "/verify"
    with c.c.session_transaction() as s:
        assert not s.get("uid")

    legacy = client(ip="10.77.0.4").login(email)
    assert legacy.get("/admin/pay-preview").status_code == 404
    assert legacy.get(chat).status_code == 404
    assert 'name="code"' in legacy.get("/admin").get_data(as_text=True)
    assert legacy.get("/login").status_code == 200
    assert legacy.post("/login", {"email": email, "pw": "password1"}).headers["Location"] == "/verify"

    to, subject, _ = sent[-1]
    assert to == email
    code = re.search(r"\d{6}$", subject).group()
    assert legacy.post("/verify", {"code": code}).headers["Location"] == "/admin"
    assert legacy.get("/admin/pay-preview").status_code == 200
    assert legacy.get(chat).status_code == 200
    assert 'name="code"' not in legacy.get("/admin").get_data(as_text=True)


def test_admin_requires_delivery_and_rejects_an_ordinary_code(mod, client, sent, make, monkeypatch):
    email = make.user()
    c = client(ip="10.77.0.5")
    assert c.post("/login", {"email": email, "pw": "password1"}).headers["Location"] == "/verify"
    code = re.search(r"\d{6}$", sent[-1][1]).group()
    monkeypatch.setattr(mod, "ADMINS", {email})
    assert c.post("/verify", {"code": code}).status_code == 200

    sent.clear()
    fresh = client(ip="10.77.0.6")
    fresh.post("/login", {"email": email, "pw": "password1"})
    assert not sent  # No delivery provider: the admin code must not use the development mail path.
    monkeypatch.setattr(mod, "DEV_MODE", False)
    monkeypatch.setattr(mod, "send_mail", lambda *args: False)
    fresh.post("/login", {"email": email, "pw": "password1"})
    with fresh.c.session_transaction() as s:
        assert not s.get("uid") and not s.get("pending")
    assert fresh.get("/admin/pay-preview").headers["Location"].startswith("/login")


def test_security_txt(client):
    r = client().get("/.well-known/security.txt")
    assert r.status_code == 200 and "Contact:" in r.get_data(as_text=True) and "Expires:" in r.get_data(as_text=True)


def test_extra_headers(client):
    h = client().get("/").headers
    assert h["X-Frame-Options"] == "SAMEORIGIN" and h["Cross-Origin-Opener-Policy"] == "same-origin-allow-popups"
