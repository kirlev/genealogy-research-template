<div dir="rtl">

# תבנית למחקר אילן יוחסין

תיקיית פתיחה למחקר גנאלוגי של משפחה, בעבודה עם Claude, Codex או סוכן אחר. יש בה כללים, טבלאות ריקות, כלים, רשימת מקורות, שאלונים ונוסחי מכתבים. הכול נבנה מתוך מחקר אמיתי ומהלקחים שלו. **אין כאן פרטים של שום משפחה, ואסור להכניס כאלה.**

## פתיחת מחקר חדש

צריך Python 3.9 ומעלה. לאתר המשפחה צריך גם Node 22 ומעלה.

```
git clone --recurse-submodules https://github.com/kirlev/genealogy-research-template
cd genealogy-research-template
python3 new-family.py
```

הפקודה שואלת על שם המחקר, האדם שבמרכז, המוצא, השפות ושמות המשפחה. היא יוצרת תיקייה חדשה ליד התבנית, ובודקת שהכול עובד. אחר כך פותחים בתיקייה החדשה את הקובץ `0 Start here.md`.

התיקייה החדשה לא מחוברת ל-Git או ל-GitHub, כדי שפרטי המשפחה לא יעלו לשם בטעות.

## מה יש כאן

| חלק | תוכן |
|---|---|
| `new-family.py` | פקודת הפתיחה |
| `template/` | מה שמועתק לכל מחקר חדש |
| `template/AGENTS.md` | הכללים לכל סוכן |
| `template/records/` | הטבלאות הריקות, והתוכנית שבונה מהן כרטיסים, עץ ועמודים ובודקת טעויות |
| `template/sources/` | קטלוג המקורות, כלי החיפוש ורשימת החשבונות |
| `template/first questions/` | שאלון, דף ריאיון, מה לחפש בבית, דף הקהילה |
| `template/letters/templates/` | נוסחים לארכיון, חברה קדישא, ספרייה, צבא ומרשם |
| `template/Lessons.md` | לקחים |
| `origins/` | מקורות לפי המוצא: תימן (נוסה), אירופה וספרד־מזרח (עוד לא נוסו) |
| `site/` | מנוע אתר המשפחה, [family-site](https://github.com/kirlev/family-site), כ-submodule |
| `tests/` | בדיקות על משפחה מומצאת |

## עדכון האתר

`git submodule update --remote site` מביא לתבנית את הגרסה החדשה של האתר. אחר כך, לכל מחקר קיים:

`python3 new-family.py --update-site "הנתיב לתיקיית המחקר"`

מנוע האתר מופץ ברישיון לשימוש לא מסחרי בלבד. הפרטים ב-`LICENSE` וב-`NOTICE.md` שלו. בלי גישה ל-submodule אפשר לפתוח מחקר כרגיל, רק בלי אתר.

## שינוי בתבנית

לפני כל commit מריצים `python3 tests/test_template.py`. בדוגמאות ובבדיקות יש רק אנשים מומצאים.

</div>

---

**In English:** a starter kit for genealogy research with AI agents: rules, empty tables with a checker, a source catalogue, questionnaires and letter templates. Run `python3 new-family.py` to open a new research in a folder of its own. Guides for people are in Hebrew, rules for agents are in English. It holds no family data, and none may enter it.
