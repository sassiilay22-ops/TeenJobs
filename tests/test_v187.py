"""18.7: כיתה שלמה יכולה להירשם מאותו Wi-Fi, ועדיין יש תקרה לשעה וליום."""
import time

FORM = {"name": "רון", "pw": "kelev-gesher-7", "agree": "1"}

def _past(mod, addr, n, ago):
    with mod.app.test_request_context("/", environ_base={"REMOTE_ADDR": addr}):
        for _ in range(n): mod.ex("INSERT INTO hits(k, t) VALUES(?,?)", (mod._hk("reg:" + mod.ip()), time.time() - ago))

def _reg(client, addr, mail): return client(ip=addr).post("/register", {**FORM, "email": mail})

def test_whole_class_can_register_from_one_network(client, mod):
    assert mod.REG_HOUR >= 40
    _past(mod, "10.187.0.1", 39, 60)
    assert _reg(client, "10.187.0.1", "c40@class.test").status_code == 302

def test_hour_and_day_limits_still_stop_abuse(client, mod):
    _past(mod, "10.187.0.2", mod.REG_HOUR, 60)
    r = _reg(client, "10.187.0.2", "h@class.test"); assert r.status_code == 400 and "יותר מדי חשבונות" in r.get_data(as_text=True)
    _past(mod, "10.187.0.3", mod.REG_DAY, 7200)
    assert _reg(client, "10.187.0.3", "d@class.test").status_code == 400
    _past(mod, "10.187.0.4", mod.REG_HOUR, 7200)      # שעה חדשה: שוב מותר
    assert _reg(client, "10.187.0.4", "n@class.test").status_code == 302

def test_google_signup_uses_the_same_limit(client, mod):
    _past(mod, "10.187.0.5", mod.REG_HOUR, 60); c = client(ip="10.187.0.5")
    with c.c.session_transaction() as s: s["g_new"] = {"email": "g@class.test", "sub": "1", "name": "רון", "t": time.time()}
    r = c.post("/auth/google/new", FORM); assert r.status_code == 400 and "יותר מדי חשבונות" in r.get_data(as_text=True)
