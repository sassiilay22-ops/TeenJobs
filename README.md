# TeenJob – פלטפורמת עבודה לבני נוער

Flask + PostgreSQL (Neon) + Resend. מיועד להרצה ב-Render.

## הגדרות ב-Render
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --workers 2 --threads 4 --timeout 60`
- **Health Check Path:** `/health`

## משתני סביבה (Environment Variables)
| שם | תיאור |
|---|---|
| `DATABASE_URL` | כתובת החיבור ל-PostgreSQL (מ-Neon) |
| `SECRET_KEY` | חובה בכל סביבה. מפתח אקראי עצמאי, זהה בכל התהליכים של אותה סביבה. מתקינים אותו לפני הפעלת האתר. |
| `ADMIN_CODE` | קוד כניסה לדף הניהול `/admin` |
| `RESEND_API_KEY` | מפתח API מ-Resend לשליחת קודי אימות |
| `EMAIL_FROM` | למשל `TeenJob <noreply@your-domain.co.il>` (דורש דומיין מאומת ב-Resend) |
| `BRAND` | (לא חובה) שם האתר |

אסור לשים סודות בקוד או ב-GitHub – רק במשתני הסביבה.
אפשר ליצור מפתח עם `python -c 'import secrets; print(secrets.token_hex(32))'` ולשמור אותו כמשתנה סביבה. החלפת מפתח מנתקת משתמשים ומבטלת קישורים חתומים שנשלחו בעבר.

## הרצה מקומית לבדיקה
אחרי הגדרת `SECRET_KEY` בסביבה המקומית: `pip install -r requirements.txt && python app.py` (משתמש ב-SQLite, וקודי האימות מודפסים בטרמינל).


## בדיקות אוטומטיות
`pip install pytest && pytest -q tests` – בודק דפים, חוק עבודת הנוער, הרשמה, הגבלות קצב, פרסום ואישור משרות, הגשות, התראות ותקלות. הבדיקות רצות על מסד זמני ולא נוגעות במסד האמיתי.
ב-GitHub הן רצות לבד בכל Push (לשונית Actions). ✓ ירוק = הכל תקין, ✗ אדום = משהו נשבר, ואז לא להעלות לאתר עד שמתקנים.
