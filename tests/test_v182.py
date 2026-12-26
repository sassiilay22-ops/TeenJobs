"""18.2: העברת הנתונים סלחנית לכתובת שהודבקה ולמסד מגרסה ישנה, והכותרת מתאימה למנהל שנכנס עם קוד."""
from test_migrate_146 import _fresh, _ins

def test_pasted_address_is_cleaned(mod):
    u = "postgresql://a:b@h.neon.tech/db?sslmode=require&channel_binding=require"
    for s in (u, f"psql '{u}'", f'"{u}"', f"DATABASE_URL={u}", f"  {u}\n"): assert mod.clean_dsn(s) == u
    assert mod.clean_dsn("סתם") == "" and mod.clean_dsn(None) == ""

def test_old_employers_stay_free_even_from_an_older_version(mod):
    old, new = _fresh(mod), _fresh(mod)
    _ins(old, "users", id=2, email="biz@x.co", pw="p"); _ins(old, "employers", user_id=2, business="קפה", verified=1, paid=0); old.commit()
    _ins(new, "settings", k="grandfather_94", v="1"); new.commit()
    mod.migrate(old.cursor(), False, new.cursor(), False); new.commit()
    assert new.execute("SELECT paid, account_type, verification_status FROM employers WHERE user_id=2").fetchone() == (1, "business", "verified")

def test_code_admin_header(client):
    h = client().login(None, admin=True).get("/").get_data(as_text=True)
    assert 'href="/login">' not in h and 'action="/logout"' in h and 'href="/admin">לוח הניהול' in h
    g = client().get("/").get_data(as_text=True)
    assert 'href="/login">התחברות' in g and 'action="/logout"' not in g

def test_admin_sees_copy_result(client, mod):
    a = client().login(None, admin=True)
    assert "המסד הישן" not in a.get("/admin").get_data(as_text=True)
    try:
        mod.COPY_STATE.update(ok=False, msg="OperationalError"); assert "לא הצליחה" in a.get("/admin").get_data(as_text=True)
        mod.COPY_STATE.update(ok=True, msg=""); assert "כבר הועברו" in a.get("/admin").get_data(as_text=True)
    finally: mod.COPY_STATE.clear()