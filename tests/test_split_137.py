"""13.7: חלונית פרטי משרה ליד הרשימה בדף החיפוש (/job/<id>/peek)."""
from conftest import A


def test_peek_fragment(client, make):
    _, uid = make.employer(); jid = make.job(uid, title="קופאי/ת לבדיקת חלונית")
    r = client().get(f"/job/{jid}/peek")
    b = r.get_data(as_text=True)
    assert r.status_code == 200 and "noindex" in r.headers.get("X-Robots-Tag", "")
    assert "קופאי/ת לבדיקת חלונית" in b and 'class="pv"' in b and "<html" not in b
    assert f'href="/job/{jid}"' in b and f"/login?next=/job/{jid}" in b   # לא מחובר: הגשה עוברת דרך התחברות
    assert client().get("/job/999999/peek").status_code == 404


def test_jobs_page_has_split_shell(client, make):
    _, uid = make.employer(); make.job(uid)
    b = client().get("/jobs").get_data(as_text=True)
    assert 'id="jpv"' in b and 'id="jl"' in b and "/peek" in b
