"""מחיר לפי סוג המעסיק (פרטי / עסק קטן / רשת), מתגי "חינם" של המנהל, שדרוג בהפרש, ופטור לוותיקים."""
from datetime import date
from decimal import Decimal as D
import pytest


@pytest.fixture
def pay_on(mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", True); monkeypatch.setattr(mod, "FIRST_JOB_FREE", False); monkeypatch.setattr(mod, "PAYPAL_CLIENT_ID", "sb"); monkeypatch.setattr(mod, "PAYPAL_SECRET", "x")
    monkeypatch.setattr(mod, "LAUNCH_UNTIL", date(2099, 1, 1))
    for k in ("free_all", "free_private", "free_small", "free_enterprise"): mod.set_free(k, False)
    yield mod
    for k in ("free_all", "free_private", "free_small", "free_enterprise"): mod.set_free(k, False)

def _reg(make, mod, client, ip, **form):
    e = make.user(name="דנה", age=None); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    c = client(ip=ip).login(e, "employer"); c.post("/employer", form)
    return c, uid

BIZ = dict(account_type="business", business="מאפיית השכונה", city="חיפה", category="מסעדה / בית קפה", branches="1")

def _emp(mod, uid): return mod.q("SELECT * FROM employers WHERE user_id=?", (uid,), True)


def test_prices_per_type(pay_on, monkeypatch):
    m = pay_on
    assert (m.price_now("private"), m.price_now("small"), m.price_now("enterprise")) == (D("0.00"), m.PRICE, D("49.90"))
    monkeypatch.setattr(m, "LAUNCH_UNTIL", date(2000, 1, 1))            # אחרי תקופת ההשקה
    assert (m.price_now("private"), m.price_now("small"), m.price_now("enterprise")) == (D("9.90"), m.LIST_PRICE, D("99.90"))


def test_each_type_pays_its_price(client, make, pay_on):
    m = pay_on
    p, puid = _reg(make, m, client, "10.70.0.1", account_type="private", business="משפחת כהן", city="חיפה")
    assert p.get("/employer/job/0").status_code == 200                 # פרטי: חינם בתקופת ההשקה
    s, suid = _reg(make, m, client, "10.70.0.2", **BIZ)
    assert "/employer/pay" in s.get("/employer/job/0").headers.get("Location", "")
    assert m.amount_due(_emp(m, suid)) == m.PRICE
    page = s.get("/employer/pay").get_data(as_text=True)
    assert "%.2f" % m.PRICE in page and "עסק קטן" in page
    e, euid = _reg(make, m, client, "10.70.0.3", **dict(BIZ, business="פיצה רשת הדרום", branches="11+"))
    assert m.amount_due(_emp(m, euid)) == D("49.90")
    assert "49.90" in e.get("/employer").get_data(as_text=True)


def test_admin_free_switch_per_type(client, make, pay_on):
    m = pay_on
    s, suid = _reg(make, m, client, "10.70.0.4", **dict(BIZ, business="גלידה של עדי"))
    e, euid = _reg(make, m, client, "10.70.0.5", **dict(BIZ, business="רשת הגלידה", branches="4-10"))
    s.post("/admin", {"act": "free_tier_on", "tier": "small"})          # לא מנהל: לא משנה כלום
    assert not m.free_flag("free_small")
    adm = client().login("", admin=True)
    adm.post("/admin", {"act": "free_tier_on", "tier": "small"})
    assert s.get("/employer/job/0").status_code == 200                 # עסק קטן: חינם
    assert "/employer/pay" in e.get("/employer/job/0").headers.get("Location", "")    # רשת: עדיין משלמת
    page = adm.get("/admin").get_data(as_text=True)
    assert "מחירים לפי סוג המעסיק" in page and "הפכת לחינם" in page
    adm.post("/admin", {"act": "free_tier_on", "tier": "enterprise"}); assert e.get("/employer/job/0").status_code == 200
    adm.post("/admin", {"act": "free_tier_off", "tier": "small"})
    assert "/employer/pay" in s.get("/employer/job/0").headers.get("Location", "")
    adm.post("/admin", {"act": "free_tier_on", "tier": "hacker"}); assert not m.free_flag("free_hacker")
    adm.post("/admin", {"act": "free_all_on"})
    assert s.get("/employer/job/0").status_code == 200


def test_upgrade_pays_only_the_difference(client, make, pay_on, monkeypatch):
    m = pay_on
    s, uid = _reg(make, m, client, "10.70.0.6", **dict(BIZ, business="בית הקפה של רוני"))
    m.ex("INSERT INTO payments(user_id,order_id,amount,currency,status) VALUES(?,?,?,?,?)", (uid, "ORD-S", "%.2f" % m.PRICE, "ILS", "CREATED"))
    with m.app.test_request_context(): m._finish_payment(m.q("SELECT * FROM payments WHERE order_id='ORD-S'", (), True), "COMPLETED", "CAP-S", "")
    e = _emp(m, uid); assert e["paid"] == 1 and e["paid_tier"] == "small"
    assert s.get("/employer/job/0").status_code == 200
    s.post("/employer", dict(BIZ, business="בית הקפה של רוני", branches="11+"))          # הפך לרשת
    assert m.amount_due(_emp(m, uid)) == D("49.90") - m.PRICE
    assert "/employer/pay" in s.get("/employer/job/0").headers.get("Location", "")
    monkeypatch.setattr(m, "pp", lambda *a, **k: {"id": "ORD-UP"})
    assert s.post("/pay/create").get_json()["id"] == "ORD-UP"
    assert m.q("SELECT amount FROM payments WHERE order_id='ORD-UP'", (), True)["amount"] == "%.2f" % (D("49.90") - m.PRICE)
    with m.app.test_request_context(): m._finish_payment(m.q("SELECT * FROM payments WHERE order_id='ORD-UP'", (), True), "COMPLETED", "CAP-UP", "")
    assert _emp(m, uid)["paid_tier"] == "enterprise" and s.get("/employer/job/0").status_code == 200


def test_existing_employers_and_jobs_never_pay(client, make, mod, pay_on):
    m = pay_on
    biz, uid = make.employer(business="הפלאפל של יוסי"); jid = make.job(uid)
    m.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    m.ex("DELETE FROM settings WHERE k='grandfather_94'")
    m.init_db()                                                         # כמו העלייה לאוויר של 9.4
    e = _emp(m, uid); assert e["paid"] == 1 and e["paid_tier"] is None
    j = m.q("SELECT approved, active FROM jobs WHERE id=?", (jid,), True); assert (j["approved"], j["active"]) == (1, 1)
    c = client(ip="10.70.0.7").login(biz, "employer")
    c.post("/employer", dict(BIZ, business="הפלאפל של יוסי", branches="11+"))      # גם אם יהפוך לרשת: פטור
    assert c.get("/employer/job/0").status_code == 200
    _, nuid = _reg(make, m, client, "10.70.0.8", **dict(BIZ, business="חדש אחרי העדכון"))
    m.init_db()                                                         # הפטור רץ רק פעם אחת
    assert _emp(m, nuid)["paid"] == 0
