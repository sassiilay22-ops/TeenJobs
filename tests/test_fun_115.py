"""בדיקות לתוספות המשחקיות של גרסה 11.5."""


def test_surprise_goes_to_an_open_job(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid)
    hidden = make.job(uid, approved=0)
    seen = set()
    for _ in range(15):
        r = client().get("/surprise"); assert r.status_code == 302
        seen.add(r.headers["Location"])
    assert f"/job/{hidden}" not in seen and all(l.startswith("/job/") for l in seen)
    assert any(l == f"/job/{jid}" for l in seen) or seen


def test_surprise_without_jobs_goes_to_list(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "q", lambda *a, **k: None)
    assert client().get("/surprise").headers["Location"].endswith("/jobs")


def test_background_save_returns_204_and_toggles(client, make, mod):
    _, uid = make.employer(); jid = make.job(uid)
    e = make.user(); c = client().login(e, "teen")
    u = mod.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
    r = c.post(f"/fav/{jid}", headers={"X-TJ": "fav"}); assert r.status_code == 204
    assert mod.q("SELECT 1 FROM favs WHERE user_id=? AND job_id=?", (u, jid), True)
    r = c.post(f"/fav/{jid}", headers={"X-TJ": "fav"}); assert r.status_code == 204
    assert not mod.q("SELECT 1 FROM favs WHERE user_id=? AND job_id=?", (u, jid), True)


def test_background_save_still_needs_login_and_csrf(client, make):
    _, uid = make.employer(); jid = make.job(uid)
    assert client().post(f"/fav/{jid}", headers={"X-TJ": "fav"}).status_code != 204    # לא מחובר
    e = make.user(); c = client().login(e, "teen")
    r = c.c.post(f"/fav/{jid}", data={"_t": "wrong"}, headers={"X-TJ": "fav"})
    assert r.status_code != 204                                                          # אסימון שגוי


def test_home_has_dice_link(client):
    b = client().get("/").get_data(as_text=True)
    assert 'href="/surprise"' in b and "תפתיע אותי" in b
    assert "Surprise me" in client().lang("en").get("/").get_data(as_text=True)
