# -*- coding: utf-8 -*-
"""TeenJobs – סוכן בדיקה יומי, חינמי לגמרי.

האתר מריץ אותו לבד פעם ביום (app.py → agent_tick), ושומר את הדוח בלוח הניהול.
אין שימוש ב-Claude או בשירות בתשלום: כל הבדיקות הן כללים קבועים.
אפשר גם להריץ ידנית מהמחשב:  python daily_agent.py https://teenjobs-oyys.onrender.com
"""
import sys
import json
import re
import time
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from datetime import datetime, timezone

MAX_PAGES = 45
TIMEOUT = 15
SLOW = 4.0          # שניות: עמוד שנטען לאט מזה מסומן
USER_AGENT = "TeenJobs-DailyHealthAgent/2.0"

SKIP_PREFIXES = ("/admin", "/account", "/verify", "/reset", "/employer", "/me", "/logout", "/lang",
                 "/qr", "/switch", "/register", "/login", "/pay", "/alerts", "/forgot", "/fav")
SKIP_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".css", ".js", ".pdf", ".zip", ".woff", ".woff2")
SEV_RANK = {"critical": 0, "warning": 1, "info": 2}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.in_title, self.description, self.robots, self.links = "", False, "", "", []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); tag = tag.lower()
        if tag == "title": self.in_title = True
        elif tag == "meta":
            name = (a.get("name") or "").lower()
            if name == "description": self.description = (a.get("content") or "").strip()
            elif name == "robots": self.robots = (a.get("content") or "").lower()
        elif tag == "a" and a.get("href"): self.links.append(a["href"].strip())

    def handle_endtag(self, tag):
        if tag.lower() == "title": self.in_title = False

    def handle_data(self, data):
        if self.in_title: self.title += data


def _origin(url):
    try:
        p = urllib.parse.urlsplit(url)
        if p.scheme in ("http", "https") and re.fullmatch(
            r"(?:[a-z0-9.-]+|\[[a-f0-9:.]+\])(?::[0-9]+)?", p.netloc, re.IGNORECASE | re.ASCII
        ):
            port = p.port
            return p.scheme, p.hostname, port if port is not None else {"http": 80, "https": 443}[p.scheme]
    except ValueError:
        pass
    return None


def canonical_site(value):
    """Accept only an explicit HTTP(S) origin, with an optional trailing slash."""
    value = value.strip()
    if not _origin(value) or any(c.isspace() or ord(c) < 32 or c in "?#" for c in value):
        return None
    p = urllib.parse.urlsplit(value)
    if p.path in ("", "/"):
        return f"{p.scheme}://{p.netloc}"
    return None


