"""בדיקות לפני עלייה לאוויר: טופס תמיכה אמיתי, מדיניות פרטיות מלאה, הצהרת נגישות עם פרטי קשר, הגבלת דיווחים, ו-CSS שנשמר במטמון."""
import re

def test_support_form_sends_and_validates(client, sent):
    sent.clear()
    b = client().get("/support").get_data(as_text=True)
    assert 'action="/support"' in b and "תתעדכן בקרוב" not in b
    r = client(ip="10.40.0.1").post("/support", {"email": "bad", "topic": "נגישות", "msg": "שלום, יש בעיה בדף"})
    assert r.status_code == 400 and "אינה תקינה" in r.get_data(as_text=True) and not sent
    r = client(ip="10.40.0.1").post("/support", {"email": "a@b.co", "topic": "נגישות", "msg": "שלום, יש בעיה בדף המשרות"})
    assert r.status_code == 200 and "הפנייה נשלחה" in r.get_data(as_text=True)
    assert len(sent) == 1 and "נגישות" in sent[0][1] and "a@b.co" in sent[0][2]

def test_support_form_reports_failure(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "send_mail", lambda *a: False)
    r = client(ip="10.40.0.2").post("/support", {"email": "a@b.co", "msg": "הודעה ארוכה מספיק"})
    assert r.status_code == 502 and "השליחה נכשלה" in r.get_data(as_text=True)

def test_support_honeypot_and_rate_limit(client, sent):
    sent.clear()
    client(ip="10.40.0.3").post("/support", {"email": "a@b.co", "msg": "הודעה ארוכה מספיק", "website": "spam"})
    assert not sent
    c = client(ip="10.40.0.4")
    codes = [c.post("/support", {"email": "a@b.co", "msg": "הודעה ארוכה מספיק"}).status_code for _ in range(6)]
    assert codes[-1] == 429 and len(sent) == 5

def test_legal_pages_are_final_and_complete(client):
    for p in ("/privacy", "/terms", "/support"):
        assert "טיוטה" not in client().get(p).get_data(as_text=True), p
    b = client().get("/privacy").get_data(as_text=True)
    for word in ("Brevo", "PayPal", "Render", "Supabase", "Google Fonts", "עוגיית", "קטינים", "למחוק את החשבון"):
        assert word in b, word

def test_english_legal_pages_have_no_hebrew(client):
    c = client().lang("en")
    for p in ("/privacy", "/support", "/accessibility"):
        main = re.search(r'<main id="mn">(.*?)</main>', c.get(p).get_data(as_text=True), re.S).group(1)
        text = re.sub(r"<(script|style|select)[\s\S]*?</\1>|<[^>]+>", " ", main)
        assert not re.search(r"[֐-׿]{3,}", text), (p, re.findall(r"[֐-׿][֐-׿\s,.]{3,40}", text)[:3])

def test_accessibility_statement_has_contact(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "A11Y_NAME", "דנה כהן"); monkeypatch.setattr(mod, "A11Y_PHONE", "050-1234567")
    b = client().get("/accessibility").get_data(as_text=True)
    assert "רכז/ת הנגישות" in b and "דנה כהן" in b and "050-1234567" in b and 'href="/support"' in b

def test_report_limit_per_day(client, make, mod):
    biz, uid = make.employer()
    jobs = [make.job(uid) for _ in range(11)]
    t = client().login(make.user(), "teen")
    for j in jobs: t.post(f"/report/{j}", {"reason": "חשוד"})
    assert mod.q("SELECT COUNT(*) c FROM reports WHERE job_id IN (%s)" % ",".join(map(str, jobs)), (), True)["c"] == 10

def test_css_is_a_cached_file(client, mod):
    b = client().get("/").get_data(as_text=True)
    m = re.search(r'href="(/s/app-([0-9a-f]+)\.css)"', b)
    assert m and m.group(2) == mod.CSS_V and "<style>" not in b.split("</head>")[0]
    r = client().get(m.group(1))
    assert r.status_code == 200 and r.mimetype == "text/css" and "immutable" in r.headers["Cache-Control"]
    # 14.1: Plex Sans Hebrew לכל הטקסט (בלי פונט מונו), ו-Rubik רק ללוגו
    assert "family=Rubik:wght@400..800" in b and "IBM+Plex" not in b

def test_header_buttons_have_hebrew_names(client):
    b = client().get("/").get_data(as_text=True)
    assert 'aria-label="תפריט"' in b and 'aria-label="מצב כהה או בהיר"' in b and 'aria-label="English"' in b
    assert 'aria-label="Menu"' not in b and 'aria-label="Theme"' not in b

def test_login_code_email_is_text_with_big_code(mod, monkeypatch):
    monkeypatch.setitem(mod._SITE, "url", "https://example.org")
    h = mod.mail_html("TeenJobs – קוד הכניסה שלך: 482913", "שלום!\nקוד האימות שלך ל-TeenJobs הוא: 482913\nהקוד תקף ל-10 דקות.")
    assert ">482913</div>" in h and "code-top.jpg" not in h and "שלום!" in h

def test_email_branding_without_configuration_ignores_requests(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "PUBLIC_URL", "")
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    monkeypatch.setitem(mod._SITE, "url", mod._configured_site_url())
    assert client().get("/login", headers={"X-Forwarded-Proto": "http",
                                           "X-Forwarded-Host": "preview.example"}).status_code == 200
    html = mod.mail_html("Sign in", "Your code is 482913")
    assert "preview.example" not in html
    assert "<img" not in html and "<a " not in html

