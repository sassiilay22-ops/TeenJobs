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
| `SECRET_KEY` | מחרוזת אקראית ארוכה (למשל 40+ תווים) |
| `ADMIN_CODE` | קוד כניסה לדף הניהול `/admin` |
| `RESEND_API_KEY` | מפתח API מ-Resend לשליחת קודי אימות |
| `EMAIL_FROM` | למשל `TeenJob <noreply@your-domain.co.il>` (דורש דומיין מאומת ב-Resend) |
| `BRAND` | (לא חובה) שם האתר |

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:de157b82f8c8f33a0186a236527789aa323d1fd28190d9c64f53c5ee5b705e15 -->

אסור לשים סודות בקוד או ב-GitHub – רק במשתני הסביבה.

לאיפוס סיסמה הגדירו את `PUBLIC_URL` לכתובת HTTPS של האתר, ללא נתיב, פרטי התחברות, שאילתה או מקטע. אם לא הוגדרה, נעשה שימוש ב-`RENDER_EXTERNAL_URL` של Render. ללא כתובת תקינה לא יישלחו קישורי איפוס.

<!-- /coderabbit-ai-generated:v1 -->

## הרצה מקומית לבדיקה
`pip install -r requirements.txt && python app.py` (משתמש ב-SQLite, וקודי האימות מודפסים בטרמינל).


## בדיקות אוטומטיות
`pip install pytest && pytest -q tests` – בודק דפים, חוק עבודת הנוער, הרשמה, הגבלות קצב, פרסום ואישור משרות, הגשות, התראות ותקלות. הבדיקות רצות על מסד זמני ולא נוגעות במסד האמיתי.
ב-GitHub הן רצות לבד בכל Push (לשונית Actions). ✓ ירוק = הכל תקין, ✗ אדום = משהו נשבר, ואז לא להעלות לאתר עד שמתקנים.
