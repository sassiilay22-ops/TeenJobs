"""Publication requires a current review of the saved job and employer."""
import pytest

from test_employer_types import _biz, _job


@pytest.mark.parametrize(("change", "approved", "verdict", "live"), [
    ("none", 1, "approve", True),
    ("unverified", 0, "approve", False),
    ("edit", -1, "reject", False),
    ("hide", 0, None, False),
    ("reject", -1, None, False),
    ("report", 0, None, False),
    ("pause", 0, None, False),
    ("identity", 0, None, False),
    ("verification", 0, None, False),
])
def test_job_review_publication(mod, make, client, monkeypatch, change, approved, verdict, live):
    email, uid = make.employer(verified=int(change != "unverified"))
    jid = make.job(uid, approved=0)
    employer = client(ip="10.88.1.1").login(email, "employer")
    admin = client(ip="10.88.1.2").login(make.user(), admin=True)
    path = f"/employer/job/{jid}"
    monkeypatch.setattr(mod, "AI_AUTO_APPROVE", True)
    monkeypatch.setattr(mod, "verify_async", lambda uid: None)
    monkeypatch.setattr(mod, "REPORT_LIMIT", 1)
    publications = []
    job_live = mod.job_live

    def record_publication(jid, *args):
        publications.append(jid)
        job_live(jid, *args)

    def moderate(action, target):
        assert admin.post("/admin", {"act": action, "id": str(target)}).status_code == 302

    def review(kind, content):
        if "עורך מחדש בבית קפה" in content:
            return "reject", 90, "Revision needs changes", {}
        if change == "edit":
            assert employer.post(path, _job(mod, title="עורך מחדש בבית קפה")).status_code == 302
        elif change in ("hide", "reject"):
            moderate(change, jid)
        elif change == "report":
            reporter = client(ip="10.88.1.3").login(make.user(), "teen")
            assert reporter.post(f"/report/{jid}", {"reason": "Requires a review"}).status_code == 302
        elif change == "pause":
            assert employer.post(path + "/toggle").status_code == 302
        elif change == "identity":
            assert employer.post("/employer", _biz(business="בית הקפה החדש")).status_code == 302
            assert mod.q("SELECT verified FROM employers WHERE user_id=?", (uid,), True)["verified"] == 0
        elif change == "verification":
            moderate("unverify", uid)
            moderate("verify", uid)
        return "approve", 10, "Reviewed", {}

    monkeypatch.setattr(mod, "ai_review", review)
    monkeypatch.setattr(mod, "job_live", record_publication)
    assert employer.post(path, _job(mod)).status_code == 302
    row = mod.q("SELECT approved, ai_verdict, renewed FROM jobs WHERE id=?", (jid,), True)
    assert (row["approved"], row["ai_verdict"]) == (approved, verdict)
    assert publications == ([jid] if live else [])
    assert (row["renewed"] is not None) == live
    assert bool(mod.q(mod.JOB_SQL + "AND j.id=?", (jid,), True)) == live
