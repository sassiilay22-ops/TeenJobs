"""תשלום מקצה לקצה מול PayPal מדומה: יצירת הזמנה, גבייה, אימות הסכום והמשתמש, וסימון העסק כמשולם.
התשובות המדומות בנויות לפי הפורמט של PayPal Orders v2, בשלוש הצורות שבהן PayPal יכול להחזיר אותן."""
from datetime import date
import pytest

SHAPES = ("full", "capture_only", "minimal")


@pytest.fixture
def paypal(mod, monkeypatch):
    """PayPal מדומה. שומר מה נשלח אליו, ומחזיר תשובה בצורה שנבחרה."""
    monkeypatch.setattr(mod, "PAY_ON", True); monkeypatch.setattr(mod, "FIRST_JOB_FREE", False); monkeypatch.setattr(mod, "PAYPAL_CLIENT_ID", "sb"); monkeypatch.setattr(mod, "PAYPAL_SECRET", "x")
    monkeypatch.setattr(mod, "LAUNCH_UNTIL", date(2099, 1, 1)); mod.set_free("free_all", False); mod.set_free("free_small", False)
    st = dict(shape="full", orders={}, calls=[], tamper=None, n=0)
    def fake(method, path, data=None, req_id=None):
        st["calls"].append((method, path))
        if method == "POST" and path == "/v2/checkout/orders":
            import secrets; oid = "ORDER" + secrets.token_hex(5).upper(); pu = data["purchase_units"][0]
            st["orders"][oid] = dict(custom_id=pu["custom_id"], amount=dict(pu["amount"]), captured=False)
            return {"id": oid, "status": "CREATED"}
        oid = path.split("/")[4]; o = st["orders"][oid]
        if path.endswith("/capture"):
            if o["captured"]: raise mod.PayPalError(422, {"details": [{"issue": "ORDER_ALREADY_CAPTURED"}]})
            o["captured"] = True
        amt = dict(st["tamper"] or o["amount"])
        cap = {"id": "CAP-" + oid, "status": "COMPLETED", "amount": amt, "custom_id": o["custom_id"]}
        pu = {"reference_id": "default", "payments": {"captures": [cap]}}
        if st["shape"] == "full" or method == "GET": pu["custom_id"] = o["custom_id"]
        full = {"id": oid, "status": "COMPLETED", "payer": {"email_address": "buyer@example.com"}, "purchase_units": [pu]}
        if path.endswith("/capture") and st["shape"] == "minimal": return {"id": oid, "status": "COMPLETED", "links": []}
        return full
    monkeypatch.setattr(mod, "pp", fake)
    yield mod, st
    mod.set_free("free_all", False)


def _new_small_business(make, mod, client, ip):
    e = make.user(name="דנה", age=None); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    c = client(ip=ip).login(e, "employer")
    c.post("/employer", dict(account_type="business", business="פלאפל השכונה", city="חיפה", category="מסעדה / בית קפה", branches="1"))
    return c, uid


@pytest.mark.parametrize("shape", SHAPES)
def test_card_payment_unlocks_posting(client, make, paypal, sent, shape):
    mod, st = paypal; st["shape"] = shape
    c, uid = _new_small_business(make, mod, client, "10.80.0.%d" % (SHAPES.index(shape) + 1))
    assert "/employer/pay" in c.get("/employer/job/0").headers.get("Location", "")
    oid = c.post("/pay/create").get_json()["id"]
    assert st["orders"][oid]["amount"] == {"currency_code": "ILS", "value": "%.2f" % mod.PRICE}     # הסכום שהשרת קבע
    assert st["orders"][oid]["custom_id"] == str(uid)
    r = c.post("/pay/capture", {"orderID": oid})
    assert r.get_json() == {"ok": True}, r.get_json()
    p = mod.q("SELECT * FROM payments WHERE order_id=?", (oid,), True)
    assert p["status"] == "COMPLETED" and p["capture_id"] == "CAP-" + oid and p["payer"] == "buyer@example.com"
    e = mod.q("SELECT paid, paid_tier FROM employers WHERE user_id=?", (uid,), True)
    assert (e["paid"], e["paid_tier"]) == (1, "small")
    assert c.get("/employer/job/0").status_code == 200                       # עכשיו אפשר לפרסם
    assert any("התשלום התקבל" in subj for _, subj, _ in sent)                 # קבלה לעסק
    assert c.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True}   # לחיצה כפולה: לא גובים שוב
    assert sum(1 for m, p_ in st["calls"] if p_.endswith("/capture")) == 1


