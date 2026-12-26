"""9.5: שום תשלום לא הולך לאיבוד, אין חיוב כפול, החזרים מסומנים, הסכמה לתנאים בהרשמה, ודיווח מתוך הצ'אט."""
from datetime import date
import pytest


@pytest.fixture
def paypal(mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", True); monkeypatch.setattr(mod, "FIRST_JOB_FREE", False); monkeypatch.setattr(mod, "PAYPAL_CLIENT_ID", "sb"); monkeypatch.setattr(mod, "PAYPAL_SECRET", "x")
    monkeypatch.setattr(mod, "LAUNCH_UNTIL", date(2099, 1, 1)); mod.set_free("free_all", False); mod.set_free("free_small", False)
    st = dict(orders={}, captured_but_lost=False)
    def fake(method, path, data=None, req_id=None):
        if method == "POST" and path == "/v2/checkout/orders":
            import secrets; oid = "ORD" + secrets.token_hex(5).upper(); pu = data["purchase_units"][0]
            st["orders"][oid] = dict(custom_id=pu["custom_id"], amount=dict(pu["amount"]), captured=False)
            return {"id": oid, "status": "CREATED"}
        oid = path.split("/")[4]; o = st["orders"][oid]
        if path.endswith("/capture"):
            o["captured"] = True
            if st["captured_but_lost"]: raise ConnectionError("timeout")      # נגבה, אבל התשובה לא הגיעה
        if not o["captured"]: return {"id": oid, "status": "APPROVED"}
        cap = {"id": "CAP-" + oid, "status": "COMPLETED", "amount": o["amount"], "custom_id": o["custom_id"]}
        return {"id": oid, "status": "COMPLETED", "payer": {"email_address": "b@example.com"},
                "purchase_units": [{"custom_id": o["custom_id"], "payments": {"captures": [cap]}}]}
    monkeypatch.setattr(mod, "pp", fake)
    yield mod, st


def _biz(make, mod, client, ip, name):
    e = make.user(name="דנה", age=None); uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    c = client(ip=ip).login(e, "employer")
    c.post("/employer", dict(account_type="business", business=name, city="חיפה", category="מסעדה / בית קפה", branches="1"))
    return c, uid

def _status(mod, oid): return mod.q("SELECT status FROM payments WHERE order_id=?", (oid,), True)["status"]


def test_network_drop_during_capture_is_recovered(client, make, paypal, sent):
    mod, st = paypal
    c, uid = _biz(make, mod, client, "10.95.0.1", "קפה הרחוב")
    oid = c.post("/pay/create").get_json()["id"]
    st["captured_but_lost"] = True
    assert c.post("/pay/capture", {"orderID": oid}).status_code == 502
    assert _status(mod, oid) == "CAPTURING"                                    # לא נעלם: מופיע אצל המנהל
    adm = client().login("", admin=True)
    assert "בגבייה" in adm.get("/admin").get_data(as_text=True)
    assert c.post("/pay/create").status_code == 409                           # אין חיוב שני בזמן הבדיקה
    st["captured_but_lost"] = False
    with mod.app.test_request_context(): mod.recheck_stuck()                   # הבדיקה האוטומטית
    assert _status(mod, oid) == "COMPLETED"
    assert mod.q("SELECT paid FROM employers WHERE user_id=?", (uid,), True)["paid"] == 1


def test_abandoned_capture_goes_back_to_created(client, make, paypal):
    mod, st = paypal
    c, uid = _biz(make, mod, client, "10.95.0.2", "פיצה הפינה")
    oid = c.post("/pay/create").get_json()["id"]
    mod.ex("UPDATE payments SET status='CAPTURING' WHERE order_id=?", (oid,))
    with mod.app.test_request_context(): mod.recheck_stuck()
    assert _status(mod, oid) == "CREATED"                                     # לא נגבה כסף: לא נשאר תקוע


def test_second_order_not_captured_while_first_pending(client, make, paypal):
    mod, st = paypal
    c, uid = _biz(make, mod, client, "10.95.0.3", "מאפה הבוקר")
    a = c.post("/pay/create").get_json()["id"]; b = c.post("/pay/create").get_json()["id"]
    mod.ex("UPDATE payments SET status='PENDING' WHERE order_id=?", (a,))
    assert c.post("/pay/capture", {"orderID": b}).status_code == 409
    assert not st["orders"][b]["captured"]


def test_refund_mark_and_reminders(client, make, paypal, sent):
    mod, st = paypal
    c, uid = _biz(make, mod, client, "10.95.0.4", "גלידת השכונה")
    oid = c.post("/pay/create").get_json()["id"]
    assert c.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True}
    adm = client().login("", admin=True)
    adm.post("/admin", {"act": "vstatus", "id": uid, "v": "rejected"})
    assert any("החזר" in subj for _, subj, _ in sent)                         # תזכורת למנהל להחזיר
    pid = mod.q("SELECT id FROM payments WHERE order_id=?", (oid,), True)["id"]
    c.post("/admin", {"act": "refunded", "id": pid})                          # לא מנהל: לא משנה
    assert _status(mod, oid) == "COMPLETED"
    adm.post("/admin", {"act": "refunded", "id": pid})
    assert _status(mod, oid) == "REFUNDED"
    assert mod.q("SELECT paid FROM employers WHERE user_id=?", (uid,), True)["paid"] == 0
    assert "/employer/pay" in c.get("/employer/job/0").headers.get("Location", "")


