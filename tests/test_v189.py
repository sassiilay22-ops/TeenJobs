"""18.9: בטיחות (מסנן, תיקים, חסימה, ראיות), גיבוי, שינוי תנאים, מפה, נגישות, סרטונים וצ'אט עזרה."""
import gzip, io, json, os, re, subprocess, sys, tempfile, pytest

BIZ = {"account_type": "business", "business": "הקפה של דנה", "city": "חיפה", "reg_no": "", "branches": "1"}
def biz(mod, **kw): return {**BIZ, "category": mod.BIZ_CATS[0], **kw}
def form(mod, **kw):
    return {"title": "מלצרות בבית קפה", "city": "חיפה", "jtype": mod.TYPES[5], "wage": "40", "wage_period": "hour", "min_age": "16", "start_h": "9", "end_h": "15", "days_per_week": "2", "day": ["ה"],
            "duration": mod.DURS[0], "description": "הגשה ללקוחות בבית קפה שכונתי ונעים", "requirements": "", "vac": "on", **kw}
def apply(mod, client, make, jid, status=None, **u):
    e = make.user(**u); t = client(ip="10.189.1.%d" % (jid % 250)).login(e, "teen"); t.post(f"/apply/{jid}", {"message": "אשמח לעבוד אצלכם"})
    a = mod.q("SELECT a.id, a.user_id FROM apps a JOIN users u ON u.id=a.user_id WHERE u.email=? AND a.job_id=?", (e, jid), True)
    if status: mod.ex("UPDATE apps SET status=? WHERE id=?", (status, a["id"]))
    return t, a["id"], a["user_id"]

BAD = ["052,1234567", "אפס חמש שתיים אחת שתיים שלוש ארבע חמש שש שבע", "0️⃣5️⃣2️⃣1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣", "05\u200b2-123-4567", "٠٥٢١٢٣٤٥٦٧", "zero five two one two three four five six seven",
       "חפשי אותי בטלגרם danacohen", "האינסטגרם שלי dana_c12", "dana at gmail dot com", "dana(at)gmail.com", "תביאי לי את הטלפון שלך", "send me a pic of yourself", "dont tell your parents", "Don’t tell your mom",
       "come to my house alone", "what are you wearing", "don't tell anyone, our secret", "let's talk on whatsapp", "את יפה מאוד, יש לך חבר?", "נעבור לוואטסאפ", "בוא לבד ואל תביא אף אחד", "תוסיף אותי בדיסקורד",
       "не надо говорить родителям", "لا تخبري والديك", "יש לך אינסטגרם?"]
GOOD = ["אפשר לבוא עם הורה?", 'השכר הוא 35 ש"ח לשעה', "המשמרת מ-16:00 עד 20:00", "אפשר להתחיל ב-15/07/2026?", "יש לך ניסיון באינסטגרם?", "העבודה כוללת צילום לאינסטגרם של העסק", "יש לך חברה שגם מחפשת עבודה?",
        "אתה יכול לבוא לבד או עם הורה", "אנחנו עובדים 5 ימים, 4 שעות, 3 עובדים", "Can you start on Sunday at 4 pm?", "I will tell my parents", "What should I wear?", "קו 5, 12, 25 או 63 מגיע עד אלינו", "Меня зовут Дана, могу работать",
        "متى يبدأ العمل؟", "המקום יפה מאוד", "one two three let's go", "אני פנוי 1,2,3,4 בחודש"]
@pytest.mark.parametrize("t", BAD)
def test_filter_blocks(mod, t): assert mod.chat_check(t)[0], t
@pytest.mark.parametrize("t", GOOD)
def test_filter_lets_normal_talk_through(mod, t): assert not mod.chat_check(t)[0], t

def test_phone_in_pieces(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); t, aid, _ = apply(mod, client, make, j)
    for x in ("052", "123"): t.post(f"/chat/{aid}", {"body": x})
    n = mod.q("SELECT COUNT(*) c FROM messages WHERE app_id=?", (aid,), True)["c"]; t.post(f"/chat/{aid}", {"body": "4567"})
    assert n == 2 and mod.q("SELECT COUNT(*) c FROM messages WHERE app_id=?", (aid,), True)["c"] == 2

