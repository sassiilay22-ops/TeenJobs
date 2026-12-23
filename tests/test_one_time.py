"""משרה חד-פעמית של אדם פרטי (14.3): תאריך אחד וחלון שעות במקום ימים קבועים, עם אותן בדיקות חוק עבודת הנוער ואותה בדיקת מנהל."""
from datetime import timedelta


def _next(mod, weekday, at_least=2):
    """התאריך הקרוב (בעוד לפחות at_least ימים) שהוא יום weekday (שני=0 ... ראשון=6)."""
    d = mod.il_today() + timedelta(days=at_least)
    while d.weekday() != weekday: d += timedelta(days=1)
    return d

def _once(mod, d, **kw):
    f = dict(title="הוצאת כלב לטיול, פעם אחת", city="חיפה", jtype=mod.TYPES[1], wage="50", wage_period="job", min_age="15", start_h="17", end_h="18",
             days_per_week="3", duration=mod.ONCE, job_date=d.isoformat(), description="להוציא את הכלב שלנו לטיול של שעה בשכונה, פעם אחת בלבד", requirements="")
    f.update(kw); return f

def _sweep(mod):
    with mod.app.test_request_context(): mod.stale_jobs()

def _private(make, mod, client, ip):
    e = make.user(name="דנה", age=None); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    c = client(ip=ip).login(e, "employer")
    assert c.post("/employer", {"account_type": "private", "business": "משפחת לוי", "city": "חיפה", "reg_no": "", "about": ""}).status_code == 302
    return c, uid


def test_once_validation(mod):
    tue = _next(mod, 1)
    with mod.app.test_request_context():
        assert not mod.validate_job(_once(mod, tue))
        assert any("בחרו את התאריך" in e for e in mod.validate_job(_once(mod, tue, job_date="")))
        assert any("כבר עבר" in e for e in mod.validate_job(_once(mod, mod.il_today() - timedelta(days=1))))
        assert any("מראש" in e for e in mod.validate_job(_once(mod, mod.il_today() + timedelta(days=mod.ONCE_AHEAD + 1))))
        assert any("לא לפי חודש" in e for e in mod.validate_job(_once(mod, tue, wage_period="month", wage="2000")))
        # חוק עבודת הנוער לפי היום בשבוע של התאריך
        sat, fri = _next(mod, 5), _next(mod, 4)
        assert any("שבת" in e for e in mod.validate_job(_once(mod, sat)))
        assert not mod.validate_job(_once(mod, sat, min_age="18", wage="60"))                 # בגירים: לא חוק עבודת הנוער
        assert any("כניסת השבת" in e for e in mod.validate_job(_once(mod, fri)))              # שישי 17:00-18:00
        assert not mod.validate_job(_once(mod, fri, start_h="10", end_h="12", wage="60"))
        # הבדיקות הרגילות עדיין חלות: שעות לילה ושכר מינימום לסכום הכולל
        assert any("22:00" in e for e in mod.validate_job(_once(mod, tue, min_age="16", start_h="21", end_h="23", wage="100")))
        assert any("מינימום" in e for e in mod.validate_job(_once(mod, tue, wage="10")))
        # משרה קבועה לא צריכה תאריך
        assert not any("תאריך" in e for e in mod.validate_job(_once(mod, tue, duration=mod.DURS[0], job_date="", wage_period="hour", wage="40")))


def test_private_posts_one_time_job(client, make, mod, sent):
    c, uid = _private(make, mod, client, "10.61.0.1")
    form = c.get("/employer/job/0").get_data(as_text=True)
    assert 'name="job_date"' in form and "דוג ווקר חד-פעמי" in form and "חד-פעמית" in form
    tue = _next(mod, 1)
    c.post("/employer/job/0", _once(mod, tue, day=["א"]))       # ימים שנשלחו בטעות נדרסים לפי התאריך
    j = mod.q("SELECT * FROM jobs WHERE employer_id=?", (uid,), True)
    assert j and j["duration"] == mod.ONCE and j["job_date"] == tue.isoformat()
    assert j["days"] == "ג" and j["days_per_week"] == 0
    assert j["approved"] == 0                                    # אדם פרטי לא מאומת: מחכה לאישור המנהל, כמו כל משרה
    assert any("ממתינה לאישור" in s and f"חד-פעמית בתאריך {tue:%d/%m/%Y}" in b for _, s, b in sent)
    # שבת לנוער נחסמת גם כאן
    c.post("/employer/job/0", _once(mod, _next(mod, 5), title="עוד טיול עם הכלב בשבת"))
    assert not mod.q("SELECT 1 FROM jobs WHERE employer_id=? AND title=?", (uid, "עוד טיול עם הכלב בשבת"), True)
    # עריכה למשרה קבועה מנקה את התאריך
    c.post(f"/employer/job/{j['id']}", _once(mod, tue, duration=mod.DURS[0], job_date="", wage_period="hour", wage="40", day=["ב"], days_per_week="1"))
    j2 = mod.q("SELECT * FROM jobs WHERE id=?", (j["id"],), True)
    assert j2["job_date"] is None and j2["days"] == "ב"


def test_one_time_page_and_expiry(client, make, mod):
    _, uid = make.employer(business="משפחת כהן")
    jid = make.job(uid, title="הוצאת כלב פעם אחת", jtype=mod.TYPES[1], min_age=15)
    tue = _next(mod, 1)
    mod.ex("UPDATE jobs SET duration=?, job_date=?, start_h=17, end_h=18 WHERE id=?", (mod.ONCE, tue.isoformat(), jid))
    page = client(ip="10.61.0.2").get(f"/job/{jid}").get_data(as_text=True)
    assert f"{tue:%d/%m}" in page and "עבודה חד-פעמית" in page
    with mod.app.test_request_context():
        ld = mod.job_ld(mod.q("SELECT j.*, e.business FROM jobs j JOIN employers e ON e.user_id=j.employer_id WHERE j.id=?", (jid,), True))
    assert ld[0]["validThrough"].startswith(tue.isoformat() + "T18:00") and ld[0]["employmentType"] == "TEMPORARY"
    # לפני התאריך נשארת, אחרי התאריך יורדת לבד (בלי מייל "עדיין רלוונטית?")
    _sweep(mod); assert mod.q("SELECT active FROM jobs WHERE id=?", (jid,), True)["active"] == 1
    mod.ex("UPDATE jobs SET job_date=? WHERE id=?", ((mod.il_today() - timedelta(days=1)).isoformat(), jid))
    _sweep(mod); assert mod.q("SELECT active FROM jobs WHERE id=?", (jid,), True)["active"] == 0


def test_cannot_apply_after_date(client, make, mod):
    _, uid = make.employer(business="משפחת אבן")
    jid = make.job(uid, title="טיול עם כלב", jtype=mod.TYPES[1], min_age=15)
    mod.ex("UPDATE jobs SET duration=?, job_date=? WHERE id=?", (mod.ONCE, (mod.il_today() - timedelta(days=1)).isoformat(), jid))
    t = make.user(age=16); c = client(ip="10.61.0.3").login(t, "teen")
    c.post(f"/apply/{jid}", {"message": "היי, אשמח לעזור עם הכלב"})
    assert not mod.q("SELECT 1 FROM apps WHERE job_id=?", (jid,), True)
    mod.ex("UPDATE jobs SET job_date=? WHERE id=?", (_next(mod, 1).isoformat(), jid))      # תאריך עתידי: אפשר להגיש
    c.post(f"/apply/{jid}", {"message": "היי, אשמח לעזור עם הכלב"})
    assert mod.q("SELECT 1 FROM apps WHERE job_id=?", (jid,), True)