def test_wrong_amount_is_not_accepted(client, make, paypal, sent):
    mod, st = paypal
    c, uid = _new_small_business(make, mod, client, "10.80.0.9")
    oid = c.post("/pay/create").get_json()["id"]
    st["tamper"] = {"currency_code": "ILS", "value": "1.00"}
    r = c.post("/pay/capture", {"orderID": oid})
    assert r.status_code == 400
    assert mod.q("SELECT status FROM payments WHERE order_id=?", (oid,), True)["status"] == "MISMATCH"
    assert mod.q("SELECT paid FROM employers WHERE user_id=?", (uid,), True)["paid"] == 0
    assert any("חשוד" in subj for _, subj, _ in sent)                        # המנהל מקבל מייל


def test_cannot_capture_someone_elses_order(client, make, paypal):
    mod, st = paypal
    a, _ = _new_small_business(make, mod, client, "10.80.0.10")
    b, buid = _new_small_business(make, mod, client, "10.80.0.11")
    oid = a.post("/pay/create").get_json()["id"]
    assert b.post("/pay/capture", {"orderID": oid}).status_code == 404
    assert not any(p.endswith("/capture") for _, p in st["calls"])


def test_requests_ask_for_full_details(mod, monkeypatch):
    seen = {}
    monkeypatch.setattr(mod, "_pp_token", lambda: "tok")
    monkeypatch.setattr(mod, "_pp_http", lambda method, path, data=None, headers=None, **k: seen.update(headers or {}) or {})
    mod.pp("POST", "/v2/checkout/orders/X/capture", {}, req_id="capture-X")
    assert seen["Prefer"] == "return=representation" and seen["PayPal-Request-Id"] == "capture-X"


@pytest.mark.parametrize("quoted", [True, False])
def test_old_payment_preserves_publishing_boundary(client, make, paypal, monkeypatch, sent, quoted):
    from decimal import Decimal

    mod, st = paypal
    c, uid = _new_small_business(make, mod, client, "10.80.1.%d" % (1 + quoted))
    oid = c.post("/pay/create").get_json()["id"]
    if not quoted:
        mod.ex("UPDATE payments SET quoted_tier=NULL, quoted_price=NULL WHERE order_id=?", (oid,))
    monkeypatch.setattr(mod, "price_now", lambda tier="small": Decimal("500.00"))
    c.post("/employer", dict(account_type="business", business="פלאפל השכונה", city="חיפה", category="מסעדה / בית קפה", branches="11+"))

    response = c.post("/pay/capture", {"orderID": oid})
    p = mod.q("SELECT * FROM payments WHERE order_id=?", (oid,), True)
    e = mod.q("SELECT paid, paid_tier FROM employers WHERE user_id=?", (uid,), True)
    assert p["capture_id"] == "CAP-" + oid
    assert "/employer/pay" in c.get("/employer/job/0").headers.get("Location", "")
    if quoted:
        assert response.get_json() == {"ok": True}
        assert (p["status"], e["paid"], e["paid_tier"]) == ("COMPLETED", 1, "small")
    else:
        assert response.status_code == 409
        assert (p["status"], e["paid"], e["paid_tier"]) == ("REVIEW", 0, None)
        assert any("תשלום לבדיקה" in subject and oid in body for _, subject, body in sent)
        assert c.post("/pay/capture", {"orderID": oid}).status_code == 409
        assert c.post("/pay/create").status_code == 409
        assert sum(path.endswith("/capture") for _, path in st["calls"]) == 1
        client().login("", admin=True).post("/admin", {"act": "refunded", "id": p["id"]})
        assert mod.q("SELECT status FROM payments WHERE id=?", (p["id"],), True)["status"] == "REFUNDED"


def test_refunded_credit_cannot_fund_outstanding_upgrade(client, make, paypal, sent):
    mod, _ = paypal
    c, uid = _new_small_business(make, mod, client, "10.80.1.3")
    base = c.post("/pay/create").get_json()["id"]
    assert c.post("/pay/capture", {"orderID": base}).get_json() == {"ok": True}
    c.post("/employer", dict(account_type="business", business="פלאפל השכונה", city="חיפה", category="מסעדה / בית קפה", branches="11+"))
    upgrade = c.post("/pay/create").get_json()["id"]
    pid = mod.q("SELECT id FROM payments WHERE order_id=?", (base,), True)["id"]
    client().login("", admin=True).post("/admin", {"act": "refunded", "id": pid})
    assert c.post("/pay/capture", {"orderID": upgrade}).status_code == 409
    assert mod.q("SELECT status FROM payments WHERE order_id=?", (upgrade,), True)["status"] == "REVIEW"
    assert "/employer/pay" in c.get("/employer/job/0").headers.get("Location", "")
