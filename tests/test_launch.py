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
    for word in ("Brevo", "PayPal", "Render", "Neon", "Google Fonts", "עוגיית", "קטינים", "למחוק את החשבון"):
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
    assert "wght@400..900" in b

def test_header_buttons_have_hebrew_names(client):
    b = client().get("/").get_data(as_text=True)
    assert 'aria-label="תפריט"' in b and 'aria-label="מצב כהה או בהיר"' in b and 'aria-label="English"' in b
    assert 'aria-label="Menu"' not in b and 'aria-label="Theme"' not in b

def test_login_code_email_uses_image_design(mod, monkeypatch):
    monkeypatch.setitem(mod._SITE, "url", "https://example.org")
    h = mod.mail_html("TeenJobs – קוד הכניסה שלך: 482913", "שלום!\nקוד האימות שלך ל-TeenJobs הוא: 482913\nהקוד תקף ל-10 דקות.")
    assert "/static/mail/code-top.jpg" in h and ">482913</td>" in h and "code-bot.jpg" in h
    en = mod.mail_html("TeenJobs – Your login code: 482913", "Your TeenJobs code is: 482913")
    assert "code-top.jpg" not in en and "482913" in en
    other = mod.mail_html("TeenJobs – משרה חדשה", "יש משרה חדשה באזור שלך")
    assert "code-top.jpg" not in other
    for n in ("top", "ml", "mr", "bot"):
        assert mod.app.test_client().get(f"/static/mail/code-{n}.jpg").status_code == 200
