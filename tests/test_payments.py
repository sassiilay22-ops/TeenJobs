"""בדיקות לתשלום: הכפתורים לא נעולים, נתיבי תשלום הבדיקה סגורים לאורחים, ובדיקת החיבור מסבירה מה לא תקין."""
import pytest

@pytest.fixture
def pay_on(mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", True); monkeypatch.setattr(mod, "FIRST_JOB_FREE", False); monkeypatch.setattr(mod, "PAYPAL_CLIENT_ID", "sb"); monkeypatch.setattr(mod, "PAYPAL_SECRET", "x")
    return mod

def test_pay_page_buttons_not_locked(client, make, pay_on):
    biz, uid = make.employer(); pay_on.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    b = client().login(biz, "employer").get("/employer/pay").get_data(as_text=True)
    assert "paypal.com/sdk/js" in b and 'id="agree"' not in b and "a.disable()" not in b
    assert "בלחיצה על אחד מכפתורי התשלום" in b

def test_admin_sees_real_test_buttons(client, pay_on):
    b = client().login("", admin=True).get("/admin/pay-preview").get_data(as_text=True)
    assert "paypal.com/sdk/js" in b and "/pay/test/create" in b and "תשלום בדיקה אמיתי" in b

def test_test_payment_routes_are_admin_only(client, make, pay_on):
    biz, _ = make.employer()
    for c in (client(), client().login(biz, "employer")):
        r = c.post("/pay/test/create")
        assert r.status_code in (302, 403, 404)       # need_admin מחזיר 404 כדי לא לחשוף שהנתיב קיים

def test_connection_check_explains_key_mismatch(client, pay_on, monkeypatch):
    def boom(): raise pay_on.PayPalError(401, {"error": "invalid_client"})
    monkeypatch.setattr(pay_on, "_pp_token", boom)
    c = client().login("", admin=True); c.post("/admin", {"act": "pp_test"})
    with c.c.session_transaction() as s: msgs = " ".join(m for _, m in s.get("_flashes", []))
    assert "נכשל" in msgs and "PAYPAL_ENV=live" in msgs

def test_admin_sees_exact_reason(client, pay_on, monkeypatch):
    def boom(*a, **k): raise pay_on.PayPalError(401, {"error": "invalid_client"})
    monkeypatch.setattr(pay_on, "pp", boom); pay_on.ex("DELETE FROM hits")
    r = client().login("", admin=True).post("/pay/test/create")
    assert r.status_code == 502 and "PAYPAL_ENV" in r.get_json()["error"]

def test_connection_check_creates_order(client, pay_on, monkeypatch):
    monkeypatch.setattr(pay_on, "_pp_token", lambda: "tok")
    def no_perm(*a, **k): raise pay_on.PayPalError(403, {"name": "NOT_AUTHORIZED"})
    monkeypatch.setattr(pay_on, "pp", no_perm)
    c = client().login("", admin=True); c.post("/admin", {"act": "pp_test"})
    with c.c.session_transaction() as s: msgs = " ".join(m for _, m in s.get("_flashes", []))
    assert "Accept payments" in msgs
    monkeypatch.setattr(pay_on, "pp", lambda *a, **k: {"id": "X"})
    c.post("/admin", {"act": "pp_test"})
    with c.c.session_transaction() as s: msgs = " ".join(m for _, m in s.get("_flashes", []))
    assert "מוכן לקבל תשלום" in msgs

def test_admin_can_make_it_free_for_all(client, make, pay_on):
    biz, uid = make.employer(); pay_on.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    e = client().login(biz, "employer")
    assert "/employer/pay" in e.get("/employer/job/0").headers.get("Location", "")
    assert "תשלום חד-פעמי" in client().get("/").get_data(as_text=True)          # דף הבית מציג את המחיר לעסקים
    try:
        client().login(biz, "employer").post("/admin", {"act": "free_all_on"})
        assert not pay_on.free_all()                                              # מי שאינו מנהל לא יכול להדליק
        client().login("", admin=True).post("/admin", {"act": "free_all_on"})
        assert pay_on.free_all()
        assert e.get("/employer/job/0").status_code == 200                       # עכשיו אפשר לפרסם בלי לשלם
        assert e.get("/employer/pay").status_code == 302
        assert e.post("/pay/create").status_code == 409
        assert "תשלום חד-פעמי" not in client().get("/").get_data(as_text=True)
        assert "חינם לכל העסקים" in client().login("", admin=True).get("/admin").get_data(as_text=True)
        client().login("", admin=True).post("/admin", {"act": "free_all_off"})
        assert not pay_on.free_all() and "/employer/pay" in e.get("/employer/job/0").headers.get("Location", "")
    finally:
        pay_on.set_free_all(False)

def test_explain_network_error(mod):
    assert "תקלת רשת" in mod.pp_explain(TimeoutError())

def test_failed_order_tells_user_and_admin(client, make, pay_on, sent, monkeypatch):
    def boom(*a, **k): raise pay_on.PayPalError(401, {"error": "invalid_client"})
    monkeypatch.setattr(pay_on, "pp", boom)
    pay_on.ex("DELETE FROM hits")
    biz, uid = make.employer(); pay_on.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    r = client().login(biz, "employer").post("/pay/create")
    assert r.status_code == 502 and "לא חויבתם" in r.get_json()["error"]
    assert any("PayPal נכשל" in s for _, s, _ in sent)
