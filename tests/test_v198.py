"""19.8: שמות אמיתיים לא נחסמים כהקלדה אקראית, והמסנן לא משתנה כשמוסיפים טקסט לאתר."""
NAMES = """דניאל נועם איתי אורי יונתן עומר אריאל איתן דוד יוסף משה אברהם יעקב יצחק שמואל לביא רועי גיא עידו עידן אלון אילון אביב ניתאי הראל רפאל מיכאל גבריאל עמית תומר ליאור ליאם אדם בן יהונתן עילאי אביגיל תמר נועה מאיה שירה טליה איילה שרה רחל לאה אסתר מיכל רוני עדי הילה יובל שקד ליה אלה אמה עלמה ארבל הדר מוחמד אחמד עלי חוסיין מחמוד עומאר אמיר סאלח ח'אלד פאטמה מרים נור לין יאסמין סלמא רים אולגה ולדימיר דימיטרי סבטלנה אלכסנדר יבגני ארטיום אנסטסיה ויקטוריה קסניה מקסים איליה אדיסו טספאיה אביטל אופיר אופק בר גל דור הלל זיו חן טל יאיר יהלי כפיר ליהי מעיין נבו סהר עומרי פלג צליל קורל רותם שגיא תהילה בנימין ג'ני ז'קלין צ'רלי פרידה פנינה צביקה אפרת ציפורה חגית אלחנן אוהד אלמוג נתנאל אסנת גלעד מתנאל עמיחי שניאור מנחם מענדל חיה מושקא Daniel Noa Itay Yossi Mohammed Fatima Dmitry Svetlana Aleksandr Ksenia Shlomo Yitzhak Tzvi Hadas Ofir Yarden Jacqueline Zvi"""

def test_real_names_are_accepted(mod): assert not [n for n in NAMES.split() if not mod.name_ok(n)] and mod.name_ok("נועה בן-דוד") and mod.name_ok("אחמד אבו סלאח")
def test_business_words_are_accepted(mod):
    for w in "גלעד יבגני שניצלייה פלאפל אחמד חומוס מאפייה גוטלייב שוורצמן ויצמן קיבוץ סלמא טאבון רוגלך עידן".split(): assert not mod.junk(w), w
def test_random_typing_is_still_blocked(mod):
    for w in "אאאא שדגכע גכעידשג דגכדגכ asdfgh qwerty sdfsdf xzxcvb hjkhjk בהנמצ לךחלי lkjhgf zxcvbn".split(): assert mod.junk(w) and not mod.name_ok(w), w
def test_adding_text_does_not_move_the_filter(mod, monkeypatch):
    lm = mod._lm(); big = {"known": set()}
    for k in ("he", "en"): c, n = lm[k]; big[k] = ({x: v * 3 for x, v in c.items()}, n * 3)
    ws = [w for w in NAMES.split() + ["זסבה", "abcdefg", "דכגשק"] if w.isalpha()]; monkeypatch.setitem(lm, "known", set()); a = [mod._unlikely(w) for w in ws]; monkeypatch.setattr(mod, "_lm", lambda: big); assert a == [mod._unlikely(w) for w in ws]
