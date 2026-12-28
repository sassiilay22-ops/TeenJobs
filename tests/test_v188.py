"""18.8: בטיחות בצ'אט ובשמות, החלפת אימייל, מחיקת משרה, הודעה למועמדים ושליחה חוזרת של מיילים."""
import io, re, time, urllib.error
import pytest

PW = "kelev-gesher-7"

def _one(mod, sql, a=()): return mod.q(sql, a, True)
def _msgs(c):
    with c.c.session_transaction() as s: return " | ".join(x[1] for x in s.pop("_flashes", []))

@pytest.fixture
def adm(client):
    c = client()
    with c.c.session_transaction() as s: s["admin"] = True
    return c

@pytest.fixture
def pair(client, make, mod):
    """מעסיק, משרה באוויר ונערה שהגישה אליה."""
    class P: pass
    p = P(); p.biz, p.uid = make.employer(); p.job = make.job(p.uid); p.teen = make.user(name="נועה כהן")
    p.tc = client().login(p.teen, "teen"); p.tc.post(f"/apply/{p.job}", {"message": ""}); p.ec = client().login(p.biz, "employer")
    p.app = _one(mod, "SELECT id FROM apps WHERE job_id=?", (p.job,))["id"]
    p.say = lambda c: c.post(f"/chat/{p.app}", {"body": "שלום, מתי נוח לך?", "ajax": "1"}).status_code
    return p

# ---------- בטיחות ----------
def test_reported_job_closes_chat_and_status_updates(pair, client, make, mod, adm, sent):
    assert pair.say(pair.ec) == 200
    mod.ex("UPDATE employers SET verified=0 WHERE user_id=?", (pair.uid,))
    client().login(make.user(), "teen").post(f"/report/{pair.job}", {"reason": "מסוכן"})
    assert pair.say(pair.ec) == 400 and pair.say(pair.tc) == 400
    h = pair.tc.get(f"/chat/{pair.app}"); assert h.status_code == 200 and "ירדה מהאתר לבדיקה" in h.text and 'id="cf"' not in h.text and "מתי נוח לך?" in h.text
    pair.ec.post(f"/employer/app/{pair.app}", {"status": mod.STATUSES[2]})
    assert _one(mod, "SELECT status FROM apps WHERE id=?", (pair.app,))["status"] != mod.STATUSES[2]
    adm.post("/admin", {"act": "approve", "id": str(pair.job)})      # המנהל בדק ואישר: הכול חוזר
    assert client().get(f"/job/{pair.job}").status_code == 200 and pair.say(pair.ec) == 200

def test_held_job_is_not_republished_by_the_automatic_check(pair, mod, adm, monkeypatch):
    monkeypatch.setattr(mod, "ai_review", lambda *a, **k: ("approve", 0, "", {})); monkeypatch.setattr(mod, "AI_AUTO_APPROVE", True)
    adm.post("/admin", {"act": "hide", "id": str(pair.job)})
    with mod.app.test_request_context("/"): assert mod._ai_job(pair.job) != "published"
    assert _one(mod, "SELECT approved FROM jobs WHERE id=?", (pair.job,))["approved"] == 0

def test_rejected_business_disappears(pair, client, make, adm):
    other = make.job(make.employer()[1])
    adm.post("/admin", {"act": "vstatus", "id": str(pair.uid), "v": "rejected"})
    assert client().get(f"/job/{pair.job}").status_code == 404 and pair.say(pair.ec) == 400
    assert client().get(f"/job/{other}").status_code == 200

def test_renamed_business_goes_back_to_review(pair, client, mod, sent):
    f = {"account_type": "business", "city": "חיפה", "about": "", "branches": "1", "category": mod.BIZ_CATS[0]}
    pair.ec.post("/employer", {**f, "business": "הקפה של דנה"}); assert client().get(f"/job/{pair.job}").status_code == 200      # אותו שם: לא קורה כלום
    pair.ec.post("/employer", {**f, "business": "ארומה ישראל"})
    assert client().get(f"/job/{pair.job}").status_code == 404 and "חזרו לבדיקה" in _msgs(pair.ec)
    assert any("ארומה ישראל" in m[1] and "הקפה של דנה" in m[2] for m in sent)

def test_rating_shows_first_name_only(pair, client, mod):
    mod.ex("UPDATE apps SET status=? WHERE id=?", (mod.STATUSES[3], pair.app))
    pair.tc.post(f"/rate/{pair.job}", {"stars": "4", "comment": "היה נחמד"})
    h = client().get(f"/job/{pair.job}").text; assert "<b>נועה</b>" in h and "כהן" not in h

