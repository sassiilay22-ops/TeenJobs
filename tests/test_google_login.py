"""9.8: התחברות עם Google, וסימון משרות מלא יותר ל-Google for Jobs (מחוז ותאריך תפוגה)."""
import base64, json, re, time
from urllib.parse import urlparse, parse_qs
import pytest


def _idtok(**c):
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return b({"alg": "RS256"}) + "." + b(c) + ".sig"


@pytest.fixture
def google(mod, monkeypatch):
    monkeypatch.setattr(mod, "GOOGLE_CLIENT_ID", "cid.apps.googleusercontent.com"); monkeypatch.setattr(mod, "GOOGLE_CLIENT_SECRET", "sec")
    monkeypatch.setattr(mod, "G_ON", True); monkeypatch.setattr(mod, "LOGIN_CODE", False)
    who = {}
    def fake(code):
        assert code == "good-code"
        return json.loads(base64.urlsafe_b64decode(who["tok"].split(".")[1] + "==").decode())
    monkeypatch.setattr(mod, "_g_identity", fake)
    def go(c, email, sub="g-123", nonce_ok=True, verified=True, hd=None, qs=""):
        r = c.get("/auth/google" + qs)
        p = parse_qs(urlparse(r.headers["Location"]).query)
        assert p["scope"] == ["openid email profile"] and p["redirect_uri"][0].endswith("/auth/google/callback")
        who["tok"] = _idtok(aud=mod.GOOGLE_CLIENT_ID, iss="https://accounts.google.com", exp=time.time() + 300, sub=sub, email=email,
                            email_verified=verified, hd=hd, given_name="דניאל", nonce=p["nonce"][0] if nonce_ok else "x")
        return c.get("/auth/google/callback?" + "state=" + p["state"][0] + "&code=good-code")
    yield go


def test_button_only_when_configured(client, mod, monkeypatch):
    assert "כניסה עם Google" not in client().get("/login").get_data(as_text=True)
    monkeypatch.setattr(mod, "G_ON", True)
    assert "כניסה עם Google" in client().get("/login").get_data(as_text=True)
    assert 'href="/auth/google?role=employer"' in client().get("/register?role=employer").get_data(as_text=True)


def test_new_user_must_accept_terms(client, mod, google):
    c = client(ip="10.98.0.1")
    r = google(c, "newgoogle@t.test", sub="g-new-1", hd="t.test", qs="?role=employer")
    assert r.headers["Location"].endswith("/auth/google/new")
    assert not mod.q("SELECT 1 FROM users WHERE email='newgoogle@t.test'", (), True)
    page = c.get("/auth/google/new").get_data(as_text=True); assert "newgoogle@t.test" in page and 'value="דניאל"' in page
    r = c.post("/auth/google/new", {"name": "דניאל", "role": "employer"}); assert r.status_code == 400          # בלי אישור תנאים
    r = c.post("/auth/google/new", {"name": "דניאל", "role": "employer", "agree": "1"})
    assert r.status_code == 302 and r.headers["Location"] == "/switch/employer"
    u = mod.q("SELECT google_sub, terms_at FROM users WHERE email='newgoogle@t.test'", (), True)
    assert u["google_sub"] == "g-new-1" and u["terms_at"]


@pytest.mark.parametrize("bound_sub", [None, "g-original"])
def test_existing_email_cannot_authenticate_or_link(client, make, mod, google, bound_sub):
    e = make.user(email=f"existing-{bound_sub or 'unbound'}@gmail.com")
    mod.ex("UPDATE users SET google_sub=? WHERE email=?", (bound_sub, e))
    before = dict(mod.q("SELECT id, pw, google_sub FROM users WHERE email=?", (e,), True))
    c = client()
    assert google(c, e, sub="g-different").headers["Location"] == "/login"
    with c.c.session_transaction() as s:
        assert not any(key in s for key in ("uid", "g_at", "g_new"))
    assert dict(mod.q("SELECT id, pw, google_sub FROM users WHERE email=?", (e,), True)) == before


def test_returning_google_subject_wins_even_if_email_changes(client, make, mod, google):
    e = make.user()
    other = make.user()
    mod.ex("UPDATE users SET google_sub='g-returning' WHERE email=?", (e,))
    c = client()
    assert google(c, other, sub="g-returning").headers["Location"] == "/choose"
    with c.c.session_transaction() as s:
        assert s["uid"] == mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]


def test_third_party_google_email_cannot_start_signup(client, mod, google):
    c = client()
    assert google(c, "external@t.test").headers["Location"] == "/register"
    with c.c.session_transaction() as s: assert "g_new" not in s
    assert not mod.q("SELECT 1 FROM users WHERE email='external@t.test'", (), True)


def test_google_signup_cannot_take_email_registered_before_terms(client, make, mod, google):
    c = client()
    e = "signup-conflict@gmail.com"
    assert google(c, e).headers["Location"] == "/auth/google/new"
    make.user(email=e)
    assert c.post("/auth/google/new", {"name": "דניאל", "agree": "1"}).headers["Location"] == "/login"
    with c.c.session_transaction() as s: assert "uid" not in s and "g_new" not in s
    assert mod.q("SELECT google_sub FROM users WHERE email=?", (e,), True)["google_sub"] is None


def test_rejects_bad_state_nonce_and_unverified(client, mod, google):
    c = client(ip="10.98.0.3")
    assert google(c, "x1@t.test", nonce_ok=False).headers["Location"].endswith("/login")
    assert google(c, "x2@t.test", verified=False).headers["Location"].endswith("/login")
    assert c.get("/auth/google/callback?state=forged&code=good-code").headers["Location"].endswith("/login")
    with c.c.session_transaction() as s: assert not s.get("uid")


def test_banned_user_cannot_login_with_google(client, make, mod, google):
    e = make.user(name="חסום", age=17); mod.ex("UPDATE users SET banned=1, google_sub='g-ban' WHERE email=?", (e,))
    c = client(ip="10.98.0.4"); assert google(c, e, sub="g-ban").headers["Location"] == "/"
    with c.c.session_transaction() as s: assert not s.get("uid")
    mod.ex("UPDATE users SET banned=0 WHERE email=?", (e,))


def test_google_user_can_delete_account_right_after_login(client, mod, google):
    c = client(ip="10.98.0.5"); google(c, "deleteme@gmail.com", sub="g-del")
    c.post("/auth/google/new", {"name": "יואב", "role": "teen", "agree": "1"})
    with c.c.session_transaction() as s: s["t"] = "tok"
    assert "אין צורך בסיסמה" in c.get("/account").get_data(as_text=True)
    c.post("/account", {"via": "google"})
    assert not mod.q("SELECT 1 FROM users WHERE email='deleteme@gmail.com'", (), True)


def test_job_markup_has_region_and_valid_through(client, make, mod):
    biz, uid = make.employer(business="קפה בעיר"); jid = make.job(uid)
    mod.ex("UPDATE jobs SET approved=1, active=1, city='חיפה' WHERE id=?", (jid,))
    with mod.app.test_request_context(): mod.job_live(jid)
    page = client().get(f"/job/{jid}").get_data(as_text=True)
    ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
    jp = next(d for x in ld for d in (x if isinstance(x, list) else [x]) if d.get("@type") == "JobPosting")
    assert jp["jobLocation"]["address"]["addressRegion"] == "מחוז חיפה"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", jp["validThrough"]) and jp["validThrough"] > time.strftime("%Y-%m-%d")
    assert "streetAddress" not in jp["jobLocation"]["address"]        # הכתובת מוסתרת מאורחים, אז גם לא נשלחת ל-Google