def test_reopening_requires_current_owner_entitlement(client, make, paypal):
    mod, _ = paypal
    owner, uid = _biz(make, mod, client, "10.95.0.19", "בית קפה")
    oid = owner.post("/pay/create").get_json()["id"]
    assert owner.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True}
    jid = make.job(uid)
    toggle = f"/employer/job/{jid}/toggle"
    keep = "/job/keep/" + mod._keep_ser().dumps(jid)
    public = client()

    pid = mod.q("SELECT id FROM payments WHERE order_id=?", (oid,), True)["id"]
    admin = client().login("", admin=True)
    admin.post("/admin", {"act": "refunded", "id": pid})
    assert _status(mod, oid) == "REFUNDED"
    assert owner.post(toggle).headers["Location"] == "/employer"  # deactivation needs no payment
    assert public.get(f"/job/{jid}").status_code == 404
    assert owner.post(toggle).headers["Location"] == "/employer/pay"
    for viewer in (public, admin):
        assert viewer.get(keep).headers["Location"] == "/employer"
        assert public.get(f"/job/{jid}").status_code == 404

    mod.ex("UPDATE employers SET paid=1, paid_tier=NULL WHERE user_id=?", (uid,))
    assert public.get(keep).headers["Location"] == f"/job/{jid}"
    assert public.get(f"/job/{jid}").status_code == 200


def test_register_requires_terms_consent(client, mod):
    c = client(ip="10.95.0.9")
    r = c.post("/register", {"name": "נועה", "email": "consent@t.test", "pw": "password1", "role": "teen"})
    assert r.status_code == 400 and "לאשר את תנאי השימוש" in r.get_data(as_text=True) and not mod.q("SELECT 1 FROM users WHERE email='consent@t.test'", (), True)
    assert 'name="agree"' in c.get("/register").get_data(as_text=True)
    c.post("/register", {"name": "נועה", "email": "consent@t.test", "pw": "password1", "role": "teen", "agree": "1"})
    assert mod.q("SELECT terms_at FROM users WHERE email='consent@t.test'", (), True)["terms_at"]


def test_chat_report_reaches_admin(client, make, mod, sent):
    biz, buid = make.employer(business="חנות הספרים"); jid = make.job(buid)
    e = make.user(name="יעל", age=16); tuid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    aid = mod.ex("INSERT INTO apps(job_id, user_id) VALUES(?,?)", (jid, tuid))
    t = client(ip="10.95.0.10").login(e, "teen")
    assert "דיווח לצוות" in t.get(f"/chat/{aid}").get_data(as_text=True)
    t.post(f"/chat/{aid}/report", {"why": "ביקש תמונות"})
    assert any("דיווח על שיחה" in subj for _, subj, _ in sent)
    other = client(ip="10.95.0.11").login(make.user(name="זר", age=17), "teen")
    assert other.post(f"/chat/{aid}/report", {"why": "x"}).status_code == 404     # רק מי שבשיחה
