"""תנאי השימוש של TeenJobs, בעברית ובאנגלית (19.6).
זו טיוטה שנכתבה לפי החוק, ולא ייעוץ משפטי: לפני שפותחים את האתר עורך דין צריך לעבור עליה.
כששינוי חשוב נכנס לתנאים, מעדכנים את TERMS_DATE. כל המשתמשים הקיימים יתבקשו לאשר את הנוסח החדש."""

TERMS_DATE = "2026-12-30.2"
TERMS_SHOWN = ("30 בדצמבר 2026", "30 December 2026")

_SUP = '<a href="/support"><u>דף התמיכה</u></a>', '<a href="/support"><u>support page</u></a>'

SHORT = [
    ("TeenJobs הוא לוח משרות. אנחנו לא המעסיק.", "TeenJobs is a job board. We are not the employer."),
    ("מתחת לגיל 18 נרשמים רק אחרי שהורה יודע ומסכים.", "Under 18, you sign up only after a parent knows and agrees."),
    ("המעסיק אחראי לעמוד בחוק, גם אחרי שבדקנו את המשרה.", "The employer is responsible for following the law, even after we checked the job."),
    ("אסור לבקש כסף ממי שמחפש עבודה, ואסור להפלות.", "Asking job seekers for money is not allowed, and neither is discrimination."),
    ("אפשר לבטל עסקה ולבקש החזר בדף ביטול עסקה.", "You can cancel a purchase and ask for a refund on the cancellation page."),
]