# ---------- אימייל וסיסמה ----------
def _link(sent, to): return re.search(r"/account/email/\S+", next(m[2] for m in sent if m[0] == to)).group(0)

def test_change_email(client, make, mod, sent):
    old = make.user(); c = client(ip="10.188.0.1").login(old, "teen"); new = "fixed1@t.test"; sent.clear()
    c.post("/account", {"act": "email", "new_email": new, "pw": "wrong"}); assert not sent
    c.post("/account", {"act": "email", "new_email": new.upper(), "pw": PW}); link = _link(sent, new)
    c.get(link); assert _one(mod, "SELECT 1 FROM users WHERE email=?", (old,))      # פתיחה לבד (סורק מיילים) לא משנה
    r = client(ip="10.188.0.2").post(link); assert r.status_code == 302 and "/login" in r.location      # מי שלא מחובר לא יכול
    client(ip="10.188.0.2").login(make.user(), "teen").post(link); assert _one(mod, "SELECT 1 FROM users WHERE email=?", (old,))      # גם לא חשבון אחר
    c.post(link); assert _one(mod, "SELECT 1 FROM users WHERE email=?", (new,)) and not _one(mod, "SELECT 1 FROM users WHERE email=?", (old,))
    assert any(m[0] == old and new not in m[2] for m in sent) and new in c.get("/account").text
    c.post(link); assert "אינו תקין" in _msgs(c)      # חד-פעמי

def test_change_email_refuses_taken_and_admin(client, make, mod, sent):
    a, b = make.user(), make.user(); c = client(ip="10.188.0.3").login(a, "teen"); sent.clear()
    for bad in (b, a, "לא אימייל", *list(mod.ADMINS)[:1]): c.post("/account", {"act": "email", "new_email": bad, "pw": PW})
    assert not sent and _one(mod, "SELECT 1 FROM users WHERE email=?", (a,))

def test_old_mailbox_cannot_reset_after_change(client, make, mod, sent):
    old = make.user(); sent.clear(); client(ip="10.188.0.4").post("/forgot", {"email": old})
    reset = re.search(r"/reset/\S+", sent[-1][2]).group(0); assert client().get(reset).status_code == 200
    c = client(ip="10.188.0.4").login(old, "teen"); c.post("/account", {"act": "email", "new_email": "fixed2@t.test", "pw": PW}); c.post(_link(sent, "fixed2@t.test"))
    assert client().get(reset).status_code == 302

def test_login_returns_to_email_link(mod):
    with mod.app.test_request_context("/"): assert mod.after_login("/account/email/abc") == "/account/email/abc"

def test_resets_do_not_block_the_network(client, make, sent):
    ip = "10.188.0.9"
    for i in range(10): client(ip=ip).post("/forgot", {"email": f"x{i}@t.test"})
    u = make.user(); sent.clear(); client(ip=ip).post("/forgot", {"email": u}); assert any(m[0] == u for m in sent)
    for i in range(12): client(ip=ip).post("/login", {"email": f"y{i}@t.test", "pw": "zzzzzzzz1"})
    assert client(ip=ip).post("/login", {"email": u, "pw": PW}).status_code == 302
    for i in range(30): client(ip=ip).post("/forgot", {"email": f"z{i}@t.test"})
    c = client(ip=ip); c.post("/forgot", {"email": make.user()}); assert "יותר מדי" in _msgs(c)      # עדיין יש תקרה

# ---------- מועמדים ומחיקת משרה ----------
@pytest.mark.parametrize("act", ["ban", "delete_emp"])
def test_applicants_hear_when_employer_is_removed(pair, client, make, mod, adm, sent, act):
    gone = make.user(); g = client().login(gone, "teen"); g.post(f"/apply/{pair.job}", {"message": ""})
    mod.ex("UPDATE apps SET status=? WHERE user_id=(SELECT id FROM users WHERE email=?)", (mod.WITHDRAWN, gone)); sent.clear()
    adm.post("/admin", {"act": act, "id": str(pair.uid)})
    assert [m[0] for m in sent].count(pair.teen) == 1 and gone not in [m[0] for m in sent]