def test_report_makes_a_case_that_survives_deletion(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); t, aid, tid = apply(mod, client, make, j); b = client(ip="10.189.2.1").login(e, "employer")
    b.post(f"/chat/{aid}", {"body": "שלום, מתי נוח לך להגיע"}); t.post(f"/chat/{aid}/report", {"why": "הוא לא נעים"}); t.post(f"/chat/{aid}/report", {"why": "שוב"})
    cs = mod.q("SELECT * FROM cases WHERE app_id=?", (aid,)); assert len(cs) == 1 and "הוא לא נעים" in cs[0]["reason"] and "שוב" in cs[0]["reason"] and cs[0]["target_id"] == uid and "מתי נוח" in cs[0]["snap"]
    adm = client(ip="10.189.2.2").login(make.user(), admin=True); assert f"/admin/case/{cs[0]['id']}" in adm.get("/admin").get_data(as_text=True)
    assert client(ip="10.189.2.3").get(f"/admin/case/{cs[0]['id']}").status_code in (302, 404) and t.get(f"/admin/case/{cs[0]['id']}").status_code in (302, 404)
    b.post(f"/chat/{aid}", {"body": "הודעה מאוחרת יותר"})
    b.post("/account", {"pw": "kelev-gesher-7"}); assert not mod.q("SELECT 1 FROM users WHERE id=?", (uid,), True)
    assert not mod.q("SELECT 1 FROM messages WHERE app_id=?", (aid,), True)
    h = adm.get(f"/admin/case/{cs[0]['id']}").get_data(as_text=True); assert "מתי נוח" in h and "הודעה מאוחרת יותר" in h and e in h
    mod.ex("UPDATE cases SET created=1 WHERE id=?", (cs[0]["id"],)); mod.purge_cases(); assert not mod.q("SELECT 1 FROM cases WHERE id=?", (cs[0]["id"],), True)

def test_blocked_risk_message_opens_a_case(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); t, aid, _ = apply(mod, client, make, j); client(ip="10.189.3.1").login(e, "employer").post(f"/chat/{aid}", {"body": "אל תספרי להורים שלך"})
    c = mod.q("SELECT * FROM cases WHERE app_id=? AND kind='auto'", (aid,), True); assert c and c["target_id"] == uid and "אל תספרי" in c["reason"]

def test_admin_can_close_a_chat_and_ban_a_teen(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); t, aid, tid = apply(mod, client, make, j); adm = client(ip="10.189.4.1").login(make.user(), admin=True); b = client(ip="10.189.4.2").login(e, "employer")
    h = adm.get(f"/chat/{aid}").get_data(as_text=True); assert 'value="chat_shut"' in h and h.count('value="ban"') == 2
    adm.post("/admin", {"act": "chat_shut", "id": aid}); b.post(f"/chat/{aid}", {"body": "היי, אפשר מחר?"}); assert not mod.q("SELECT 1 FROM messages WHERE app_id=?", (aid,), True)
    assert "הצוות שלנו סגר" in b.get(f"/chat/{aid}").get_data(as_text=True)
    adm.post("/admin", {"act": "chat_open", "id": aid}); b.post(f"/chat/{aid}", {"body": "היי, אפשר מחר?"}); assert mod.q("SELECT 1 FROM messages WHERE app_id=?", (aid,), True)
    em = mod.q("SELECT email FROM users WHERE id=?", (tid,), True)["email"]; assert em in adm.get("/admin?uq=" + em).get_data(as_text=True)
    adm.post("/admin", {"act": "ban", "id": tid}); assert mod.q("SELECT banned FROM users WHERE id=?", (tid,), True)["banned"] == 1 and mod.q("SELECT 1 FROM messages WHERE app_id=?", (aid,), True)
    assert "הצוות שלנו סגר" in b.get(f"/chat/{aid}").get_data(as_text=True)

def test_banned_business_that_returns_is_flagged(client, make, mod, sent):
    e, uid = make.employer(business="פיצה זריזה בעמ"); mod.ex("UPDATE employers SET reg_no='516034279' WHERE user_id=?", (uid,)); j = make.job(uid); mod.ex("UPDATE jobs SET phone='052-7418296' WHERE id=?", (j,))
    client(ip="10.189.5.1").login(make.user(), admin=True).post("/admin", {"act": "ban", "id": uid})
    n = make.user(age=None); c = client(ip="10.189.5.2").login(n, "employer"); sent.clear(); c.post("/employer", biz(mod, business="פיצה  זריזה בעמ"))
    x = mod.q("SELECT * FROM employers WHERE user_id=(SELECT id FROM users WHERE email=?)", (n,), True); assert x["flagged"] == 1 and "עסק שחסמת" in x["review_flags"] and any("חסום שחזר" in s for _, s, _ in sent)
    assert mod.ban_match(-1, phone="0527418296") and mod.ban_match(-1, reg_no="516034279") and not mod.ban_match(-1, business="קפה אחר", reg_no="", phone="0521111111")
    client(ip="10.189.5.3").login(make.user(), admin=True).post("/admin", {"act": "unflag", "id": x["user_id"]}); c.post("/employer", biz(mod, business="פיצה  זריזה בעמ"))
    assert not mod.q("SELECT flagged FROM employers WHERE user_id=?", (x["user_id"],), True)["flagged"]      # המנהל אישר, אז לא מסמנים שוב
    mod.ex("DELETE FROM bans")

