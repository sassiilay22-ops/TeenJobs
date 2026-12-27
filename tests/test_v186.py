"""18.6: הפונט יושב באתר עצמו. שום דף לא פונה ל-Google בשביל פונטים."""
import re

def test_font_is_local_everywhere(client, mod, monkeypatch):
    c = client(); css = mod.CSS
    urls = set(re.findall(r"/static/rubik-[a-z]+\.woff2\?v=1", css)); assert len(urls) == 2
    for u in urls:
        r = c.get(u); assert r.status_code == 200 and r.data[:4] == b"wOF2" and r.mimetype == "font/woff2" and "immutable" in r.headers["Cache-Control"]
        assert u in c.get("/sw.js").get_data(as_text=True)
    pages = [c.get(p) for p in ("/", "/jobs", "/privacy", "/offline", "/waking")]
    monkeypatch.setattr(mod, "MAINTENANCE", True); pages.append(c.get("/"))
    for r in pages:
        h = r.get_data(as_text=True); assert "fonts.g" not in h and "Google Fonts" not in h and "rubik-hebrew.woff2" in h
        assert "fonts.g" not in r.headers["Content-Security-Policy"] and "font-src 'self'" in r.headers["Content-Security-Policy"]
