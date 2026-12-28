# -*- coding: utf-8 -*-
"""שחזור גיבוי שהורד מלוח הניהול, למסד נתונים חדש וריק.

    set DATABASE_URL=...        (הכתובת של המסד הריק; בלי זה נכתב קובץ SQLite מקומי)
    python restore_backup.py teenjobs-backup-2026-12-28.json.gz

הסקריפט לא נוגע במסד שכבר יש בו משתמשים. הסיסמאות לא נמצאות בגיבוי: אחרי השחזור כל אחד בוחר חדשה דרך "שכחתי סיסמה".
"""
import gzip, json, sys

def restore(path, m):
    with gzip.open(path, "rt", encoding="utf-8") as f: tables = json.load(f)["tables"]
    con = m.db(); cur = con.cursor(); pg = m.PG; ph = "%s" if pg else "?"
    cur.execute("SELECT COUNT(*) FROM users")
    row = cur.fetchone()
    if (list(row.values())[0] if isinstance(row, dict) else row[0]): raise SystemExit("במסד הזה כבר יש משתמשים. משחזרים רק למסד ריק.")
    order = [t for t, _, _ in m.MERGE_ORDER if t in tables]; order += [t for t in tables if t not in order]
    done = {}
    if pg: con.autocommit = False      # הכול או כלום
    try:
        cur.execute("DELETE FROM settings")
        for t in order:
            for r in tables[t]:
                cols = list(r)
                cur.execute('INSERT INTO "%s"(%s) VALUES(%s)' % (t, ",".join('"%s"' % c for c in cols), ",".join([ph] * len(cols))), tuple(r[c] for c in cols))
            done[t] = len(tables[t])
            if pg and tables[t] and "id" in tables[t][0]:
                cur.execute("SELECT setval(pg_get_serial_sequence(%s,'id'), (SELECT MAX(id) FROM \"" + t + "\"))", ('"%s"' % t,))
        con.commit()
    except Exception:
        con.rollback(); raise
    return done

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    import app as m
    with m.app.app_context():
        for t, n in restore(sys.argv[1], m).items(): print(t, n)
