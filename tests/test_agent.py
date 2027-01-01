"""הסוכן היומי: סורק את האתר בחינם (בלי Claude), שומר דוח, מציג אותו למנהל ושולח מייל רק על בעיה חמורה."""
from email.message import Message
from io import BytesIO
from urllib.response import addinfourl

import pytest

SITE = "https://site.test"

@pytest.fixture
def crawler_http(mod, monkeypatch):
    requests, responses = [], {}

    def respond(self, req):
        requests.append(req.full_url)
        status, location = responses[req.full_url]
        headers = Message()
        headers["Content-Type"] = "text/html"
        if location is not None:
            headers["Location"] = location
        response = addinfourl(BytesIO(b"ok"), headers, req.full_url, status)
        response.msg = "Test response"
        return response

    # Replace only the transport; urllib still handles every redirect response.
    request = mod.daily_agent.urllib.request
    monkeypatch.setattr(request, "getproxies", lambda: {})
    monkeypatch.setattr(request.HTTPHandler, "http_open", respond)
    monkeypatch.setattr(request.HTTPSHandler, "https_open", respond)
    monkeypatch.setattr(request.FTPHandler, "ftp_open", respond)
    return requests, responses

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

def test_hebrew_addresses_are_encoded(mod, crawler_http):
    seen, responses = crawler_http
    encoded = SITE + "/jobs/type/%D7%91"
    responses[encoded] = (200, None)
    assert mod.daily_agent.http_fetch(SITE + "/jobs/type/ב") == (200, "text/html", b"ok", None)
    assert seen == [encoded]
    assert mod.daily_agent.Agent(SITE)._path(SITE + "/jobs/type/%D7%91") == "/jobs/type/ב"

@pytest.mark.parametrize("destination", [
    "//other.test/next", "https://site.test:8443/next", "http://site.test/next",
    "ftp://site.test/next", "/%61dmin/settings", "/jobs/%2e%2e/login", "/static/style.css",
])
def test_crawler_blocks_disallowed_redirect_hops(mod, crawler_http, destination):
    seen, responses = crawler_http
    responses[SITE + "/health"] = (302, "/checks/start")
    responses[SITE + "/checks/start"] = (307, destination)
    status, _, body, error, _ = mod.daily_agent.Agent(SITE).get("/health")
    assert (status, body, error is not None) == (307, b"", True)
    assert seen == [SITE + "/health", SITE + "/checks/start"]

def test_crawler_follows_relative_redirects_within_origin(mod, crawler_http):
    seen, responses = crawler_http
    responses[SITE + "/jobs/start"] = (301, "current?sort=new")
    responses[SITE + "/jobs/current?sort=new"] = (200, None)
    assert mod.daily_agent.http_fetch(SITE + "/jobs/start") == (200, "text/html", b"ok", None)
    assert seen == [SITE + "/jobs/start", SITE + "/jobs/current?sort=new"]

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
