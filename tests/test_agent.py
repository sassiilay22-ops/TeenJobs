"""הסוכן היומי: סורק את האתר בחינם (בלי Claude), שומר דוח, מציג אותו למנהל ושולח מייל רק על בעיה חמורה."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Thread
from unittest.mock import Mock

import pytest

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
    opener = Mock(open=fake_open)
    monkeypatch.setattr(mod.daily_agent.urllib.request, "build_opener", lambda *a: opener)
    st, _, _, err = mod.daily_agent._http_fetch(SITE + "/jobs/type/בייביסיטר")
    assert st == 0 and err == "stop" and seen[0].isascii() and "%D7%91" in seen[0]
    assert mod.daily_agent.Agent(SITE)._path(SITE + "/jobs/type/%D7%91") == "/jobs/type/ב"

def test_fetch_closes_redirect_without_reading_it(mod, monkeypatch):
    from contextlib import closing

    redirect = Mock(status=302, headers={"Location": "/final"})
    final = Mock(status=200, headers={"Content-Type": "text/html"})
    final.read.return_value = b"page"

    def open_page(req, timeout):
        if req.full_url == SITE + "/":
            return closing(redirect)
        assert req.full_url == SITE + "/final"
        redirect.close.assert_called_once()
        return closing(final)

    agent = mod.daily_agent
    monkeypatch.setattr(agent.urllib.request, "build_opener", lambda *a: Mock(open=open_page))
    assert agent._http_fetch(SITE + "/") == (200, "text/html", b"page", None)
    redirect.read.assert_not_called()
    final.read.assert_called_once_with(1_500_000)
    final.close.assert_called_once()


@pytest.fixture
def fetch_server(monkeypatch):
    release = Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                self.send_response(302)
                self.send_header("Location", "/final")
                self.end_headers()
            elif self.path == "/waiting":
                release.wait(5)  # Simulate a service that stalls before sending headers.
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(b"hello\nworld")

    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            release.set()
            server.shutdown()
            thread.join()


def test_fetch_follows_relative_redirect_in_child(mod, fetch_server):
    assert mod.daily_agent.http_fetch(fetch_server + "/") == (
        200, "text/plain", b"hello\nworld", None
    )


def test_fetch_deadline_includes_response_headers(mod, fetch_server, monkeypatch):
    monkeypatch.setattr(mod.daily_agent, "TIMEOUT", 0.5)
    assert mod.daily_agent.http_fetch(fetch_server + "/waiting") == (
        0, "", b"", "Fetch deadline exceeded"
    )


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
