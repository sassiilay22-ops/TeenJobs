"""צ'אט בין מועמד/ת למעסיק: רק שני הצדדים רואים, הודעות נשמרות, מייל אחד עד שקוראים."""

def _setup(make, mod):
    biz, eid = make.employer(); jid = make.job(eid)
    teen = make.user(); tid = mod.q("SELECT id FROM users WHERE email=?", (teen,), True)["id"]
    mod.ex("INSERT INTO apps(user_id,job_id,message) VALUES(?,?,?)", (tid, jid, "שלום"))
    aid = mod.q("SELECT id FROM apps WHERE user_id=? AND job_id=?", (tid, jid), True)["id"]
    return biz, teen, jid, aid

def test_teen_and_employer_can_chat(client, make, mod, sent):
    biz, teen, jid, aid = _setup(make, mod); sent.clear()
    t = client(ip="10.50.0.1").login(teen, "teen")
    assert f'href="/chat/{aid}"' in t.get(f"/job/{jid}").get_data(as_text=True)
    assert f'href="/chat/{aid}"' in t.get("/me").get_data(as_text=True)
    r = t.post(f"/chat/{aid}", {"body": "היי, מתי הראיון?"})
    assert r.status_code == 302
    t.post(f"/chat/{aid}", {"body": "ועוד שאלה"})
    assert len(sent) == 1 and sent[0][0] == biz and f"/chat/{aid}" in sent[0][2]      # מייל אחד בלבד עד שקוראים
    e = client(ip="10.50.0.2").login(biz, "employer")
    assert '<span class="badge">2</span>' in e.get(f"/employer/job/{jid}/applicants").get_data(as_text=True)
    b = e.get(f"/chat/{aid}").get_data(as_text=True)
    assert "היי, מתי הראיון?" in b and "ועוד שאלה" in b
    assert 'class="badge"' not in e.get(f"/employer/job/{jid}/applicants").get_data(as_text=True)    # נקרא
    r = e.post(f"/chat/{aid}", {"body": "מחר ב-10", "ajax": "1"})
    assert r.status_code == 200 and r.get_json()["ok"]
    d = t.get(f"/chat/{aid}?after=0").get_json()["m"]
    assert [m["body"] for m in d] == ["היי, מתי הראיון?", "ועוד שאלה", "מחר ב-10"] and d[0]["mine"] and not d[2]["mine"]

def test_chat_is_private(client, make, mod):
    biz, teen, jid, aid = _setup(make, mod)
    other = make.user()
    assert client(ip="10.50.0.3").login(other, "teen").get(f"/chat/{aid}").status_code == 404
    biz2, _ = make.employer(business="עסק אחר")
    assert client(ip="10.50.0.4").login(biz2, "employer").post(f"/chat/{aid}", {"body": "שלום"}).status_code == 404
    assert client().get(f"/chat/{aid}").headers["Location"].startswith("/login")

def test_chat_escapes_html_and_limits(client, make, mod):
    biz, teen, jid, aid = _setup(make, mod)
    t = client(ip="10.50.0.5").login(teen, "teen")
    t.post(f"/chat/{aid}", {"body": "<script>alert(1)</script>"})
    b = t.get(f"/chat/{aid}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in b and "&lt;script&gt;" in b
    assert t.post(f"/chat/{aid}", {"body": "   ", "ajax": "1"}).status_code == 400

def test_deleting_job_removes_messages(client, make, mod):
    biz, teen, jid, aid = _setup(make, mod)
    client(ip="10.50.0.6").login(teen, "teen").post(f"/chat/{aid}", {"body": "שלום"})
    mod.purge_job(jid)
    assert mod.q("SELECT COUNT(*) c FROM messages WHERE app_id=?", (aid,), True)["c"] == 0
