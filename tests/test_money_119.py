"""גרסה 11.9: הכנסות. דף מחירים, המשרה הראשונה בחינם, הקפצת משרה, מנוי פרו, צפיות לכל משרה.
התשלומים מול PayPal מדומה (אותו פורמט כמו בבדיקות התשלום הקיימות)."""
import time
from datetime import date
import pytest


@pytest.fixture
def paypal(mod, monkeypatch):
    monkeypatch.setattr(mod, "PAY_ON", True); monkeypatch.setattr(mod, "PAYPAL_CLIENT_ID", "sb"); monkeypatch.setattr(mod, "PAYPAL_SECRET", "x")
    monkeypatch.setattr(mod, "LAUNCH_UNTIL", date(2099, 1, 1)); mod.set_free("free_all", False)
    st = dict(orders={}, captures=0)
    def fake(method, path, data=None, req_id=None):
        if method == "POST" and path == "/v2/checkout/orders":
            import secrets; oid = "B" + secrets.token_hex(6).upper(); pu = data["purchase_units"][0]
            st["orders"][oid] = dict(custom_id=pu["custom_id"], amount=dict(pu["amount"]), desc=pu["description"]); return {"id": oid}
        oid = path.split("/")[4]; o = st["orders"][oid]
        if path.endswith("/capture"): st["captures"] += 1
        cap = {"id": "CAP-" + oid, "status": "COMPLETED", "amount": o["amount"], "custom_id": o["custom_id"]}
        return {"id": oid, "status": "COMPLETED", "payer": {"email_address": "b@example.com"},
                "purchase_units": [{"custom_id": o["custom_id"], "payments": {"captures": [cap]}}]}
    monkeypatch.setattr(mod, "pp", fake)
    yield mod, st


def test_pricing_page(client):
    r = client().get("/pricing"); b = r.get_data(as_text=True)
    assert r.status_code == 200 and "הקפצת משרה" in b and "מנוי פרו" in b and "המשרה הראשונה בחינם" in b
    assert "/pricing" in client().get("/sitemap.xml").get_data(as_text=True)
    assert 'href="/pricing"' in client().get("/jobs").get_data(as_text=True)          # קישור בתחתית
    assert "Pricing" in client().lang("en").get("/pricing").get_data(as_text=True)


def test_boost_payment_promotes_job_once(client, make, paypal, sent):
    mod, st = paypal
    biz, uid = make.employer(); jid = make.job(uid, title="משרה להקפצה"); other = make.job(uid, title="משרה רגילה")
    c = client().login(biz, "employer")
    assert c.get(f"/employer/job/{jid}/boost").status_code == 200
    oid = c.post("/pay/create", {"for": f"boost:{jid}"}).get_json()["id"]
    assert st["orders"][oid]["amount"]["value"] == "%.2f" % mod.PRICE_BOOST           # הסכום נקבע בשרת
    assert c.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True}
    until = mod.q("SELECT boost_until FROM jobs WHERE id=?", (jid,), True)["boost_until"]
    assert until > time.time() + 6 * 86400
    row = mod.q("SELECT * FROM payments WHERE order_id=?", (oid,), True)
    with mod.app.test_request_context(): mod._finish_payment(row, "COMPLETED", "CAP-" + oid, "")    # בדיקה חוזרת: לא מאריך שוב
    assert mod.q("SELECT boost_until FROM jobs WHERE id=?", (jid,), True)["boost_until"] == until
    assert c.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True} and st["captures"] == 1
    # תשלום על הקפצה לא נחשב כתשלום על פרסום העסק
    assert mod.amount_due(mod.q("SELECT * FROM employers WHERE user_id=?", (uid,), True)) == 0      # (העסק כבר שילם בעבר)
    page = client().get("/jobs").get_data(as_text=True)
    assert page.index("משרה להקפצה") < page.index("משרה רגילה") and "מקודמת" in page
    assert any("התשלום התקבל" in s for _, s, _ in sent)


def test_boost_only_own_live_job_and_server_price(client, make, paypal):
    mod, st = paypal
    biz, uid = make.employer(); jid = make.job(uid)
    pend = make.job(uid, approved=0)
    other, ouid = make.employer(business="עסק אחר"); ojid = make.job(ouid)
    c = client().login(biz, "employer")
    assert c.post("/pay/create", {"for": f"boost:{ojid}"}).status_code == 400          # משרה של מישהו אחר
    assert c.post("/pay/create", {"for": f"boost:{pend}"}).status_code == 400          # משרה שעוד לא אושרה
    assert c.post("/pay/create", {"for": "boost:abc"}).status_code == 400
    assert c.post("/pay/create", {"for": "free-stuff"}).status_code == 400
    assert c.get(f"/employer/job/{ojid}/boost").status_code == 404
    assert c.post(f"/employer/job/{jid}/boost").status_code == 403                     # הקפצה בחינם: רק מנהל


