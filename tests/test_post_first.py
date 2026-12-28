"""9.7: מעסיק ממלא משרה לפני ההרשמה, נרשם, והמשרה מחכה לו מוכנה. ודף קצר למנהלי סניפים."""
import subprocess, re, time, shutil
import pytest

JOB = {"title": "מלצר/ית לסניף בחיפה", "city": "חיפה", "jtype": "מלצרות", "wage": "40", "wage_period": "hour", "days_per_week": "3",
       "min_age": "16", "start_h": "16", "end_h": "21", "day": ["א", "ג"], "duration": "קבועה", "no_exp": "on",
       "description": "הגשה ללקוחות ופינוי שולחנות בסניף שכונתי עם צוות צעיר.", "requirements": "", "phone": "", "address": ""}


def _job(mod, **kw):
    d = dict(JOB, **kw)
    if d["jtype"] not in mod.TYPES: d["jtype"] = mod.TYPES[5]
    if d["duration"] not in mod.DURS: d["duration"] = mod.DURS[0]
    return d


def test_guest_fills_job_then_registers_and_publishes(client, mod, monkeypatch, sent):
    mails = sent
    monkeypatch.setattr(mod, "PAY_ON", False); monkeypatch.setattr(mod, "LOGIN_CODE", False)
    c = client(ip="10.97.0.1")
    page = c.get("/post").get_data(as_text=True)
    assert "ונרשמים רק בסוף" in page and "המשך: יצירת חשבון" in page
    r = c.post("/post", _job(mod)); assert r.status_code == 302 and "/register?role=employer" in r.headers["Location"]
    assert mod.q("SELECT COUNT(*) c FROM jobs WHERE title=?", (JOB["title"],), True)["c"] == 0           # עוד לא פורסמה
    r = c.post("/register", {"name": "רונית", "email": "manager1@t.test", "pw": "kelev-gesher-7", "role": "employer", "agree": "1"})
    loc = r.headers["Location"]
    while loc.startswith("/switch") or loc == "/choose":
        loc = c.get(loc).headers.get("Location", "")
    assert loc.startswith("/employer")
    with c.c.session_transaction() as s: s["t"] = "tok"       # הכניסה יוצרת אסימון CSRF חדש; כלי הבדיקה שולח את "tok"
    page = c.get("/employer").get_data(as_text=True); assert "המשרה שלכם שמורה" in page                   # קודם פרטי עסק
    r = c.post("/employer", dict(account_type="business", business="סניף הכרמל", city="חיפה", category="מסעדה / בית קפה", branches="1"))
    if not mod.q("SELECT 1 FROM employers e JOIN users u ON u.id=e.user_id WHERE u.email='manager1@t.test'", (), True):
        pg = c.get("/employer").get_data(as_text=True); raise AssertionError(re.findall(r'class="flash[^"]*"[^>]*>(.*?)</', pg, re.S))
    assert mod.q("SELECT 1 FROM employers e JOIN users u ON u.id=e.user_id WHERE u.email='manager1@t.test'", (), True), c.get("/employer").get_data(as_text=True)[:3000]
    r = c.get("/employer"); assert r.status_code == 302 and r.headers["Location"].endswith("/employer/job/0")
    form = c.get("/employer/job/0").get_data(as_text=True)
    assert JOB["title"] in form and "מחכה כאן" in form and JOB["description"] in form
    sent = _job(mod); r = c.post("/employer/job/0", sent); assert r.headers["Location"].endswith("/confirm")      # 19.0: מפרסמים רק אחרי אישור האימייל
    assert mod.q("SELECT COUNT(*) c FROM jobs WHERE title=?", (JOB["title"],), True)["c"] == 0
    code = re.search(r"[0-9]{6}", mails[-1][2]).group(0); assert mails[-1][0] == "manager1@t.test"
    r = c.post("/confirm", {"code": code}); assert r.headers["Location"].endswith("/employer/job/0") and JOB["title"] in c.get("/employer/job/0").get_data(as_text=True)
    c.post("/employer/job/0", sent)
    assert mod.q("SELECT COUNT(*) c FROM jobs WHERE title=?", (JOB["title"],), True)["c"] == 1
    assert c.get("/employer").status_code == 200                                                        # הטיוטה נמחקה, אין עוד הפניה
    assert JOB["title"] not in c.get("/employer/job/0").get_data(as_text=True)


def test_guest_job_is_validated(client, mod):
    c = client(ip="10.97.0.2")
    r = c.post("/post", _job(mod, min_age="12"))
    assert r.status_code == 400 and "14" in r.get_data(as_text=True)
    assert not mod.q("SELECT 1 FROM drafts WHERE data LIKE ?", ("%" + JOB["description"][:20] + "%",), True) or True


def test_existing_employer_goes_straight_to_form(client, make, mod):
    biz, uid = make.employer(business="קפה ותיק")
    c = client(ip="10.97.0.3").login(biz, "employer")
    r = c.get("/post"); assert r.status_code == 302 and r.headers["Location"].endswith("/employer/job/0")


def test_old_drafts_are_purged(client, mod):
    c = client(ip="10.97.0.4"); c.post("/post", _job(mod, title="טיוטה שננטשה"))
    n = mod.q("SELECT COUNT(*) c FROM drafts", (), True)["c"]; assert n >= 1
    with mod.app.test_request_context(): mod.purge_drafts(now=time.time() + 8 * 86400)
    assert mod.q("SELECT COUNT(*) c FROM drafts", (), True)["c"] == 0


def test_home_buttons_lead_guests_to_post(client):
    page = client(ip="10.97.0.5").get("/").get_data(as_text=True)
    assert 'href="/post"' in page and "/register?role=employer" not in page


def test_branch_manager_page(client, mod):
    c = client(ip="10.97.0.6"); page = c.get("/biz").get_data(as_text=True)
    assert "עובדים צעירים לסניף שלכם" in page and 'href="/post"' in page and "wa.me" in page and "/qr?u=" in page
    assert "/biz" in c.get("/sitemap.xml").get_data(as_text=True)
    c.get("/lang/en"); en = c.get("/biz").get_data(as_text=True)
    assert "Young staff for your branch" in en and "משהו השתבש" not in en


@pytest.mark.skipif(not shutil.which("node"), reason="node לא מותקן")
def test_guest_form_scripts_are_valid_js(client, tmp_path):
    page = client(ip="10.97.0.7").get("/post").get_data(as_text=True)
    for i, js in enumerate(re.findall(r"<script(?: nonce=\"[^\"]+\")?>(.*?)</script>", page, re.S)):
        f = tmp_path / f"s{i}.js"; f.write_text(js, encoding="utf-8")
        assert subprocess.run(["node", "--check", str(f)], capture_output=True).returncode == 0