# (עוגן, כותרת בעברית, כותרת באנגלית, [(עברית, אנגלית), ...])
TERMS = [
    ("about", "מה האתר עושה", "What the site does", [
        ("TeenJobs הוא לוח משרות לגילאי 14–21. מעסיקים מפרסמים משרות, ומי שמחפש עבודה בוחר לבד למי להגיש.",
         "TeenJobs is a job board for ages 14–21. Employers post jobs, and job seekers choose for themselves where to apply."),
        ("אנחנו לא המעסיק ולא צד להסכם העבודה. ההחלטה להגיש, לקבל לעבודה ולעבוד היא של המועמד ושל המעסיק בלבד.",
         "We are not the employer and not a party to the employment agreement. Applying, hiring and working are decisions made only by the candidate and the employer."),
        ("השימוש למי שמחפש עבודה הוא בחינם. אנחנו לא לוקחים כסף ממועמדים, ולא מקבלים אחוזים מהשכר.",
         "The site is free for job seekers. We never charge candidates and never take a cut of their pay."),
        ("מי שנרשם מסכים לתנאים האלה. מי שלא מסכים להם לא יכול להשתמש באתר.",
         "By signing up you agree to these terms. If you do not agree, you may not use the site."),
    ]),
    ("minors", "מתחת לגיל 18", "Under 18", [
        ("ההרשמה היא מגיל 14. מתחת לגיל 18 נרשמים רק אחרי שהורה או אפוטרופוס יודע על זה ומסכים לתנאים.",
         "You must be at least 14 to sign up. Under 18, you sign up only after a parent or guardian knows about it and agrees to these terms."),
        ("מתחת לגיל 16 צריך להוסיף לפרופיל אימייל של הורה לפני שמגישים מועמדות. אפשר להגיש רק אחרי שההורה מאשר בלחיצה במייל. ההורה יכול לבטל בכל רגע, ואז אי אפשר להגיש מועמדויות חדשות.",
         "Under 16, you must add a parent's email to your profile before you apply. You can apply only after the parent approves with one click in the email. The parent can cancel at any time, and then no new applications can be sent."),
        ("הורה יכול לבקש מאיתנו לראות את המידע של הילד או הילדה, לתקן אותו או לסגור את החשבון. פונים דרך %s, ואנחנו מוודאים שמדובר בהורה." % _SUP[0],
         "A parent can ask us to see or correct their child's information, or to close the account. Write to us on the %s, and we will verify that you are the parent." % _SUP[1]),
        ("לפני ראיון או עבודה מספרים להורה לאן הולכים, מי המעסיק ומתי חוזרים.",
         "Before an interview or a job, tell a parent where you are going, who the employer is and when you will be back."),
        ("צריך למסור תאריך לידה אמיתי. חשבון עם תאריך לא נכון עלול להיסגר.",
         "You must give your real date of birth. An account with a false date may be closed."),
    ]),
    ("employers", "מה המעסיק מתחייב", "What employers commit to", [
        ("המשרה אמיתית, הפרטים שלה נכונים, ומי שמפרסם אותה רשאי לעשות את זה בשם העסק.",
         "The job is real, its details are correct, and whoever posts it is authorized to do so for the business."),
        ("לעמוד בכל דיני העבודה, ובהם חוק עבודת הנוער: גיל, שעות, הפסקות, מנוחה שבועית, עבודות אסורות ושכר. האחריות הזו היא של המעסיק גם אחרי שהמשרה נבדקה ואושרה באתר.",
         "To follow all employment laws, including the youth employment law: age, hours, breaks, weekly rest, prohibited work and pay. This remains the employer's responsibility even after a job was checked and approved on the site."),
        ("לסדר לפני תחילת העבודה את מה שהחוק דורש, למשל אישור רפואי, עותק של תעודת זהות, הודעה בכתב על תנאי העבודה, תלוש שכר ודיווח לביטוח לאומי.",
         "To arrange what the law requires before work starts, such as a medical certificate, a copy of an ID card, written notice of employment terms, payslips and reporting to National Insurance."),
        ("לא להפלות מועמדים בגלל מין, נטייה מינית, הורות, גיל, גזע, דת, לאום, ארץ מוצא, מקום מגורים, השקפה, מוגבלות או כל סיבה אחרת שהחוק אוסר.",
         "Not to discriminate against candidates because of sex, sexual orientation, parenthood, age, race, religion, nationality, country of origin, place of residence, views, disability or any other reason the law forbids."),
        ("לא לבקש ממועמדים כסף, תמונות, פרטי בנק או צילום תעודת זהות לפני שסוכם על תחילת העבודה.",
         "Not to ask candidates for money, photos, bank details or a copy of their ID before the start of work has been agreed."),
        ("להשתמש בפרטים של מועמדים רק כדי לבחור עובד למשרה הזו, לא להעביר אותם לאחרים, ולמחוק אותם כשכבר לא צריך אותם.",
         "To use candidates' details only to choose someone for this job, not to pass them on, and to delete them when they are no longer needed."),
        ("מי שהחוק אוסר עליו לעבוד עם קטינים או להעסיק אותם לא רשאי להשתמש באתר כמעסיק.",
         "Anyone the law bars from working with or employing minors may not use the site as an employer."),
        ("מעסיק שהפר את ההתחייבויות האלה אחראי לנזק שנגרם בגלל זה, גם לנזק שנגרם לאתר.",
         "An employer who breaks these commitments is responsible for the damage this causes, including damage caused to the site."),
    ]),
    ("review", "מה אנחנו בודקים, ומה לא", "What we check, and what we do not", [
        ("לפני שמשרה עולה אנחנו בודקים את מה שהמעסיק כתב: גיל, שעות, שכר וסימני הונאה. חלק מהבדיקה אוטומטי.",
         "Before a job goes live we check what the employer wrote: age, hours, pay and signs of fraud. Part of the check is automatic."),
        ("אנחנו לא מבקרים במקום העבודה, ולא יכולים להבטיח שכל מה שכתוב במשרה נכון.",
         "We do not visit the workplace, and we cannot promise that everything written in a job is true."),
        ("\"מעסיק מאומת\" אומר שבדקנו את פרטי העסק, למשל מול רשם החברות. זה לא אומר שבדקנו את האנשים שעובדים בו, וזו לא המלצה.",
         "\"Verified employer\" means we checked the business details, for example against the Companies Registrar. It does not mean we checked the people who work there, and it is not a recommendation."),
        ("אנחנו רשאים לא לפרסם משרה, להוריד אותה או לחסום משתמש כדי לשמור על הבטיחות, על החוק או על התנאים. מי שחושב שטעינו יכול לבקש בדיקה חוזרת דרך %s." % _SUP[0],
         "We may refuse or remove a job, or block a user, to protect safety, the law or these terms. If you think we made a mistake, ask for another check on the %s." % _SUP[1]),
    ]),
    ("content", "תוכן, צ'אט ודירוגים", "Content, chat and ratings", [
        ("כל אחד אחראי למה שהוא כותב באתר. התוכן צריך להיות נכון, לא לפגוע באנשים ולא להפר פרטיות או זכויות יוצרים.",
         "Everyone is responsible for what they write on the site. Content must be true, must not harm people and must not infringe privacy or copyright."),
        ("הצ'אט עובר סינון אוטומטי. הצוות יכול לקרוא שיחה כשיש עליה דיווח, כשהמסנן סימן אותה או כשיש חשש לבטיחות של מישהו.",
         "Chats go through an automatic filter. Our team can read a chat when it is reported, when the filter flags it or when someone's safety may be at risk."),
        ("ראיתם משהו שפוגע בכם, לא נכון או מפר זכויות? כתבו לנו דרך %s, בנושא \"דיווח\", ובאיזה דף זה מופיע. נבדוק, ונסיר תוכן שמפר את החוק או את התנאים." % _SUP[0],
         "Seen something that harms you, is untrue or infringes rights? Write to us on the %s under \"Report\" and tell us which page it is on. We will check, and remove content that breaks the law or these terms." % _SUP[1]),
    ]),
    ("rules", "מה אסור", "What is not allowed", [
        ("למסור מידע כוזב או להתחזות לאדם או לעסק אחר.", "Giving false information or pretending to be another person or business."),
        ("לבקש כסף ממועמדים, מכל סיבה.", "Asking candidates for money, for any reason."),
        ("להטריד, לאיים, לשלוח תוכן מיני או לבקש מקטין לשמור סוד מההורים.", "Harassing, threatening, sending sexual content or asking a minor to keep secrets from their parents."),
        ("לאסוף פרטים של משתמשים, לפרוץ לאתר או להעמיס עליו בכוונה.", "Collecting users' details, breaking into the site or deliberately overloading it."),
    ]),
    ("pay", "תשלום, ביטול והחזר", "Payment, cancellation and refunds", [
        ("המחיר שמופיע בדף התשלום הוא המחיר הסופי. כל התשלומים חד-פעמיים, ואין חיוב שחוזר לבד.",
         "The price on the payment page is the final price. All payments are one-time, and nothing is charged again automatically."),
        ("התשלום הוא דרך PayPal, בחשבון PayPal או בכרטיס אשראי. פרטי הכרטיס לא נשמרים אצלנו. אחרי התשלום נשלח מייל עם פרטי העסקה.",
         "Payment is through PayPal, with a PayPal account or a credit card. Card details are not stored with us. After payment we send an email with the details of the purchase."),
        ("אפשר לבטל עסקה תוך 14 יום מהתשלום או מקבלת המייל עם פרטי העסקה, לפי המאוחר, בדף <a href=\"/cancel\"><u>ביטול עסקה</u></a>. את הכסף מחזירים תוך 14 יום מהבקשה, לאותו אמצעי תשלום.",
         "You can cancel a purchase within 14 days of paying or of receiving the email with its details, whichever is later, on the <a href=\"/cancel\"><u>cancellation page</u></a>. Refunds are made within 14 days of the request, to the same payment method."),
        ("אם השירות כבר התחיל, ההחזר הוא על החלק שעוד לא נוצל. דמי הביטול לא יעלו על מה שהחוק מתיר: 5% מהמחיר או 100 ₪, הנמוך מביניהם.",
         "If the service has already started, the refund covers the part not yet used. The cancellation fee will not exceed what the law allows: 5% of the price or 100 ₪, whichever is lower."),
        ("לא אישרנו את העסק לפרסום? מחזירים את כל התשלום.", "If we do not approve the business, we refund the full payment."),
        ("עסק שהוסר בגלל הפרת התנאים, למשל משרה מזויפת, לא יקבל החזר, אלא אם החוק מחייב אחרת.",
         "A business removed for breaking these terms, such as posting a fake job, does not get a refund unless the law requires one."),
        ("מדי פעם הפרסום יכול להיות בחינם לתקופה מסוימת. מי שכבר שילם לא מקבל החזר בגלל זה.",
         "From time to time posting may be free for a limited period. Those who already paid do not get a refund because of that."),
    ]),
    ("liability", "אחריות", "Liability", [
        ("אנחנו עושים מאמץ סביר לשמור על אתר בטוח ותקין, אבל יכולות להיות בו תקלות, הפסקות וטעויות.",
         "We make a reasonable effort to keep the site safe and working, but there may be faults, outages and mistakes."),
        ("אנחנו לא אחראים למעשים של מעסיקים ושל משתמשים אחרים, לתנאי העבודה, לתשלום השכר או למה שקורה במקום העבודה.",
         "We are not responsible for the actions of employers or other users, for working conditions, for payment of wages or for what happens at the workplace."),
        ("המדריכים באתר הם מידע כללי, ולא ייעוץ משפטי. מה שקובע הוא החוק.",
         "The guides on the site are general information, not legal advice. The law itself prevails."),
        ("שום דבר בתנאים לא מבטל או מקטין זכות או אחריות שהחוק לא מתיר לוותר עליהן, כמו הזכויות של עובדים, צרכנים וקטינים.",
         "Nothing in these terms cancels or reduces a right or responsibility the law does not allow to be waived, such as the rights of workers, consumers and minors."),
    ]),
    ("general", "שינויים בתנאים", "Changes to these terms", [
        ("אם נשנה בתנאים משהו חשוב, נודיע על זה באתר ונבקש אישור מחדש.", "If we change something important in these terms, we will say so on the site and ask you to approve them again."),
        ("אפשר לסגור את החשבון בכל רגע בהגדרות החשבון.", "You can close your account at any time in the account settings."),
        ("על התנאים האלה חל הדין הישראלי.", "These terms are governed by Israeli law."),
    ]),
]

def terms_doc(lang):
    """התנאים בשפה אחת, מוכנים לתבנית."""
    i = 1 if lang == "en" else 0
    return dict(date=TERMS_SHOWN[i], short=[x[i] for x in SHORT], secs=[dict(id=s[0], h=s[1 + i], ps=[p[i] for p in s[3]]) for s in TERMS])
