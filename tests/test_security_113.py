"""בדיקות לחיזוק האבטחה של גרסה 11.3."""
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest


@pytest.mark.parametrize("key", [None, "", "   "])
def test_startup_requires_secret_key(key, tmp_path):
    db = tmp_path / "startup.db"
    env = dict(os.environ, SQLITE_PATH=str(db), DATABASE_URL="")
    if key is None:
        env.pop("SECRET_KEY", None)
    else:
        env["SECRET_KEY"] = key
    result = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=Path(__file__).resolve().parents[1],
        env=env, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode != 0
    assert "RuntimeError: Set SECRET_KEY" in result.stderr
    assert not db.exists()


def _csp(r): return r.headers["Content-Security-Policy"]


def test_every_inline_script_has_this_pages_nonce(client):
    r = client().get("/")
    n = re.search(r"'nonce-([^']+)'", _csp(r)).group(1)
    page = r.get_data(as_text=True)
    tags = re.findall(r"<script(?![^>]*application/ld\+json)[^>]*>", page)
    assert tags and all(f'nonce="{n}"' in t for t in tags)


def test_nonce_changes_every_request(client):
    c = client()
    a = re.search(r"'nonce-([^']+)'", _csp(c.get("/"))).group(1)
    b = re.search(r"'nonce-([^']+)'", _csp(c.get("/"))).group(1)
    assert a != b


def test_no_inline_event_handlers_in_any_template(mod):
    for name, src in mod.T_all.items():
        assert not re.search(r"\son(click|submit|change|input|error|load)=\"", src), name


def test_csp_blocks_plugins_and_base_hijack(client):
    csp = _csp(client().get("/jobs"))
    for part in ("object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'"):
        assert part in csp


def test_injected_script_in_job_text_gets_no_nonce(client, make):
    _, uid = make.employer()
    jid = make.job(uid, title='<script>alert(1)</script>')
    page = client().get(f"/job/{jid}").get_data(as_text=True)
    assert "&lt;script&gt;alert(1)" in page and "<script nonce" not in page.split("&lt;script&gt;alert(1)")[0][-40:]


def test_reset_links_ignore_forged_host(mod, monkeypatch):
    monkeypatch.setattr(mod, "PROD", True)
    monkeypatch.setattr(mod, "PUBLIC_URL", "")
    monkeypatch.setattr(mod, "_HOSTS", ["teenjobs.example"])
    with mod.app.test_request_context("/forgot", base_url="https://evil.example"):
        assert mod.site() == "https://teenjobs.example"
    with mod.app.test_request_context("/forgot", base_url="https://teenjobs.example"):
        assert mod.site() == "https://teenjobs.example"


def test_short_admin_code_is_refused(mod, client, monkeypatch):
    monkeypatch.setattr(mod, "ADMIN_CODE", "1234")
    c = client(ip="10.77.0.1")
    c.post("/admin", {"code": "1234"})
    with c.c.session_transaction() as s: assert not s.get("admin")


def test_long_admin_code_works_and_alerts(mod, client, sent, monkeypatch):
    monkeypatch.setattr(mod, "ADMIN_CODE", "a-long-admin-code-123")
    c = client(ip="10.77.0.2")
    c.post("/admin", {"code": "a-long-admin-code-123"})
    with c.c.session_transaction() as s: assert s.get("admin")
    assert any("כניסה ללוח הניהול" in m[1] for m in sent)


def test_security_txt(client):
    r = client().get("/.well-known/security.txt")
    assert r.status_code == 200 and "Contact:" in r.get_data(as_text=True) and "Expires:" in r.get_data(as_text=True)


def test_extra_headers(client):
    h = client().get("/").headers
    assert h["X-Frame-Options"] == "SAMEORIGIN" and h["Cross-Origin-Opener-Policy"] == "same-origin-allow-popups"
