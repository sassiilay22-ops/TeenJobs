"""13.1: טווח שכר (למשל 30–50 ₪), אפשרות לא להציג שכר, ושכפול משרה לעיר אחרת."""
import json, re


def _form(mod, **kw):
    f = dict(title="מדריך/ה בקייטנת קיץ", city="חיפה", jtype=mod.TYPES[3], wage="30", wage_max="50", wage_period="hour", min_age="16",
             start_h="8", end_h="14", days_per_week="5", duration=mod.DURS[0], description="הדרכת ילדים בקייטנת קיץ עם צוות צעיר ונעים",
             requirements="", day=["א", "ב"])
    f.update(kw); return f


def test_range_checked_by_lower_amount(mod):
    assert mod.validate_job(_form(mod)) == []                                   # 30 עד 50 לגיל 16: הסכום הנמוך מעל המינימום לגיל
    assert any("נמוך מהמינימום" in e for e in mod.validate_job(_form(mod, min_age="18")))   # מגיל 18 המינימום גבוה מ-30
    assert any("גבוה מהראשון" in e for e in mod.validate_job(_form(mod, wage="50", wage_max="30")))
    assert any("צריך להיות מספר" in e for e in mod.validate_job(_form(mod, wage_max="abc")))
    assert any("לא סבירה" in e for e in mod.validate_job(_form(mod, wage_max="5000")))
    assert mod.validate_job(_form(mod, wage_max="")) == []                     # בלי טווח, כמו קודם


def test_hidden_wage_still_checked_against_law(mod):
    assert any("נמוך מהמינימום" in e for e in mod.validate_job(_form(mod, wage="10", wage_max="", wage_hide="on")))


def test_pay_text(mod):
    assert mod.pay_num({"wage": 30.0, "wage_max": 50.0, "wage_hide": 0}) == "30–50"
    assert mod.pay_num({"wage": 40.0, "wage_max": None, "wage_hide": 0}) == "40"
    assert mod.pay_num({"wage": 40.0, "wage_max": None, "wage_hide": 1}) is None
    assert mod.pay_txt_he({"wage": 30.0, "wage_max": 50.0, "wage_hide": 0, "wage_period": "hour"}) == "30–50 ₪ לשעה"
    assert mod.pay_txt_he({"wage": 40.0, "wage_max": None, "wage_hide": 1, "wage_period": "hour"}) == "שכר לפי תפקיד וניסיון"
    assert "לא מוצג" in mod.pay_admin({"wage": 40.0, "wage_max": None, "wage_hide": 1})


def _post(client, make, mod, ip, **kw):
    e, uid = make.employer()
    c = client(ip=ip).login(e, "employer")
    r = c.post("/employer/job/0", _form(mod, **kw)); assert r.status_code == 302
    j = mod.q("SELECT * FROM jobs WHERE employer_id=? ORDER BY id DESC LIMIT 1", (uid,), True)
    mod.ex("UPDATE jobs SET approved=1, active=1 WHERE id=?", (j["id"],))
    return c, j


def test_range_job_is_saved_and_shown(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", False)
    c, j = _post(client, make, mod, "10.131.0.1")
    assert (j["wage"], j["wage_max"], j["wage_hide"]) == (30, 50, 0)
    page = client().get(f"/job/{j['id']}").get_data(as_text=True)
    assert "30–50" in page and "החישוב לפי הסכום הנמוך" in page
    ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S)]
    flat = [x for d in ld for x in (d if isinstance(d, list) else [d])]
    sal = [x.get("baseSalary") for x in flat]
    assert {"minValue": 30, "maxValue": 50}.items() <= [s for s in sal if s][0]["value"].items()


def test_hidden_job_does_not_show_pay(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", False)
    c, j = _post(client, make, mod, "10.131.0.2", wage="42", wage_max="", wage_hide="on")
    assert j["wage_hide"] == 1 and j["wage_max"] is None
    page = client().get(f"/job/{j['id']}").get_data(as_text=True)
    assert "שכר לפי תפקיד וניסיון" in page
    assert ">42<" not in page and 'data-wage="42' not in page and "baseSalary" not in page
    lst = client().get("/jobs").get_data(as_text=True)
    assert "שכר לפי תפקיד וניסיון" in lst
    assert f'/job/{j["id"]}"' not in client().get("/jobs?wage=30").get_data(as_text=True)      # לא עונה על סינון לפי שכר
    en = client().lang("en").get(f"/job/{j['id']}").get_data(as_text=True)
    assert "Pay by role and experience" in en


def test_copy_keeps_pay_and_lets_city_change(client, make, mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", False)
    c, j = _post(client, make, mod, "10.131.0.3")
    assert c.get(f"/employer/job/{j['id']}/copy").status_code == 302
    form = c.get("/employer/job/0").get_data(as_text=True)
    assert "זה עותק של" in form and 'name="wage_max" value="50' in form
    r = c.post("/employer/job/0", _form(mod, city="רמת גן")); assert r.status_code == 302
    cities = [r["city"] for r in mod.q("SELECT city FROM jobs WHERE employer_id=? ORDER BY id", (j["employer_id"],))]
    assert cities == ["חיפה", "רמת גן"]
