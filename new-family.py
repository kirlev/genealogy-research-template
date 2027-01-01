#!/usr/bin/env python3
"""Opens a new family research from this template, in a folder of its own.

    python3 new-family.py                      asks a few questions, then makes the folder
    python3 new-family.py --name ... --to ...  the same without questions; --help shows everything
    python3 new-family.py --update-site FOLDER brings the newest website code into a research that exists

The new folder is not a Git repository and is not connected to GitHub, so family details cannot be pushed by mistake.
It needs Python 3.9 or newer, and nothing else.
"""
import argparse, csv, io, json, re, shutil, subprocess, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINS = {"yemen": "תימן", "europe": "אירופה", "sephardi-mizrahi": "ספרד, צפון אפריקה והמזרח"}
TEXT = {".md", ".json"}


def inside_git(path):
    while not path.exists():
        path = path.parent
    return next((p for p in [path, *path.parents] if (p / ".git").exists()), None)


def copy_site(to):
    """The website code goes in as plain files. Without the submodule the research works, only without a website."""
    site = HERE / "site"
    if not (site / "package.json").exists():
        return False
    git = lambda *a: subprocess.run(["git", "-C", str(site), *a], capture_output=True, text=True, check=True).stdout
    for name in filter(None, git("ls-files", "-z").split("\0")):
        (to / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(site / name, to / name)
    (to / "VERSION.txt").write_text(git("rev-parse", "HEAD"), encoding="utf-8")
    return True


def update_site(folder):
    if not (folder / "project.json").exists():
        sys.exit(f"{folder} is not a research that was opened from this template.")
    if not (HERE / "site/package.json").exists():
        sys.exit("The website code is not here. Run: git submodule update --init")
    code, old, n = folder / "family site/code", folder / "earlier versions", 1
    if code.exists():
        while (old / f"website code, {date.today()}, {n}").exists():
            n += 1
        shutil.move(str(code), str(old / f"website code, {date.today()}, {n}"))
    copy_site(code)
    print(f"{code} now holds the website version this template points to. The one before is in earlier versions.")


def ask(question, default=""):
    return input(f"{question}{f' [{default}]' if default else ''}: ").strip() or default


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", help="name of the research, for example: Adler family")
    p.add_argument("--owner", help="who the research is for")
    p.add_argument("--centre", help="name of the person the tree starts from")
    p.add_argument("--sex", choices=["M", "F", ""], help="of the person at the centre; may be empty")
    p.add_argument("--origin", help="one or more of: " + ", ".join(ORIGINS) + "; or any other place, separated by commas")
    p.add_argument("--languages", help="languages and scripts to search in, separated by commas")
    p.add_argument("--surnames", help="surnames, also old ones, separated by commas")
    p.add_argument("--language", choices=["he", "en"], default="he", help="language of the cards and pages")
    p.add_argument("--to", help="the new folder; it must not exist yet")
    p.add_argument("--update-site", metavar="FOLDER")
    a = p.parse_args()
    if a.update_site:
        return update_site(Path(a.update_site).expanduser().resolve())

    talk = not (a.name and a.to)
    get = lambda value, question, default="": value if value is not None else ask(question, default) if talk else default
    a.name = get(a.name, "שם המחקר באנגלית, למשל Adler family")
    if not a.name:
        sys.exit("צריך שם למחקר.")
    a.owner = get(a.owner, "בשביל מי המחקר (שם)", "the owner")
    a.centre = get(a.centre, "מי האדם שבמרכז העץ (שם מלא)", a.owner)
    a.sex = get(a.sex, "M לגבר, F לאישה, או ריק")
    a.origin = get(a.origin, "מוצא: " + ", ".join(f"{k} ({v})" for k, v in ORIGINS.items()) + ", או מקום אחר. אפשר כמה, עם פסיקים")
    a.languages = get(a.languages, "באילו שפות וכתבים לחפש, למשל: עברית, ערבית, יידיש", "עברית, English")
    a.surnames = get(a.surnames, "שמות משפחה, גם ישנים, עם פסיקים")
    slug = re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-") or "family-tree"
    a.to = get(a.to, "איפה ליצור את התיקייה", str(HERE.parent / slug))
    if a.sex not in ("M", "F", ""):
        sys.exit("המין הוא M, F או ריק.")

    to = Path(a.to).expanduser().resolve()
    if to.exists():
        sys.exit(f"{to} כבר קיימת, ולא נוגעים בה. צריך לבחור שם אחר.")
    git = inside_git(to)
    if git:
        sys.exit(f"{to} נמצאת בתוך מאגר Git ({git}). פרטי משפחה לא נכנסים ל-Git. צריך לבחור מקום אחר.")
    parts = lambda s: list(dict.fromkeys(x.strip() for x in s.split(",") if x.strip()))
    origins = parts(a.origin)

    shutil.copytree(HERE / "template", to, ignore=shutil.ignore_patterns("__pycache__", ".gitkeep", ".DS_Store"))
    fill = {"NAME": a.name, "OWNER": a.owner, "CENTRE": a.centre, "ORIGIN": ", ".join(origins) or "לא ידוע עדיין",
            "LANGUAGES": a.languages, "DATE": str(date.today())}
    for path in to.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        new = re.sub(r"\{\{([A-Z]+)\}\}", lambda m: fill[m[1]], text)
        if new != text:
            path.write_text(new, encoding="utf-8")
    (to / "project.json").write_text(json.dumps({"project": a.name, "centre": "I1", "language": a.language, "origin": origins},
                                                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def add(table, rows):
        with open(to / table, encoding="utf-8-sig", newline="") as f:
            columns = next(csv.reader(f))
        out = io.StringIO(newline="")
        csv.DictWriter(out, columns, restval="", lineterminator="\n").writerows(rows)
        with open(to / table, "a", encoding="utf-8", newline="") as f:
            f.write(out.getvalue())
    hebrew = bool(re.search("[א-ת]", a.centre))
    given, _, surname = a.centre.rpartition(" ") if " " in a.centre else (a.centre, "", "")
    add("records/people.csv", [{"Person ID": "I1", "Sex": a.sex, "Living": "living",
                                **({"Hebrew name": a.centre} if hebrew else {"Given name": given, "Surname": surname})}])
    add("records/spellings.csv", [{"Name": s, "Forms": s, "Where seen": "opening questions"} for s in parts(a.surnames)])
    for o in origins:
        if o.lower() in ORIGINS:
            with open(HERE / "origins" / f"{o.lower()}.csv", encoding="utf-8-sig", newline="") as f:
                add("sources/catalogue.csv", list(csv.DictReader(f)))
        else:
            print(f"אין עדיין רשימת מקורות מוכנה ל: {o}. הצעד הראשון במחקר יהיה לבנות אותה.")
    site = copy_site(to / "family site/code")
    done = subprocess.run([sys.executable, "-I", str(to / "records/records.py"), "build"], capture_output=True, text=True)
    print(done.stdout + done.stderr)
    if done.returncode:
        sys.exit("התיקייה נוצרה, אבל הבדיקה מצאה בעיות. הן כתובות למעלה.")
    print(f"התיקייה מוכנה: {to}")
    if not site:
        print("קוד האתר לא נמצא כאן, ולכן המחקר נפתח בלי אתר. להוספה אחר כך: git submodule update --init, ואז new-family.py --update-site")
    print('הצעד הבא: לפתוח את הקובץ "0 Start here.md" שבתיקייה.')


if __name__ == "__main__":
    main()