def test_public_details_wait_for_review(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); c = client(ip="10.189.6.1").login(e, "employer"); teen = client(ip="10.189.6.2").login(make.user(), "teen"); page = lambda x: x.get(f"/job/{j}").get_data(as_text=True)
    c.post("/employer", biz(mod, about="בית קפה שכונתי עם גינה", contact_email="jobs@cafe-dana.co.il", instagram="https://www.instagram.com/Cafe.Dana/", video="https://youtu.be/dQw4w9WgXcQ?t=3"))
    assert "גינה" not in page(teen) and any("מחכים לאישור" in s for _, s, _ in sent); h = c.get("/employer").get_data(as_text=True); assert "jobs@cafe-dana.co.il" in h and "watch?v=dQw4w9WgXcQ" in h
    c.post("/employer", biz(mod, about="בית קפה שכונתי עם גינה", contact_email="jobs@cafe-dana.co.il", instagram="cafe.dana", video="https://www.youtube.com/watch?v=dQw4w9WgXcQ"))      # שמירה שוב לא מבטלת את השינוי שמחכה
    adm = client(ip="10.189.6.3").login(make.user(), admin=True); assert 'value="pub_ok"' in adm.get("/admin").get_data(as_text=True); adm.post("/admin", {"act": "pub_ok", "id": uid})
    r = teen.get(f"/job/{j}"); h = r.get_data(as_text=True); assert "גינה" in h and "jobs@cafe-dana.co.il" in h and "instagram.com/cafe.dana/" in h and "youtube-nocookie.com/embed/dQw4w9WgXcQ" in h and "youtube-nocookie" in r.headers["Content-Security-Policy"] and "<iframe" not in h
    g = client(ip="10.189.6.4"); h = page(g); assert "jobs@cafe-dana" not in h and "instagram.com/cafe" not in h and "כדי לראות איך ליצור קשר" in h and "youtube-nocookie" not in g.get("/jobs").headers["Content-Security-Policy"]
    c.post("/employer", biz(mod, about="", contact_email="", instagram="", video="")); assert "גינה" not in page(teen) and "jobs@cafe" not in page(teen)      # מחיקה חלה מיד

def test_public_details_are_checked(client, make, mod):
    e, uid = make.employer(); c = client(ip="10.189.7.1").login(e, "employer"); g = lambda k: mod.q("SELECT * FROM employers WHERE user_id=?", (uid,), True)[k]
    for f in (dict(about="התקשרו 052-1234567"), dict(about="אל תספרי להורים שלך"), dict(contact_email="לא אימייל"), dict(instagram="a b<c>"), dict(video="https://evil.example/watch?v=dQw4w9WgXcQ"), dict(business="www.evil-site.com"), dict(business="קפה evil.com")):
        c.post("/employer", biz(mod, **{"about": "", **f})); assert not g("about") and not g("video") and not g("instagram") and not g("contact_email") and g("business") == "הקפה של דנה", f

@pytest.mark.parametrize("u,v", [("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1", "yt:dQw4w9WgXcQ"), ("https://m.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ", "yt:dQw4w9WgXcQ"), ("https://youtube.com/shorts/dQw4w9WgXcQ?si=x", "yt:dQw4w9WgXcQ"), ("youtu.be/dQw4w9WgXcQ", "yt:dQw4w9WgXcQ"),
    ("https://www.tiktok.com/@cafe.dana/video/7234567890123456789?lang=he", "tt:7234567890123456789"), ("https://vm.tiktok.com/ZMabc/", ""), ("javascript:alert(1)", ""), ("https://youtube.com/@cafe", ""), ("", ""), ("https://evil.example/a", "")])
def test_video_links(mod, u, v): assert mod.clean_video(u) == v
def test_video_link_needs_the_real_site(mod):
    for u in ("https://notyoutube.com/watch?v=dQw4w9WgXcQ", "https://evil.example/?x=youtu.be/dQw4w9WgXcQ"): assert mod.video_url(mod.clean_video(u)) in ("", "https://www.youtube.com/watch?v=dQw4w9WgXcQ")      # בכל מקרה הקישור נבנה מחדש אצלנו

