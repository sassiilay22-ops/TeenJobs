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
| `TRUSTED_PROXY_PEERS` | Optional comma-separated IPs or CIDRs of trusted immediate proxies. Empty by default. |

אסור לשים סודות בקוד או ב-GitHub – רק במשתני הסביבה.

Before deploying behind a proxy, verify the immediate peer addresses and that the proxy sets the rightmost `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` values itself, removing client values for headers it does not set. Allowlist only those proxy peers and restrict backend access to them. Without this setting, the app ignores these headers: clients behind a shared peer can share IP limits, and forwarded scheme and host no longer determine generated URLs. Set `PUBLIC_URL` to the canonical HTTPS origin for external links.

## הרצה מקומית לבדיקה
`pip install -r requirements.txt && python app.py` (משתמש ב-SQLite, וקודי האימות מודפסים בטרמינל).


## בדיקות אוטומטיות
`pip install pytest && pytest -q tests` – בודק דפים, חוק עבודת הנוער, הרשמה, הגבלות קצב, פרסום ואישור משרות, הגשות, התראות ותקלות. הבדיקות רצות על מסד זמני ולא נוגעות במסד האמיתי.
ב-GitHub הן רצות לבד בכל Push (לשונית Actions). ✓ ירוק = הכל תקין, ✗ אדום = משהו נשבר, ואז לא להעלות לאתר עד שמתקנים.
