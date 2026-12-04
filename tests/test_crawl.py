"""סריקה של כל הנתיבים באתר, בכל תפקיד (אורח, נער/ה, מעסיק, מנהל) ובשתי השפות: אף דף לא מחזיר שגיאת שרת."""
import re
import pytest

SKIP = ("/logout", "/lang/", "/static/", "/_test/", "/alerts/off/", "/reset/", "/pay/", "/switch/")

def _routes(mod, jid, uid, aid):
    out = set()
    for r in mod.app.url_map.iter_rules():
        if "GET" not in r.methods or r.rule.startswith(SKIP): continue
        url = r.rule
        for a in r.arguments:
            val = {"jid": jid, "aid": aid, "uid": uid, "slug": "youth-minimum-wage", "n": 1, "m": "teen", "l": "he", "page": "terms"}.get(a, 1)
            url = re.sub(r"<(?:[a-z]+:)?" + a + ">", str(val), url)
        if "<" not in url: out.add(url)
    return sorted(out)

@pytest.mark.parametrize("role", ["guest", "teen", "employer", "admin"])
@pytest.mark.parametrize("lang", ["he", "en"])
def test_every_page_loads(client, make, mod, role, lang):
    biz, uid = make.employer(); jid = make.job(uid)
    teen = make.user(age=16)
    tid = mod.q("SELECT id FROM users WHERE email=?", (teen,), True)["id"]
    mod.ex("INSERT INTO apps(user_id, job_id, message) VALUES(?,?,?)", (tid, jid, "היי"))
    aid = mod.q("SELECT id FROM apps ORDER BY id DESC LIMIT 1", (), True)["id"]
    c = client(ip="10.9.%d.%d" % (len(role), len(lang))).lang(lang)
    if role == "teen": c.login(teen, "teen")
    if role == "employer": c.login(biz, "employer")
    if role == "admin": c.login("", admin=True)
    bad = []
    for url in _routes(mod, jid, uid, aid):
        r = c.get(url)
        if r.status_code >= 500: bad.append((url, r.status_code))
    assert not bad, bad