class _SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, origin):
        self.origin = origin

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if _origin(newurl) != self.origin:
            raise urllib.error.HTTPError(req.full_url, code, "Cross-origin redirect blocked", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_fetch(url, origin):
    """מחזיר (קוד, סוג תוכן, גוף, שגיאה)."""
    try:
        url = urllib.parse.quote(url, safe=":/?&=%#[]")       # כתובות בעברית (למשל /jobs/type/בייביסיטר)
        if origin is None or _origin(url) != origin:
            return 0, "", b"", "Cross-origin request blocked"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,*/*"})
        opener = urllib.request.build_opener(_SameOriginRedirect(origin))
        with opener.open(req, timeout=TIMEOUT) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read(1_500_000), None
    except urllib.error.HTTPError as err:
        with err:
            return err.code, (err.headers.get("Content-Type", "") if err.headers else ""), b"", str(err)
    except Exception as err:
        return 0, "", b"", str(err)


class Agent:
    def __init__(self, site_url, fetch=None):
        self.site = canonical_site(site_url)
        if not self.site:
            raise ValueError("Expected an HTTP(S) site origin")
        self.origin = _origin(self.site)
        self.fetch = fetch or (lambda url: http_fetch(url, self.origin))
        self.issues, self._seen, self.pages, self.titles, self.slowest = [], set(), 0, {}, (0.0, "")

    # ---------- עזרים ----------
    def issue(self, severity, title, detail, path=""):
        key = (title, path)
        if key not in self._seen:
            self._seen.add(key)
            self.issues.append({"severity": severity, "title": title, "detail": detail, "path": path})

    def _path(self, url):
        p = urllib.parse.urlsplit(url)
        return urllib.parse.unquote(p.path) or "/"          # אותו עמוד, בין אם כתוב בעברית ובין אם מקודד

    def _internal(self, url):
        return _origin(url) == self.origin

    def _skip(self, path):
        path = path.lower()
        return any(path == s or path.startswith(s + "/") for s in SKIP_PREFIXES) or path.endswith(SKIP_EXTENSIONS)

    def get(self, path):
        t = time.time()
        status, ctype, body, err = self.fetch(self.site + path)
        dt = time.time() - t
        if dt > self.slowest[0]: self.slowest = (dt, path)
        return status, ctype or "", body or b"", err, dt

    # ---------- בדיקות ----------
    def check_basics(self):
        st, _, body, err, _ = self.get("/health")
        if st != 200 or body.strip().lower() != b"ok":
            self.issue("critical", "האתר לא עונה", f"/health החזיר {st or 'שגיאת רשת'} {err or ''}".strip(), "/health")
        st, _, body, _, _ = self.get("/robots.txt")
        if st != 200: self.issue("warning", "robots.txt חסר", f"התקבל {st}", "/robots.txt")
        elif b"sitemap" not in body.lower(): self.issue("info", "robots.txt בלי מפת אתר", "חסרה שורת Sitemap.", "/robots.txt")

    def read_sitemap(self):
        st, _, body, err, _ = self.get("/sitemap.xml")
        if st != 200:
            self.issue("warning", "מפת האתר לא זמינה", f"התקבל {st or 'שגיאת רשת'}", "/sitemap.xml"); return []
        try:
            out = []
            for el in ET.fromstring(body).iter():
                if el.tag.rsplit("}", 1)[-1] == "loc" and el.text:
                    u = urllib.parse.urljoin(self.site + "/", el.text.strip())
                    if self._internal(u) and not self._skip(self._path(u)): out.append(self._path(u))
                    elif not self._internal(u):
                        self.issue("warning", "מפת האתר מצביעה לכתובת אחרת", el.text.strip()[:120], "/sitemap.xml")
            if not out: self.issue("warning", "מפת האתר ריקה", "לא נמצאו כתובות.", "/sitemap.xml")
            return out
        except Exception as err:
            self.issue("warning", "לא ניתן לקרוא את מפת האתר", str(err)[:200], "/sitemap.xml"); return []

    def scan(self, path):
        st, ctype, body, err, dt = self.get(path)
        self.pages += 1
        if st == 404: self.issue("warning", "קישור שבור (404)", "עמוד שמקושר באתר לא קיים.", path); return []
        if st != 200:
            self.issue("critical" if st == 0 or st >= 500 else "warning", f"עמוד לא נטען ({st or 'שגיאת רשת'})", (err or "")[:200], path); return []
        if dt > SLOW: self.issue("info", "עמוד איטי", f"נטען ב-{dt:.1f} שניות.", path)
        if "html" not in ctype.lower(): return []
        p = PageParser()
        try: p.feed(body.decode("utf-8", errors="replace"))
        except Exception: return []
        title = " ".join(p.title.split())
        if not title: self.issue("warning", "חסרה כותרת לעמוד", "אין <title>.", path)
        else: self.titles.setdefault(title, []).append(path)
        if len(p.description) < 40 and "noindex" not in p.robots:
            self.issue("info", "תיאור לגוגל חסר או קצר", "meta description קצר מ-40 תווים.", path)
        found = []
        for h in p.links:
            if h.startswith(("mailto:", "tel:", "javascript:", "data:", "#")): continue
            u = urllib.parse.urljoin(self.site + path, h)
            if self._internal(u):
                q = self._path(u)
                if not self._skip(q) and q not in found: found.append(q)
        return found

    def extra(self):
        """מקום לבדיקות נוספות (האתר מוסיף כאן בדיקות של מסד הנתונים)."""
        return {}

    # ---------- ריצה ----------
    def run(self):
        started = time.time()
        self.check_basics()
        queue, seen = ["/"] + self.read_sitemap(), set()
        while queue and self.pages < MAX_PAGES:
            path = queue.pop(0)
            if path in seen or self._skip(path): continue
            seen.add(path)
            for f in self.scan(path):
                if f not in seen and f not in queue: queue.append(f)
        for title, paths in self.titles.items():
            if len(paths) > 2: self.issue("info", "כותרת כפולה", f"אותה כותרת ב-{len(paths)} עמודים: {title[:60]}", paths[0])
        stats = self.extra() or {}
        self.issues.sort(key=lambda i: SEV_RANK.get(i["severity"], 3))
        c = {s: sum(1 for i in self.issues if i["severity"] == s) for s in SEV_RANK}
        score = max(0, min(100, 100 - c["critical"] * 25 - c["warning"] * 7 - c["info"] * 2))
        status = "critical" if c["critical"] else "needs_attention" if c["warning"] else "healthy"
        report = {"scanned_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "site": self.site,
                  "pages": self.pages, "status": status, "score": score, "counts": c, "stats": stats,
                  "seconds": round(time.time() - started, 1),
                  "slowest": {"path": self.slowest[1], "s": round(self.slowest[0], 1)}, "issues": self.issues[:60]}
        report["summary"] = summarize(report)
        return report


def summarize(r):
    """סיכום בעברית פשוטה, בלי AI (חינם)."""
    c = r["counts"]
    head = {"healthy": "✔ האתר תקין.", "needs_attention": "האתר עובד, אבל יש דברים לתקן.",
            "critical": "✖ יש בעיה חמורה באתר!"}[r["status"]]
    parts = [f"{head} ציון {r['score']}/100. נבדקו {r['pages']} עמודים ב-{r['seconds']} שניות."]
    if c["critical"] or c["warning"]:
        top = [i["title"] + (f" ({i['path']})" if i["path"] else "") for i in r["issues"] if i["severity"] != "info"][:3]
        parts.append("הכי חשוב לטפל: " + " · ".join(top) + ".")
    if c["info"]: parts.append(f"עוד {c['info']} הערות קטנות, לא דחוף.")
    return " ".join(parts)


if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit("שימוש: python daily_agent.py https://כתובת-האתר")
    rep = Agent(sys.argv[1]).run()
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    raise SystemExit(2 if rep["status"] == "critical" else 0)
