"""הגדרות משותפות לבדיקות: האתר רץ על מסד SQLite זמני, בלי מיילים אמיתיים, בלי PayPal ובלי Claude.
אף בדיקה לא נוגעת במסד הנתונים האמיתי (Neon)."""
import os, sys, tempfile, pytest

for k in ("DATABASE_URL", "BREVO_API_KEY", "RESEND_API_KEY", "PAYPAL_CLIENT_ID", "PAYPAL_SECRET", "ANTHROPIC_API_KEY", "RENDER", "PRODUCTION"):
    os.environ.pop(k, None)
_tmp = tempfile.mkdtemp()
os.environ["SQLITE_PATH"] = os.path.join(_tmp, "test.db")
os.environ["LOGIN_CODE"] = "1"      # רוב הבדיקות בודקות גם את הקוד במייל
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as A  # noqa: E402

SENT = []
A.send_mail = lambda to, subj, body: SENT.append((to, subj, body)) or True
A.mail_async = lambda to, subj, body, keep=True: SENT.append((to, subj, body))
A.mail_many = lambda msgs: SENT.extend(msgs)

@A.app.route("/_test/boom")
def _boom():          # נתיב שנשבר בכוונה, כדי לבדוק שהמנהל מקבל מייל על תקלה
    raise RuntimeError("בדיקה")

A.app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
_ctx = A.app.app_context(); _ctx.push()

@pytest.fixture
def mod(): return A

@pytest.fixture
def sent():
    SENT.clear(); return SENT

class Client:
    """לקוח בדיקה שמכניס את אסימון ה-CSRF לכל טופס."""
    def __init__(self, ip="10.0.0.1"):
        self.c = A.app.test_client(); self.ip = ip
        with self.c.session_transaction() as s: s["t"] = "tok"
    def get(self, url, **kw): return self.c.get(url, environ_base={"REMOTE_ADDR": self.ip}, **kw)
    def post(self, url, data=None, **kw): return self.c.post(url, data={"_t": "tok", **(data or {})}, environ_base={"REMOTE_ADDR": self.ip}, **kw)
    def login(self, email, mode=None, admin=False):
        row = A.q("SELECT id FROM users WHERE email=?", (email,), True)
        with self.c.session_transaction() as s:
            s["t"] = "tok"
            if row: s["uid"] = row["id"]
            if mode: s["mode"] = mode
            if admin: s["admin"] = True
        return self
    def lang(self, l): self.get("/lang/" + l); return self

@pytest.fixture
def client(): return Client

def born(age):
    """תאריך לידה של מי שהגיל שלו עכשיו age (יום ההולדת היה לפני כחודשיים)."""
    return A.il_day(A.time.time() - (age * 365.25 + 60) * 86400) if age else None

_n = [0]
def uniq(prefix="u"):
    _n[0] += 1; return f"{prefix}{_n[0]}@t.test"

@pytest.fixture
def make():
    """יוצר משתמשים, מעסיקים ומשרות ישירות במסד הזמני."""
    class M:
        @staticmethod
        def user(name="נועה", age=16, city="חיפה", email=None):
            e = email or uniq("teen")
            A.ex("INSERT INTO users(email,pw,name,age,born,city) VALUES(?,?,?,?,?,?)", (e, A.generate_password_hash("kelev-gesher-7"), name, age, born(age), city)); return e
        @staticmethod
        def employer(business="הקפה של דנה", verified=1, email=None):
            e = M.user(name="דנה", age=None, email=email or uniq("biz"))
            uid = A.q("SELECT id FROM users WHERE email=?", (e,), True)["id"]
            A.ex("INSERT INTO employers(user_id,business,city,verified,paid) VALUES(?,?,?,?,1)", (uid, business, "חיפה", verified)); return e, uid
        @staticmethod
        def job(uid, title="מלצרות בבית קפה", city="חיפה", jtype=None, min_age=16, approved=1):
            A.ex("INSERT INTO jobs(employer_id,title,city,jtype,wage,min_age,start_h,end_h,days,duration,no_exp,weekend,description,requirements,approved,active)"
                 " VALUES(?,?,?,?,40,?,9,15,'ה',?,1,0,'הגשה ללקוחות בבית קפה שכונתי ונעים','',?,1)", (uid, title, city, jtype or A.TYPES[5], min_age, A.DURS[0], approved))
            return A.q("SELECT id FROM jobs ORDER BY id DESC LIMIT 1", (), True)["id"]
    return M