def test_pro_subscription(client, make, paypal):
    mod, st = paypal
    biz, uid = make.employer(); a = make.job(uid, title="פרו ראשונה"); b = make.job(uid, title="פרו שנייה")
    o2, u2 = make.employer(business="עסק רגיל"); make.job(u2, title="רגילה חדשה")
    c = client().login(biz, "employer")
    oid = c.post("/pay/create", {"for": "pro"}).get_json()["id"]
    assert st["orders"][oid]["amount"]["value"] == "%.2f" % mod.PRICE_PRO
    assert c.post("/pay/capture", {"orderID": oid}).get_json() == {"ok": True}
    e = mod.q("SELECT pro_until, paid FROM employers WHERE user_id=?", (uid,), True)
    assert e["pro_until"] > time.time() + 29 * 86400
    page = client().get("/jobs").get_data(as_text=True)
    assert page.index("פרו ראשונה") < page.index("רגילה חדשה") and page.index("פרו שנייה") < page.index("רגילה חדשה")
    mod.ex("UPDATE employers SET paid=0 WHERE user_id=?", (uid,))
    with mod.app.test_request_context(): assert mod.biz_paid(uid)                         # פרו מכסה גם את הפרסום
    assert "מנוי פרו פעיל" in c.get("/employer").get_data(as_text=True)


def test_private_cannot_buy_pro(client, make, paypal):
    mod, _ = paypal
    biz, uid = make.employer(); mod.ex("UPDATE employers SET account_type='private' WHERE user_id=?", (uid,))
    c = client().login(biz, "employer")
    assert c.post("/pay/create", {"for": "pro"}).status_code == 400
    assert c.get("/employer/pro").status_code == 302


def test_pro_reminder_sent_once(mod, make, sent):
    _, uid = make.employer()
    mod.ex("UPDATE employers SET pro_until=? WHERE user_id=?", (int(time.time()) + 2 * 86400, uid))
    with mod.app.test_request_context(): mod.pro_reminders(); mod.pro_reminders()
    assert sum(1 for _, s, _ in sent if "מנוי הפרו" in s) == 1


def test_job_views_counted_for_employer(client, make, mod):
    biz, uid = make.employer(); jid = make.job(uid)
    for _ in range(3): client().get(f"/job/{jid}", headers={"User-Agent": "Mozilla/5.0"})
    client().get(f"/job/{jid}", headers={"User-Agent": "Googlebot"})                       # בוט לא נספר
    mod.stat_flush(force=True)
    page = client().login(biz, "employer").get("/employer").get_data(as_text=True)
    # 13.1: המספר בשורת המשרה מוצג כ-<b> בגופן מונו, ולכן בודקים את התגית
    assert "<b>3</b> צפיות ב-30 יום" in page and "צפיות במשרות (30 יום)" in page


def test_promoted_label_on_card(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid, title="עם תווית")
    mod.ex("UPDATE jobs SET boost_until=? WHERE id=?", (int(time.time()) + 3600, jid))
    b = client().get("/jobs?q=עם תווית").get_data(as_text=True)
    assert '<span class="tag promo">מקודמת</span>' in b
    mod.ex("UPDATE jobs SET boost_until=? WHERE id=?", (int(time.time()) - 10, jid))      # פג תוקף: בלי תווית
    assert '<span class="tag promo">' not in client().get("/jobs?q=עם תווית&x=1").get_data(as_text=True)


def test_refund_of_boost_cancels_it_and_keeps_listing(client, make, mod, paypal):
    mod, st = paypal
    biz, uid = make.employer(); jid = make.job(uid)
    mod.ex("UPDATE employers SET paid=1, paid_tier='small' WHERE user_id=?", (uid,))
    mod.ex("INSERT INTO payments(user_id,order_id,amount,currency,status) VALUES(?,?,?,?,?)", (uid, "LIST-" + str(uid), "%.2f" % mod.price_now("small"), "ILS", "COMPLETED"))
    c = client().login(biz, "employer")
    oid = c.post("/pay/create", {"for": f"boost:{jid}"}).get_json()["id"]; c.post("/pay/capture", {"orderID": oid})
    pid = mod.q("SELECT id FROM payments WHERE order_id=?", (oid,), True)["id"]
    mod.ex("INSERT INTO users(email,pw,name) VALUES('adm119@t.test','x','מנהל')")
    a = client().login("adm119@t.test", admin=True)
    with mod.app.test_request_context(): mod.admin_action({"act": "refunded", "id": str(pid)})
    assert mod.q("SELECT boost_until FROM jobs WHERE id=?", (jid,), True)["boost_until"] is None
    assert mod.q("SELECT paid, paid_tier FROM employers WHERE user_id=?", (uid,), True)["paid"] == 1     # תשלום הפרסום לא נפגע


def test_maintenance_mode(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "MAINTENANCE", True)
    r = client().get("/jobs", headers={"User-Agent": "Mozilla/5.0"})
    assert r.status_code == 200 and "האתר בשיפוץ" in r.get_data(as_text=True) and r.headers["X-Maintenance"] == "1"
    assert client().get("/", headers={"User-Agent": "Googlebot/2.1"}).status_code == 503     # למנועי חיפוש: זמני
    assert client().post("/login", data={"email": "a@b.c", "password": "x"}).status_code in (200, 503)
    assert "האתר בשיפוץ" in client().post("/login", data={"email": "a@b.c"}).get_data(as_text=True)
    assert client().get("/health").get_data(as_text=True) == "ok"
    assert "X-Maintenance" in client().get("/sw.js").get_data(as_text=True)
    monkeypatch.setattr(mod, "MAINTENANCE", False)
    assert "האתר בשיפוץ" not in client().get("/jobs").get_data(as_text=True)
