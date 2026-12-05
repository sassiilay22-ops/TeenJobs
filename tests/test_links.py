"""כל קישור פנימי שמופיע באתר מוביל לדף קיים (אין קישורים שבורים), לאורח, לנער/ה ולמעסיק, בשתי השפות."""
import re
import pytest

SKIP = ("/logout", "/lang/", "/static/", "/switch/", "/alerts/off/", "/reset/", "/pay/", "/qr")

@pytest.mark.parametrize("role", ["guest", "teen", "employer"])
@pytest.mark.parametrize("lang", ["he", "en"])
def test_no_broken_internal_links(client, make, mod, role, lang):
    biz, uid = make.employer(); make.job(uid)
    c = client(ip=f"10.11.{len(role)}.{len(lang)}").lang(lang)
    if role == "teen": c.login(make.user(age=16), "teen")
    if role == "employer": c.login(biz, "employer")
    seen, todo, bad = set(), ["/"], []
    while todo and len(seen) < 120:
        url = todo.pop()
        if url in seen: continue
        seen.add(url)
        r = c.get(url)
        if r.status_code == 404: bad.append(url); continue
        if r.status_code != 200 or "text/html" not in r.content_type: continue
        for h in re.findall(r'href="(/[^"#?]*)', r.get_data(as_text=True)):
            if not h.startswith(SKIP) and h not in seen and not h.startswith("//"): todo.append(h)
    assert not bad, bad
    assert len(seen) > 20
