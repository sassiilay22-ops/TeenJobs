"""14.6: ההעברה מהמסד הישן בטוחה גם אם נרשמו אנשים למסד החדש לפני שהיא רצה."""
import os, shutil, sqlite3, tempfile, time

def _fresh(mod):
    p = os.path.join(tempfile.mkdtemp(), "x.db"); shutil.copy(mod.DB, p)
    c = sqlite3.connect(p)
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
        c.execute('DELETE FROM "%s"' % t)
    c.commit(); return c

def _ins(c, tbl, **kw):
    cur = c.execute('INSERT INTO "%s"(%s) VALUES(%s)' % (tbl, ",".join(kw), ",".join("?" * len(kw))), tuple(kw.values())); return cur.lastrowid

def test_migrate_keeps_old_data_and_adds_new_rows(mod):
    old, new = _fresh(mod), _fresh(mod)
    # המסד הישן: מנהל, עסק עם משרה, נער עם מועמדות
    _ins(old, "users", id=1, email="admin@x.co", pw="OLDPW", name="מנהל")
    _ins(old, "users", id=2, email="biz@x.co", pw="p", name="עסק")
    _ins(old, "users", id=3, email="teen@x.co", pw="p", name="נער")
    _ins(old, "employers", user_id=2, business="קפה ישן", city="חיפה", verified=1, paid=1)
    _ins(old, "jobs", id=1, employer_id=2, title="משרה ישנה", city="חיפה", approved=1, active=1)
    _ins(old, "apps", id=1, user_id=3, job_id=1, message="היי")
    _ins(old, "settings", k="grandfather_94", v="1"); old.commit()
    # המסד החדש: מישהו נרשם בינתיים עם אותו אימייל של המנהל, ועסק חדש עם משרה, מועמד ושיחה
    _ins(new, "users", id=1, email="ADMIN@x.co", pw="NEWPW", name="מנהל חדש")
    _ins(new, "users", id=2, email="newbiz@x.co", pw="p", name="עסק חדש")
    _ins(new, "users", id=3, email="newteen@x.co", pw="p", name="נערה")
    _ins(new, "employers", user_id=2, business="פיצה חדשה", city="חיפה", verified=0, paid=0)
    _ins(new, "branches", id=1, employer_id=2, name="סניף מרכז")
    _ins(new, "jobs", id=1, employer_id=2, branch_id=1, title="משרה חדשה", city="חיפה", approved=1, active=1)
    _ins(new, "apps", id=1, user_id=3, job_id=1, message="שלום")
    _ins(new, "messages", id=1, app_id=1, sender_id=2, body="בואי לראיון", t=time.time())
    _ins(new, "favs", user_id=3, job_id=1)
    _ins(new, "payments", id=1, user_id=2, order_id="o1", amount="19.90", status="COMPLETED", purpose="boost:1")
    _ins(new, "stats", d="2026-12-26", k="view", n=5); new.commit()

    done = mod.migrate(old.cursor(), False, new.cursor(), False); new.commit()
    one = lambda sql, a=(): new.execute(sql, a).fetchone()
    # הישן נשאר עם אותם מספרים: המנהל עם הסיסמה הישנה, המשרה הישנה והמועמדות שלה
    assert one("SELECT pw FROM users WHERE id=1") == ("OLDPW",)
    assert one("SELECT title FROM jobs WHERE id=1") == ("משרה ישנה",)
    assert one("SELECT user_id, job_id FROM apps WHERE id=1") == (3, 1)
    assert one("SELECT COUNT(*) FROM users WHERE LOWER(email)='admin@x.co'") == (1,)
    # החדש נוסף עם מספרים חדשים, וכל ההפניות מתאימות
    biz = one("SELECT id FROM users WHERE email='newbiz@x.co'")[0]; teen = one("SELECT id FROM users WHERE email='newteen@x.co'")[0]
    assert biz not in (1, 2, 3) and teen not in (1, 2, 3)
    assert one("SELECT business FROM employers WHERE user_id=?", (biz,)) == ("פיצה חדשה",)
    job, br = one("SELECT id, branch_id FROM jobs WHERE title='משרה חדשה'")
    assert job != 1 and one("SELECT employer_id, name FROM branches WHERE id=?", (br,)) == (biz, "סניף מרכז")
    app_id = one("SELECT id FROM apps WHERE user_id=? AND job_id=?", (teen, job))[0]
    assert one("SELECT sender_id, body FROM messages WHERE app_id=?", (app_id,)) == (biz, "בואי לראיון")
    assert one("SELECT 1 FROM favs WHERE user_id=? AND job_id=?", (teen, job))
    assert one("SELECT purpose FROM payments WHERE order_id='o1'") == ("boost:%d" % job,)
    assert one("SELECT n FROM stats WHERE d='2026-12-26' AND k='view'") == (5,)
    # סימון שההעברה בוצעה + דור מסד חדש (מנתק את כל החיבורים הישנים)
    assert one("SELECT 1 FROM settings WHERE k='old_db_copied'") and one("SELECT v FROM settings WHERE k='db_gen'")[0]
    assert done["new:users"] == 2 and done["new:jobs"] == 1

def test_site_is_open_by_default_outside_production(mod, client):
    assert mod.MAINTENANCE is False          # באתר החי (PROD) ברירת המחדל היא מצב שיפוץ
    assert "האתר בשיפוץ" not in client().get("/").get_data(as_text=True)


def test_sqlite_user_ids_survive_upgrade_and_restart(mod, tmp_path, monkeypatch):
    monkeypatch.setattr(mod, "DB", str(tmp_path / "legacy.db"))
    c = sqlite3.connect(mod.DB)
    c.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, banned INTEGER DEFAULT 0);
        INSERT INTO users VALUES(7, 'existing@test', 1);
        CREATE TABLE settings(k TEXT PRIMARY KEY, v TEXT);
        INSERT INTO settings VALUES('db_gen', 'legacy');
    """)
    mod.init_db()
    generation = mod._db_gen()
    assert generation and generation != "legacy"
    assert c.execute("SELECT id, email, banned FROM users").fetchone() == (7, "existing@test", 1)
    with c:
        c.execute("DELETE FROM users")
    mod.init_db()
    assert mod._db_gen() == generation
    with c:
        assert _ins(c, "users", email="new@test") > 7
    c.close()


def test_sqlite_retires_legacy_account_credentials(mod, client, make):
    from flask.sessions import SecureCookieSessionInterface
    from itsdangerous import URLSafeTimedSerializer

    email = make.user()
    uid = mod.q("SELECT id FROM users WHERE email=?", (email,), True)["id"]
    mod.ex("INSERT INTO alerts(user_id) VALUES(?)", (uid,))
    legacy = URLSafeTimedSerializer(mod.app.secret_key, salt="alerts-off").dumps(uid)
    c = client()
    c.get("/alerts/off/" + legacy)
    assert mod.q("SELECT 1 FROM alerts WHERE user_id=?", (uid,), True)
    cookie = SecureCookieSessionInterface().get_signing_serializer(mod.app).dumps({"uid": uid, "mode": "teen"})
    c.c.set_cookie("session", cookie)
    assert c.get("/me").headers["Location"].startswith("/login")
    mod.ex("DELETE FROM users WHERE id=?", (uid,))
    assert mod.ex("INSERT INTO users(email) VALUES(?)", (email,)) > uid
    mod.ex("DELETE FROM alerts WHERE user_id=?", (uid,))
