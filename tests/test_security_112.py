"""בדיקות לתיקוני האבטחה של גרסה 11.2."""


def test_password_reset_logs_out_old_sessions(mod, client, make):
    e = make.user()
    old = client().login(e, mode="teen")
    assert old.get("/me").status_code == 200          # מחובר, ומתחיל לעקוב אחרי הסיסמה
    uid = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    mod.ex("UPDATE users SET pw=? WHERE id=?", (mod.generate_password_hash("newpass99"), uid))
    r = old.get("/me")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    with old.c.session_transaction() as s: assert "uid" not in s


def test_same_password_keeps_session(client, make):
    c = client().login(make.user(), mode="teen")
    for _ in range(3): assert c.get("/me").status_code == 200


def test_login_after_reset_works(mod, client, make):
    e = make.user()
    c = client(ip="10.9.0.1")
    r = c.post("/login", {"email": e, "pw": "kelev-gesher-7"})
    assert r.status_code == 302


def test_email_locked_across_many_ips(mod, client, make):
    e = make.user()
    for i in range(30):
        client(ip=f"10.50.{i}.1").post("/login", {"email": e, "pw": "wrong-pass"})
    r = client(ip="10.60.0.1").post("/login", {"email": e, "pw": "kelev-gesher-7"})
    assert r.status_code == 429


def test_huge_form_rejected(client):
    r = client().post("/support", {"msg": "x" * 600_000})
    assert r.status_code == 413


def test_csrf_failure_never_redirects_offsite(client):
    c = client()
    r = c.c.post("/logout", data={"_t": "bad"}, headers={"Referer": "https://evil.example/x"})
    assert r.status_code == 302 and "evil" not in r.headers["Location"]


def test_permissions_policy_header(client):
    assert "camera=()" in client().get("/").headers["Permissions-Policy"]


def test_deleted_account_id_stays_reserved(mod, make, client):
    email, uid = make.employer()
    mod.ex("INSERT INTO payments(user_id,amount,status) VALUES(?, '99', 'COMPLETED')", (uid,))
    client().login(email, "employer").post("/account", {"pw": "password1"})
    assert not mod.q("SELECT 1 FROM users WHERE id=?", (uid,))
    _, replacement = make.employer()
    assert replacement > uid
    assert mod.q("SELECT 1 FROM payments WHERE user_id=?", (uid,))
    assert not mod.q("SELECT 1 FROM payments WHERE user_id=?", (replacement,))


def test_sqlite_upgrade_reserves_deleted_payment_owner(mod, monkeypatch, tmp_path):
    import sqlite3

    monkeypatch.setattr(mod, "DB", str(tmp_path / "legacy.db"))
    c = sqlite3.connect(mod.DB)
    c.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, pw TEXT, name TEXT, google_sub TEXT);
        INSERT INTO users(id,email,google_sub) VALUES(1,'old@t.test','sub');
        CREATE TABLE payments(id INTEGER PRIMARY KEY, user_id INTEGER, status TEXT);
        INSERT INTO payments(user_id,status) VALUES(2,'PENDING');
        CREATE TABLE settings(k TEXT PRIMARY KEY, v TEXT);
        INSERT INTO settings VALUES('db_gen','legacy');
    """)
    mod.init_db()
    generation = mod._db_gen()
    assert generation and generation != "legacy"
    assert c.execute("SELECT id,google_sub FROM users").fetchone() == (1, "sub")
    with c:
        first = c.execute("INSERT INTO users(email) VALUES('first@t.test')").lastrowid
        assert first > 2
        c.execute("DELETE FROM users")
    mod.init_db()
    assert mod._db_gen() == generation
    assert c.execute("INSERT INTO users(email) VALUES('next@t.test')").lastrowid > first
    c.close()
