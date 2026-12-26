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

def test_dashboards_have_side_menu_in_both_languages(client, make, mod):
    """15.0: תפריט הצד מופיע באזור של כל תפקיד, מתורגם באנגלית, והעמוד הנוכחי מסומן."""
    biz, uid = make.employer(); make.job(uid); teen = make.user(age=16)
    for who, mode, url, he, en in ((teen, "teen", "/me", "המועמדויות שלי", "My applications"), (biz, "employer", "/employer", "המשרות שלי", "My jobs")):
        for lang, yes, no in (("he", he, en), ("en", en, he)):
            c = client(ip="10.8.%d.%d" % (len(mode), len(lang))).lang(lang); c.login(who, mode)
            side = c.get(url).get_data(as_text=True).split('class="side"')[1].split("</nav>")[0]
            assert yes in side and no not in side, (url, lang)
            assert 'aria-current=page' in side

def test_every_design_file_exists(mod):
    """כל קובץ עיצוב שהאתר מפנה אליו באמת נמצאת בתיקייה."""
    import os
    root = os.path.dirname(os.path.abspath(mod.__file__)); src = open(os.path.join(root, "app.py"), encoding="utf-8").read() + mod.CSS
    names = set(re.findall(r"/static/([\w/-]+\.(?:webp|js|png|jpg))", src)); assert {"topo.webp", "topo.js"} <= names
    assert not [n for n in names if not os.path.exists(os.path.join(root, "static", n))]
