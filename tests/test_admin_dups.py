"""משרות כפולות: לוח הניהול מסמן עותק של אותה משרה מאותו עסק, כדי שיהיה קל למחוק אותו."""
from conftest import A


def test_duplicate_job_flagged_in_admin(client, make):
    _, uid = make.employer(business="לייזר טאג בדיקה")
    first = make.job(uid, title="מדריך/ה בלייזר טאג", city="חיפה")
    copy = make.job(uid, title="  מדריך/ה   בלייזר טאג ", city="חיפה")      # אותה משרה, עם רווחים שונים
    other_city = make.job(uid, title="מדריך/ה בלייזר טאג", city="תל אביב")   # עיר אחרת = לא כפולה
    d = A.job_dups()
    assert d.get(copy) == first and first not in d and other_city not in d
    b = client().login(make.user(), admin=True).get("/admin").get_data(as_text=True)
    assert f'כפולה של <a href="/admin/job/{first}">' in b and "משרות כפולות" in b


def test_other_employer_same_title_not_duplicate(make):
    _, u1 = make.employer(business="קפה א"); _, u2 = make.employer(business="קפה ב")
    a = make.job(u1, title="ברמן/ית במשמרת ערב", city="חיפה"); b = make.job(u2, title="ברמן/ית במשמרת ערב", city="חיפה")
    d = A.job_dups()
    assert a not in d and b not in d