def test_email_branding_uses_and_escapes_deployment_url(mod, monkeypatch):
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://teenjobs.onrender.com")
    monkeypatch.setattr(mod, "PUBLIC_URL", "")
    assert mod._configured_site_url() == "https://teenjobs.onrender.com"
    monkeypatch.setattr(mod, "PUBLIC_URL", "https://example.org/teen&jobs/")
    monkeypatch.setitem(mod._SITE, "url", mod._configured_site_url())
    html = mod.mail_html("Sign in", "Your code is 482913")
    assert 'src="https://example.org/teen&amp;jobs/static/icon-192.png' in html
    assert 'href="https://example.org/teen&amp;jobs"' in html
    assert ">example.org/teen&amp;jobs</a>" in html
    monkeypatch.setattr(mod, "PUBLIC_URL", "ftp://example.org")
    assert mod._configured_site_url() == ""

def test_previous_code_still_works_after_resend(client, make, mod, sent):
    e = make.user(); c = client(ip="10.41.0.2")
    c.post("/login", {"email": e, "pw": "kelev-gesher-7", "agree": "1"}); first = re.search(r"\d{6}", sent[-1][1]).group(0)
    uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    mod.ex("UPDATE otps SET sent=sent-60 WHERE uid=?", (uid,))
    c.post("/resend"); second = re.search(r"\d{6}", sent[-1][1]).group(0)
    assert c.post("/verify", {"code": "000000" if first != "000000" else "111111"}).headers.get("Location") is None
    r = c.post("/verify", {"code": " " + first[:3] + " " + first[3:] + " "})
    assert r.status_code == 302 and "/login" not in r.headers["Location"] and "/verify" not in r.headers["Location"]

def test_login_with_code_from_email(client, make, mod, sent, monkeypatch):
    """הזרימה המלאה: סיסמה -> מייל מעוצב -> מעתיקים את הקוד מהמייל -> נכנסים."""
    monkeypatch.setitem(mod._SITE, "url", "https://example.org")
    e = make.user()
    c = client(ip="10.41.0.1")
    r = c.post("/login", {"email": e, "pw": "kelev-gesher-7", "agree": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/verify")
    to, subj, text = sent[-1]
    html = mod.mail_html(subj, text)
    code = re.search(r">(\d{6})</div>", html).group(1)
    assert code in subj and code in text
    r = c.post("/verify", {"code": code})
    assert r.status_code == 302 and "/verify" not in r.headers["Location"] and "/login" not in r.headers["Location"]


def test_double_submit_of_code_logs_in(client, make, mod, sent):
    """מילוי אוטומטי + לחיצה = הטופס נשלח פעמיים. שתי השליחות צריכות להכניס, לא להחזיר למסך ההתחברות."""
    e = make.user(); c = client(ip="10.41.0.3")
    c.post("/login", {"email": e, "pw": "kelev-gesher-7", "agree": "1"}); code = re.search(r"\d{6}", sent[-1][1]).group(0)
    with c.c.session_transaction() as s: old = dict(s)
    r1 = c.post("/verify", {"code": code})
    with c.c.session_transaction() as s: s.clear(); s.update(old)       # השליחה השנייה יוצאת עם העוגייה הישנה
    r2 = c.post("/verify", {"code": code})
    for r in (r1, r2):
        assert r.status_code == 302 and "/login" not in r.headers["Location"] and "/verify" not in r.headers["Location"]
    assert "/login" not in c.get("/login").headers.get("Location", "/login")

def test_db_pool_retries_dead_connection(mod, monkeypatch):
    """חיבור שנסגר בצד של המסד: מנסים שוב פעם אחת עם חיבור חדש."""
    class Err(Exception): pass
    class FakePg: OperationalError = Err; InterfaceError = Err
    class Conn:
        def __init__(s, dead): s.dead = dead; s.closed = 0; s.puts = 0
        def cursor(s):
            conn = s
            class Cur:
                def execute(self, sql, a):
                    if conn.dead: raise Err("gone")
                def fetchall(self): return [{"x": 1}]
            return Cur()
        def rollback(s): pass
    conns = [Conn(True), Conn(False)]; back = []
    class Pool:
        def getconn(s): return conns.pop(0)
        def putconn(s, c, close=False): back.append((c.dead, close))
    monkeypatch.setattr(mod, "PG", True); monkeypatch.setattr(mod, "psycopg2", FakePg, raising=False)
    monkeypatch.setitem(mod._POOL, "p", Pool())
    with mod.app.app_context():
        assert mod.q("SELECT 1") == [{"x": 1}]
    assert back == [(True, True), (False, False)]

def test_login_without_email_code(client, make, mod, sent, monkeypatch):
    """כשהקוד במייל כבוי (ברירת המחדל באתר): סיסמה נכונה = נכנסים מיד, בלי מייל."""
    monkeypatch.setattr(mod, "LOGIN_CODE", False); sent.clear()
    e = make.user(); c = client(ip="10.41.0.4")
    assert "נכנסים עם האימייל והסיסמה" in c.get("/login").get_data(as_text=True)
    r = c.post("/login", {"email": e, "pw": "kelev-gesher-7", "agree": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/choose") and not sent
    assert c.get("/choose").status_code == 200
    assert c.post("/login", {"email": e, "pw": "wrong-pass"}).status_code in (302, 400)
    c2 = client(ip="10.41.0.5")
    r = c2.post("/register", {"name": "רוני", "email": "new9@t.test", "pw": "kelev-gesher-7", "role": "teen", "agree": "1"})
    assert r.status_code == 302 and r.headers["Location"] == "/switch/teen" and not sent
    assert client(ip="10.41.0.6").post("/login", {"email": e, "pw": "wrong-pass"}).status_code == 400
