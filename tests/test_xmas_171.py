"""17.1: קישוטי כריסמס. נדלקים ונכבים לבד לפי התאריך."""
import pytest

@pytest.mark.parametrize("day,on", [("2026-11-30", False), ("2026-12-01", True), ("2026-12-26", True), ("2027-01-06", True), ("2027-01-07", False), ("2027-07-01", False)])
def test_dates(client, mod, monkeypatch, day, on):
    monkeypatch.setattr(mod, "il_day", lambda t=None: day)
    home, jobs = client().get("/").get_data(as_text=True), client().get("/jobs").get_data(as_text=True)
    assert ("xmas.js" in home) is on and ("class=\"hat\"" in home) is on and ("חג מולד שמח" in home) is on
    assert "xmas.js" not in jobs and ("class=\"hat\"" in jobs) is on
    monkeypatch.setattr(mod, "MAINTENANCE", True)
    r = client().get("/").get_data(as_text=True)
    assert "האתר בשיפוץ" in r and ("xmas.js" in r) is on and ("class=\"xt\"" in r) is on

def test_file_open_in_maintenance(client, mod, monkeypatch):
    monkeypatch.setattr(mod, "MAINTENANCE", True)
    r = client().get("/static/xmas.js?v=1")
    assert r.status_code == 200 and "X-Maintenance" not in r.headers
