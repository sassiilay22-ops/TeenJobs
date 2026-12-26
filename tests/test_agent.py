"""הסוכן היומי: סורק את האתר בחינם (בלי Claude), שומר דוח, מציג אותו למנהל ושולח מייל רק על בעיה חמורה."""
SITE = "https://site.test"

def _fetch(client):
    c = client(ip="10.9.9.9")
    def fetch(url):
        r = c.get(url[len(SITE):] or "/")
        return r.status_code, r.content_type, r.get_data(), None
    return fetch

def test_agent_scans_and_reports(client, make, mod, sent, monkeypatch):
    biz, uid = make.employer(); make.job(uid)
    monkeypatch.setattr(mod, "DEV_MODE", False)
    sent.clear()
    assert mod.run_agent(SITE, _fetch(client), wait=True)
    rep = mod.agent_report()
    assert rep and rep["pages"] > 5 and rep["stats"]["live_jobs"] >= 1 and rep["summary"] and rep["when"]
    assert not any(i["title"].startswith("קישור שבור") for i in rep["issues"]), rep["issues"]
    assert not any("ANTHROPIC" in str(rep) for _ in [0])           # חינמי: בלי מפתח API
    b = client().login("", admin=True).get("/admin").get_data(as_text=True)
    assert 'id="agent"' in b and rep["summary"][:20] in b and "להריץ בדיקה עכשיו" in b
    assert not sent                                                 # אין בעיה חמורה → אין מייל

def test_agent_mails_admin_on_critical(client, mod, sent, monkeypatch):
    monkeypatch.setattr(mod, "DEV_MODE", True)                      # מיילים לא מחוברים = בעיה חמורה
    sent.clear()
    mod.run_agent(SITE, _fetch(client), wait=True)
    rep = mod.agent_report()
    assert rep["status"] == "critical" and any("הסוכן היומי" in s for _, s, _ in sent)

def test_agent_finds_broken_site(mod):
    rep = mod.daily_agent.Agent(SITE, lambda u: (0, "", b"", "down")).run()
    assert rep["status"] == "critical" and rep["issues"][0]["title"] == "האתר לא עונה"

def test_hebrew_addresses_are_encoded(mod, monkeypatch):
    seen = []
    def fake_open(req, timeout=0): seen.append(req.full_url); raise OSError("stop")
    monkeypatch.setattr(mod.daily_agent.urllib.request, "urlopen", fake_open)
    st, _, _, err = mod.daily_agent.http_fetch(SITE + "/jobs/type/בייביסיטר")
    assert st == 0 and err == "stop" and seen[0].isascii() and "%D7%91" in seen[0]
    assert mod.daily_agent.Agent(SITE)._path(SITE + "/jobs/type/%D7%91") == "/jobs/type/ב"

def test_run_button_is_admin_only(client, make, mod, monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "run_agent", lambda base, *a, **k: calls.append(base) or True)
    biz, _ = make.employer()
    client().login(biz, "employer").post("/admin", {"act": "agent_run"})
    assert not calls
    client().login("", admin=True).post("/admin", {"act": "agent_run"})
    assert calls

def test_health_runs_agent_once_a_day_only_live(client, mod, monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "run_agent", lambda base, *a, **k: calls.append(base) or True)
    mod.put_setting("agent_last", "0")
    assert client().get("/health").get_data(as_text=True) == "ok" and not calls      # לא באתר החי – לא רץ
    monkeypatch.setattr(mod, "PROD", True); monkeypatch.setattr(mod, "warm", lambda: None); mod._TICK = 0
    client().get("/health"); mod._TICK = 0; client().get("/health")
    assert len(calls) == 1                                                            # פעם אחת ב-24 שעות


def test_agent_stops_resolving_html_links_when_crawl_is_full(mod, monkeypatch):
    agent_module = mod.daily_agent
    monkeypatch.setattr(agent_module, "MAX_PAGES", 4)
    pages = {
        "/health": ("text/plain", "ok"),
        "/robots.txt": ("text/plain", "Sitemap: /sitemap.xml"),
        "/sitemap.xml": ("application/xml", "<urlset><loc>/seed</loc></urlset>"),
        "/": ("text/html", '<a href="/seed">duplicate</a><a href="/admin">skip</a>'
              '<a href="https://other.test/">external</a><a href="/first">first</a>'
              '<a href="/%66irst?x=1">duplicate</a><a href="/second">second</a>'
              '<a href="/extra">beyond budget</a><title>Home</title>'),
        "/seed": ("text/html", '<a href="/more">beyond budget</a><title>Seed</title>'),
    }
    fetched, resolved = [], []

    def fetch(url):
        path = url[len(SITE):]
        fetched.append(path)
        kind, text = pages.get(path, ("text/plain", ""))
        return 200, kind, text.encode(), None

    agent = agent_module.Agent(SITE, fetch)
    original_path = agent._path

    def resolve(url):
        path = original_path(url)
        resolved.append(path)
        return path

    monkeypatch.setattr(agent, "_path", resolve)
    assert agent.run()["pages"] == 4
    assert fetched[3:] == ["/", "/seed", "/first", "/second"]
    assert "/extra" not in resolved and "/more" not in resolved
    assert agent.titles == {"Home": ["/"], "Seed": ["/seed"]}


def test_agent_caps_sitemap_seeds_in_order(mod, monkeypatch):
    agent_module = mod.daily_agent
    monkeypatch.setattr(agent_module, "MAX_PAGES", 3)
    sitemap = ("<urlset><loc>/</loc><loc>/first</loc><loc>/%66irst</loc>"
               "<loc>/login</loc><loc>/second</loc><loc>/extra</loc>"
               "<loc>https://other.test/</loc></urlset>")
    fetched = []

    def fetch(url):
        path = url[len(SITE):]
        fetched.append(path)
        if path == "/sitemap.xml":
            return 200, "application/xml", sitemap.encode(), None
        return 200, "text/plain", b"ok Sitemap: /sitemap.xml", None

    agent = agent_module.Agent(SITE, fetch)
    original_path = agent._path

    resolved = []

    def resolve(url):
        path = original_path(url)
        resolved.append(path)
        return path

    monkeypatch.setattr(agent, "_path", resolve)
    report = agent.run()
    assert report["pages"] == 3
    assert fetched[3:] == ["/", "/first", "/second"]
    assert "/extra" not in resolved
    assert any(i["detail"] == "https://other.test/" for i in report["issues"])
