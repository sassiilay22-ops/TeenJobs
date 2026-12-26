"""הסוכן היומי: סורק את האתר בחינם (בלי Claude), שומר דוח, מציג אותו למנהל ושולח מייל רק על בעיה חמורה."""
import io
from email.message import Message
from urllib.response import addinfourl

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
    def fake_open(self, req): seen.append(req.full_url); raise OSError("stop")
    monkeypatch.setattr(mod.daily_agent.urllib.request.HTTPSHandler, "https_open", fake_open)
    monkeypatch.setattr(mod.daily_agent.urllib.request, "getproxies", lambda: {})
    st, _, _, err, _ = mod.daily_agent.Agent(SITE).get("/jobs/type/בייביסיטר")
    assert st == 0 and err == "stop" and seen[0].isascii() and "%D7%91" in seen[0]
    assert mod.daily_agent.Agent(SITE)._path(SITE + "/jobs/type/%D7%91") == "/jobs/type/ב"

@pytest.mark.parametrize("target", ["/done", "https://site.test:443/done", "https://other.test/done",
                                   "http://site.test/done", "https://site.test:444/done"])
def test_crawler_checks_every_redirect(mod, monkeypatch, target):
    seen = []
    allowed = target in ("/done", "https://site.test:443/done")

    def fake_open(self, req):
        seen.append(req.full_url)
        headers = Message()
        status = 200 if req.selector == "/done" else 302
        if status == 302:
            headers["Location"] = "/next" if req.selector == "/start" else target
        response = addinfourl(io.BytesIO(b""), headers, req.full_url, status)
        response.msg = "OK" if status == 200 else "Found"
        return response

    request = mod.daily_agent.urllib.request
    monkeypatch.setattr(request, "getproxies", lambda: {})
    monkeypatch.setattr(request.HTTPSHandler, "https_open", fake_open)
    monkeypatch.setattr(request.HTTPHandler, "http_open", fake_open)
    status, _, _, err, _ = mod.daily_agent.Agent(SITE).get("/start")
    assert seen[:2] == [SITE + "/start", SITE + "/next"]
    if allowed:
        assert status == 200 and err is None and len(seen) == 3
    else:
        assert status == 302 and "Cross-origin redirect blocked" in err
        assert len(seen) == 2

def test_run_button_is_admin_only(client, make, mod, monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "PUBLIC_URL", "")
    monkeypatch.setattr(mod, "run_agent", lambda base, *a, **k: calls.append(base) or True)
    admin = client().login("", admin=True)
    admin.post("/admin", {"act": "agent_run"})
    assert not calls
    monkeypatch.setattr(mod, "PUBLIC_URL", SITE)
    biz, _ = make.employer()
    client().login(biz, "employer").post("/admin", {"act": "agent_run"})
    assert not calls
    admin.post("/admin", {"act": "agent_run"})
    assert calls == [SITE]

def test_health_runs_agent_once_a_day_only_live(client, mod, monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "PUBLIC_URL", SITE + "/")
    monkeypatch.setattr(mod, "run_agent", lambda base, *a, **k: calls.append(base) or True)
    mod.put_setting("agent_last", "0")
    assert client().get("/health").get_data(as_text=True) == "ok" and not calls      # לא באתר החי – לא רץ
    monkeypatch.setattr(mod, "PROD", True); monkeypatch.setattr(mod, "warm", lambda: None); mod._TICK = 0
    client().get("/health", headers={"X-Forwarded-Host": "other.test", "X-Forwarded-Proto": "http"})
    mod._TICK = 0; client().get("/health")
    assert calls == [SITE]                                                            # פעם אחת ב-24 שעות


@pytest.mark.parametrize("base", ["", "https://site.test/path", "https://site.test:bad", "https://user@site.test"])
def test_health_skips_crawler_without_valid_config(client, mod, monkeypatch, base):
    calls = []
    monkeypatch.setattr(mod, "PUBLIC_URL", base)
    monkeypatch.setattr(mod, "PROD", True)
    monkeypatch.setattr(mod, "_TICK", 0)
    monkeypatch.setattr(mod, "_HOSTS", ["fallback.test"])
    monkeypatch.setattr(mod, "warm", lambda: None)
    monkeypatch.setattr(mod, "run_agent", lambda origin: calls.append(origin))
    mod.put_setting("agent_last", "0")
    assert client().get("/health", headers={"Host": "request.test"}).get_data(as_text=True) == "ok"
    assert not calls and mod.get_setting("agent_last") == "0"