def test_employer_deletes_job(pair, client, make, mod, adm, sent):
    assert f"/employer/job/{pair.job}/delete" in pair.ec.get("/employer").text
    client().login(make.employer()[0], "employer").post(f"/employer/job/{pair.job}/delete"); assert client().get(f"/job/{pair.job}").status_code == 200      # רק הבעלים
    pair.say(pair.ec); sent.clear(); pair.ec.post(f"/employer/job/{pair.job}/delete")
    assert any(m[0] == pair.teen for m in sent) and client().get(f"/job/{pair.job}").status_code == 404
    assert f"/employer/job/{pair.job}/" not in pair.ec.get("/employer").text
    for u in ("", "/copy", "/applicants"): assert pair.ec.get(f"/employer/job/{pair.job}{u}").status_code == 404
    pair.ec.post(f"/employer/job/{pair.job}/toggle"); adm.post("/admin", {"act": "approve", "id": str(pair.job)})
    assert _one(mod, "SELECT active FROM jobs WHERE id=?", (pair.job,))["active"] == 0      # לא חוזרת לחיים
    assert pair.say(pair.ec) == 400 and "מתי נוח לך?" in pair.tc.get(f"/chat/{pair.app}").text      # הנערה עדיין יכולה לקרוא ולדווח
    mod.purge_gone(); assert _one(mod, "SELECT 1 FROM apps WHERE id=?", (pair.app,))
    mod.purge_gone(time.time() + 31 * 86400)
    assert not _one(mod, "SELECT 1 FROM apps WHERE id=?", (pair.app,)) and not _one(mod, "SELECT 1 FROM messages WHERE app_id=?", (pair.app,))
    assert not mod.first_free(pair.uid)      # מחיקה לא מחזירה את המשרה החינמית

def test_job_under_review_cannot_be_deleted(pair, mod, adm):
    adm.post("/admin", {"act": "hide", "id": str(pair.job)}); pair.ec.post(f"/employer/job/{pair.job}/delete")
    assert _one(mod, "SELECT hold FROM jobs WHERE id=?", (pair.job,))["hold"] == 1

# ---------- שליחה חוזרת ----------
def test_failed_mail_is_kept_and_sent_later(mod, monkeypatch):
    mod.ex("DELETE FROM mailq"); mod.ex("DELETE FROM stats"); up = [False]; got = []
    def send(*m):
        mod._ML.drop = False
        if up[0]: got.append(m)
        return up[0]
    monkeypatch.setattr(mod, "send_mail", send)
    for i in range(3): mod.send_keep(f"q{i}@t.test", "נושא", "גוף")
    n = lambda: _one(mod, "SELECT COUNT(*) c FROM mailq")["c"]
    now = time.time(); assert n() == 3 and mod.mail_retry(now) == 0      # עוד לא הגיע הזמן
    assert mod.mail_retry(now + 700) == 0 and n() == 3 and _one(mod, "SELECT SUM(tries) s FROM mailq")["s"] == 1      # הספק עוד נפול: מנסים אחד ועוצרים
    up[0] = True; assert mod.mail_retry(now + 3000) == 3 and n() == 0 and got[0] == ("q0@t.test", "נושא", "גוף")
    up[0] = False; mod.send_keep("old@t.test", "a", "b"); mod.mail_retry(now + 5 * 86400); assert n() == 0      # אחרי 4 ימים מוותרים

def test_retry_leaves_room_in_daily_quota(mod, monkeypatch):
    mod.ex("DELETE FROM mailq"); mod.ex("DELETE FROM stats"); monkeypatch.setattr(mod, "send_mail", lambda *m: False); mod.send_keep("q@t.test", "a", "b")
    monkeypatch.setattr(mod, "send_mail", lambda *m: True); mod.ex("INSERT INTO stats(d, k, n) VALUES(?,'mail',?)", (mod.il_day(), mod.MAIL_DAY_LIMIT - 40))
    assert mod.mail_retry(time.time() + 700) == 0
    mod.ex("DELETE FROM stats"); mod.ex("DELETE FROM mailq")

@pytest.mark.parametrize("code,body,drop", [(400, b"email is not valid", True), (400, b"not_enough_credits", False), (402, b"", False), (429, b"", False), (503, b"", False), (None, b"", False)])
def test_which_failures_are_worth_retrying(monkeypatch, code, body, drop):
    import importlib.util, app as A
    src = open(A.__file__, encoding="utf-8").read(); f = src[src.index("_ML = threading.local()"):src.index("def send_keep(")]      # הפונקציה האמיתית (conftest מחליף אותה)
    ns = dict(vars(A), DEV_MODE=False, BREVO_API_KEY="", RESEND_API_KEY="k", stat=lambda *a: None); exec(f, ns)
    def boom(*a, **k): raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(body)) if code else OSError("net")
    monkeypatch.setattr(A.urllib.request, "urlopen", boom); monkeypatch.setattr(A.time, "sleep", lambda s: None)
    assert ns["send_mail"]("a@b.co", "s", "t") is False and ns["_ML"].drop is drop

def test_english_texts(pair, client, make, mod):
    pair.ec.lang("en"); h = pair.ec.get("/employer").text; assert "Delete this job?" in h
    c = client().login(make.user(), "teen").lang("en"); h = c.get("/account").text; assert "Change email" in h and "New email" in h and "Send link" in h