def test_weekly_hours_for_minors(mod):
    with mod.app.test_request_context("/"):
        bad = lambda **k: [x for x in mod.validate_job(form(mod, **k)) if "40" in x]
        assert bad(start_h="8", end_h="16", days_per_week="6") and not bad(start_h="8", end_h="16", days_per_week="5") and not bad(start_h="8", end_h="16", days_per_week="6", min_age="18")

def test_changed_terms_are_mailed(client, make, mod, sent):
    e, uid = make.employer(); j = make.job(uid); mod.ex("UPDATE jobs SET vac=1 WHERE id=?", (j,)); _, _, u1 = apply(mod, client, make, j, status=mod.STATUSES[3], name="מתקבלת"); mod.ex("UPDATE users SET parent_email='parent189@t.test' WHERE id=?", (u1,)); apply(mod, client, make, j, name="ממתין")
    c = client(ip="10.189.8.1").login(e, "employer"); sent.clear(); c.post(f"/employer/job/{j}", form(mod, wage="45")); m = [x for x in sent if "השתנו" in x[1]]
    assert len(m) == 2 and all("היה 40 ₪ לשעה, עכשיו 45 ₪ לשעה" in b and "שעות" not in b.split("\n\n")[0].replace("לשעה", "") for _, _, b in m) and "parent189@t.test" in [x[0] for x in m]
    sent.clear(); c.post(f"/employer/job/{j}", form(mod, wage="45", description="הגשה ללקוחות בבית קפה שכונתי ונעים מאוד")); assert not [x for x in sent if "השתנו" in x[1]]

def test_branch_rename_goes_back_to_review(client, make, mod):
    e, uid = make.employer(); j = make.job(uid); mod.ex("UPDATE employers SET branch_count='4-10', account_type='business' WHERE user_id=?", (uid,)); mod.ex("INSERT INTO branches(employer_id,name,city,active) VALUES(?,?,?,1)", (uid, "סניף הנמל", "חיפה"))
    b = mod.q("SELECT id FROM branches WHERE employer_id=?", (uid,), True)["id"]; mod.ex("UPDATE jobs SET branch_id=? WHERE id=?", (b, j)); c = client(ip="10.189.9.1").login(e, "employer")
    c.post(f"/employer/branch/{b}", {"name": "סניף הנמל", "city": "חיפה", "address": "הנמל 3"}); assert mod.q("SELECT approved FROM jobs WHERE id=?", (j,), True)["approved"] == 1
    c.post(f"/employer/branch/{b}", {"name": "סניף המרכז", "city": "חיפה"}); assert mod.q("SELECT approved FROM jobs WHERE id=?", (j,), True)["approved"] == 0

def test_rejected_job_can_be_deleted(client, make, mod):
    e, uid = make.employer(); a, b = make.job(uid), make.job(uid); c = client(ip="10.189.10.1").login(e, "employer"); mod.ex("UPDATE jobs SET approved=-1, hold=1 WHERE id=?", (a,)); mod.ex("UPDATE jobs SET approved=0, hold=1 WHERE id=?", (b,))
    for x in (a, b): c.post(f"/employer/job/{x}/delete")
    assert mod.q("SELECT hold FROM jobs WHERE id=?", (a,), True)["hold"] == 2 and mod.q("SELECT hold FROM jobs WHERE id=?", (b,), True)["hold"] == 1

def test_backup_and_restore(client, make, mod, sent):
    e, uid = make.employer(business="עסק לגיבוי"); make.job(uid); assert client(ip="10.189.11.1").login(e, "employer").post("/admin/backup").status_code != 200
    r = client(ip="10.189.11.2").login(make.user(), admin=True).post("/admin/backup"); assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and any("גיבוי" in s for _, s, _ in sent)
    d = json.loads(gzip.decompress(r.data)); assert {"users", "employers", "jobs", "apps", "messages", "cases", "payments", "settings"} <= set(d["tables"]) and not {"otps", "hits", "drafts", "mailq"} & set(d["tables"])
    assert all(u["pw"] == "!" for u in d["tables"]["users"]) and b"scrypt" not in gzip.decompress(r.data)
    t = tempfile.mkdtemp(); f = os.path.join(t, "b.json.gz"); open(f, "wb").write(r.data); root = os.path.dirname(mod.__file__)
    env = {**os.environ, "SQLITE_PATH": os.path.join(t, "new.db"), "PYTHONIOENCODING": "utf-8"}; env.pop("DATABASE_URL", None); go = lambda: subprocess.run([sys.executable, "-X", "utf8", os.path.join(root, "restore_backup.py"), f], env=env, cwd=root, capture_output=True, text=True, encoding="utf-8")
    x = go(); assert x.returncode == 0, x.stderr[-800:]
    import sqlite3; con = sqlite3.connect(env["SQLITE_PATH"])
    for k in ("users", "jobs", "apps", "employers"): assert con.execute(f"SELECT COUNT(*) FROM {k}").fetchone()[0] == len(d["tables"][k]), k
    con.close(); x = go(); assert x.returncode != 0 and "כבר יש משתמשים" in x.stderr

