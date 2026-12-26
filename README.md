# TeenJobs – משרות לבני נוער

Flask + PostgreSQL (Supabase) + Brevo למיילים. רץ ב-Render.

## הגדרות ב-Render
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --workers 2 --threads 4 --timeout 60`
- **Health Check Path:** `/health`

## משתני סביבה (Environment Variables)
| שם | תיאור |
|---|---|
| `DATABASE_URL` | כתובת החיבור ל-PostgreSQL (מ-Supabase) |
| `SECRET_KEY` | מחרוזת אקראית של 50 תווים. מי שיודע אותה יכול להתחזות לכל משתמש, והחלפה שלה מנתקת את כולם |
| `ADMIN_CODE` | קוד כניסה ל-`/admin`, לפחות 12 תווים. החלפה שלו מנתקת את כל מי שנכנס עם הקוד הקודם |
| `BREVO_API_KEY` | מפתח של Brevo לשליחת מיילים |
| `EMAIL_FROM` | כתובת השולח, כפי שאומתה ב-Brevo |
| `OWNER_EMAIL` | כתובת המנהל. בכניסה עם הכתובת הזו תמיד נשלח קוד למייל |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | (לא חובה) כניסה עם Google |
| `MAINTENANCE` | `1` = "האתר בשיפוץ" (ברירת המחדל באתר החי), `0` = האתר פתוח |
| `LOGIN_CODE` | (לא חובה) `1` = כל כניסה דורשת קוד במייל |
| `CACHE_TTL` | (לא חובה) כמה שניות דף ציבורי נחשב טרי בזיכרון. ברירת מחדל 60 |

<!-- coderabbit-ai-generated:v1 -->

### כתובת לקישורים במייל

הגדירו `PUBLIC_URL` לכתובת HTTPS של האתר, למשל `https://jobs.example.org` (ללא נתיב, פרטי התחברות, פרמטרים או מקטע). אם המשתנה ריק, היישום משתמש בשם המארח שמספק Render (`RENDER_EXTERNAL_HOSTNAME`). ללא כתובת תקינה, היישום לא שולח מיילים עם קישורים חתומים.

אסור לשים סודות בקוד או ב-GitHub, רק במשתני הסביבה.

## הקבצים
- `app.py` – האתר (נתיבים ותבניות). `design.css` ו-`site.js` – העיצוב והקוד של הדפדפן, נשלחים פעם אחת ונשמרים אצל הגולש.
- `daily_agent.py` – בדיקה יומית של האתר. `tests/` – בדיקות אוטומטיות.

## הרצה מקומית
`pip install -r requirements.txt && python app.py` (משתמש ב-SQLite, וקודי האימות מודפסים בטרמינל).

## בדיקות אוטומטיות
`pip install pytest && pytest -q tests`. הבדיקות רצות על מסד זמני ולא נוגעות במסד האמיתי.
ב-GitHub הן רצות לבד בכל Push (לשונית Actions). ✓ ירוק = הכל תקין, ✗ אדום = משהו נשבר, ואז לא להעלות לאתר עד שמתקנים.
