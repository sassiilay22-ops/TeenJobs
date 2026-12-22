"""בדיקה אוטומטית של משרות דרך Experiential Labs: סימונים בדף הניהול, ובלי מפתח הכול עובד כרגיל."""
import io, json
from conftest import A


class _Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


def _fake(monkeypatch, answer, seen):
    def fake_open(req, timeout=None):
        seen.append(req)
        return _Resp(json.dumps({"choices": [{"message": {"role": "assistant", "content": answer}}]}).encode())
    monkeypatch.setattr(A.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(A, "EXPLABS_API_KEY", "test-key")
    monkeypatch.setattr(A, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(A, "AI_ON", True)


def test_flags_saved_and_shown_in_admin(monkeypatch, client, make):
    seen = []
    _fake(monkeypatch, '{"verdict":"approve","risk":20,"flags":["school_hours","bogus"],"reasons":["מתחיל ב-9 בבוקר בימי חול"]}', seen)
    e, uid = make.employer(business="קפה בדיקת AI")
    jid = make.job(uid, title="מלצרות בבוקר", approved=0)
    A.ex("UPDATE jobs SET phone=?, address=? WHERE id=?", ("+972501112233", "הרצל 12", jid))
    assert A._ai_job(jid) == "review"                 # סימון = לא מתפרסם לבד, גם כשהתשובה approve
    j = A.q("SELECT approved, ai_flags, ai_verdict FROM jobs WHERE id=?", (jid,), True)
    assert j["approved"] == 0 and j["ai_flags"] == "school_hours" and j["ai_verdict"] == "review"
    req = seen[0]
    assert req.full_url == "https://api.experientiallabs.ai/v1/chat/completions"
    assert req.get_header("Authorization") == "Bearer test-key"
    body = json.loads(req.data)
    assert body["model"] == A.EXPLABS_MODEL and "uncensor" not in body["model"].lower()
    sent = json.dumps(body, ensure_ascii=False)
    assert e not in sent and "501112233" not in sent and "הרצל 12" not in sent   # פרטי הקשר של המעסיק לא נשלחים
    assert str(A.MIN_WAGE) in sent                    # טבלת שכר המינימום נשלחת לבדיקה
    admin = client().login(make.user(), admin=True)
    assert "⚠ שעות לימודים" in admin.get("/admin").get_data(as_text=True)
    assert "⚠ שעות לימודים" in admin.get(f"/admin/job/{jid}").get_data(as_text=True)


def test_contact_in_description_flagged_without_ai(make):
    assert A.contact_in("תתקשרו אליי 050-123-4567") and A.contact_in("כתבו ל-dana@example.com")
    assert A.contact_in("", "שלחו וואטסאפ") and not A.contact_in("הגשה ללקוחות בבית קפה, 4 שעות במשמרת")


def test_no_key_posting_unchanged(monkeypatch, make):
    monkeypatch.setattr(A, "EXPLABS_API_KEY", ""); monkeypatch.setattr(A, "ANTHROPIC_API_KEY", ""); monkeypatch.setattr(A, "AI_ON", False)
    def boom(*a, **k): raise AssertionError("אין לפנות לשירות בלי מפתח")
    monkeypatch.setattr(A.urllib.request, "urlopen", boom)
    _, uid = make.employer(business="קפה בלי מפתח")
    jid = make.job(uid, approved=0)
    assert A._ai_job(jid) is None
    j = A.q("SELECT approved, ai_flags FROM jobs WHERE id=?", (jid,), True)
    assert j["approved"] == 0 and not j["ai_flags"]


def test_service_error_means_no_flag(monkeypatch, make):
    _fake(monkeypatch, "", [])
    def fail(*a, **k): raise A.urllib.error.URLError("down")
    monkeypatch.setattr(A.urllib.request, "urlopen", fail)
    _, uid = make.employer(business="קפה שירות נפל")
    jid = make.job(uid, approved=0)
    assert A._ai_job(jid) is None
    assert not A.q("SELECT ai_flags FROM jobs WHERE id=?", (jid,), True)["ai_flags"]


def test_clean_job_from_verified_employer_still_publishes(monkeypatch, make):
    _fake(monkeypatch, 'בסדר: {"verdict":"approve","risk":5,"flags":[],"reasons":["תקין"]}', [])
    _, uid = make.employer(business="קפה תקין", verified=1)
    jid = make.job(uid, approved=0)
    assert A._ai_job(jid) == "published"
    assert A.q("SELECT approved FROM jobs WHERE id=?", (jid,), True)["approved"] == 1