def test_map_shows_every_open_job(client, make, mod):
    e, uid = make.employer(business="עסק במפה"); ids = [make.job(uid, title=f"משרת מפה {c}", city=c) for c in ("אילת", "קריית שמונה", "רמת גן", "גבעתיים", "יישוב אחר בצפון")]; off = make.job(uid, title="משרה סמויה במפה", city="אילת", approved=0)
    h = client(ip="10.189.12.1").get("/map").get_data(as_text=True); assert all(f"/job/{i}" in h for i in ids[:4]) and "משרה סמויה" not in h and "/jobs?city=" in h and "<svg class=\"mp-s\"" in h
    n = {r["city"]: r["c"] for r in mod.q("SELECT city, COUNT(*) c FROM jobs WHERE active=1 AND approved=1 GROUP BY city")}
    with mod.app.test_request_context("/"):
        g = mod.map_groups(n); assert sum(k["n"] for k in g) == sum(v for c, v in n.items() if c in mod.CITY_POS) and not mod.map_groups({})
        g = mod.map_groups({c: 1 for c in mod.CITY_POS}); assert all(15 < k["x"] < 365 and 15 < k["y"] < 675 for k in g) and len({k["id"] for k in g}) == len(g)
        assert min(((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** .5 for i, a in enumerate(g) for b in g[:i]) >= 24      # אפשר ללחוץ על כל עיגול בלי לפגוע בשכן
    assert set(mod.CITY_POS) == {c for c in mod.CITIES if not c.startswith("יישוב אחר")}
    en = client(ip="10.189.12.2").lang("en").get("/map").get_data(as_text=True); assert "Job map" in en and "All cities" in en

def test_help_chat(client, make, mod):
    e, uid = make.employer(); make.job(uid, city="ערד"); c = client(ip="10.189.13.1"); ask = lambda t, x=c: x.c.post("/help-chat", data={"_t": "tok", "q": t}, headers={"X-TJ": "help"}, environ_base={"REMOTE_ADDR": x.ip})
    for t, u in (("איך מגישים מועמדות?", "/jobs"), ("שכחתי סיסמה", "/forgot"), ("איך מבטלים מועמדות", "/me#apps"), ("איך מוחקים חשבון", "/account"), ("כמה צריך להרוויח?", "/guides/youth-minimum-wage"), ("איך מפרסמים משרה?", "/post"), ("ביקשו ממני כסף", "/support"), ("asdfgh", "/faq")):
        r = ask(t); assert r.status_code == 200 and u in [l[0] for l in r.json["l"]], t
    d = ask("הוא נגע בי ואני מפחד, עבודה בערד").json; assert "105" in d["a"] and "100" in d["a"]      # שאלת בטיחות מנצחת הכול
    d = ask("יש עבודה בערד לגיל 16?").json; assert "city=" in d["l"][0][0] and "age=16" in d["l"][0][0] and "פתוח" in d["a"] and client(ip="10.189.13.2").get(d["l"][0][0]).status_code == 200
    en = client(ip="10.189.13.3").lang("en"); d = ask("jobs in Arad", en).json; assert "Arad" in d["a"] and not re.search("[א-ת]", d["a"]) and c.post("/help-chat", {"q": "x"}).status_code == 302
    for _, he, e_, ln, _ in mod.HELP:
        for u, _, _ in ln: assert client(ip="10.189.13.4").get(u.split("#")[0]).status_code in (200, 302), u

def test_accessibility_button_on_every_page(client, make, mod):
    for u in ("/", "/jobs", "/map", "/accessibility", "/login", "/faq"):
        h = client(ip="10.189.14.1").get(u).get_data(as_text=True); assert 'id="awb"' in h and h.count('data-aw="') == 4 and 'id="hwb"' in h
    a = client(ip="10.189.14.2").login(make.user(), admin=True).get("/admin").get_data(as_text=True); assert 'id="awb"' in a and 'id="hwb"' not in a
    h = client(ip="10.189.14.3").lang("en").get("/").get_data(as_text=True); w = h[h.index('id="aw"'):h.index("topo.js")]; assert not re.search("[א-ת]", w), re.findall("[א-ת ]{3,}", w)
