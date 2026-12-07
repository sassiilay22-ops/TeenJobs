"""9.5.1: אייקון האתר הוא הלוגו TJ (ולא תמונת הדמות), גם ב-favicon.ico וגם בקישורים בדף."""
import os


def test_favicon_is_tj_logo(client, mod):
    c = client()
    r = c.get("/favicon.ico")
    assert r.status_code == 200 and r.mimetype == "image/x-icon" and r.data[:4] == b"\x00\x00\x01\x00"     # קובץ ICO אמיתי
    assert r.data != c.get("/logo.png").data                                                               # לא תמונת הדמות
    page = c.get("/").get_data(as_text=True)
    assert "/favicon.ico?v=4" in page and "/static/apple-touch-icon.png?v=4" in page and "icon-192.png?v=4" in page
    for n in ("icon-48.png", "icon-192.png", "icon-512.png", "apple-touch-icon.png"):
        assert c.get("/static/" + n).status_code == 200
