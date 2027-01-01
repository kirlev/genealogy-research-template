"""The tables of this family research: add finds, build the cards and pages, and check everything.

    python3 -I records.py merge [batch]   put the batches waiting in inbox/ into the tables, and give them numbers
    python3 -I records.py build [--all]   write the cards, the tree file and the pages, then check. Only what changed is
                                          written; --all writes every file again
    python3 -I records.py check           check only; nothing is written
    python3 -I records.py next            show the next free number in every table
    python3 -I records.py status          the state of the research in one minute
    python3 -I records.py kin I7 [I1]     how two people are related, by default to the person at the centre

The CSV files beside this script are the master. Never edit a generated file.
It needs Python 3.9 or newer, and nothing else.
"""
import base64, csv, hashlib, io, json, os, re, shutil, sys, time, zipfile
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONFIG = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
CENTRE = CONFIG["centre"]
HEBREW = CONFIG["language"] == "he"

CONFIDENCE = ("Good", "Strong", "Likely, not proven", "Open", "Tradition")
CONFIDENCE_HE = {"Good": "מאומת", "Strong": "חזק, לא מאומת", "Likely, not proven": "סביר, לא מוכח", "Open": "פתוח",
                 "Tradition": "מסורת", "Hint": "רמז"}
GED_TAG = {"Birth": "BIRT", "Death": "DEAT", "Burial": "BURI", "Marriage": "MARR", "Immigration": "IMMI",
           "Work": "OCCU", "Residence": "RESI", "Education": "EDUC", "Religious life": "RELI",
           "Event": "EVEN", "About the name": "NAME", "Note": "NOTE"}
TYPE_HE = {"Birth": "לידה", "Death": "פטירה", "Burial": "קבורה", "Marriage": "נישואין", "Immigration": "עלייה", "Work": "עבודה",
           "Residence": "מגורים", "Education": "לימודים", "Religious life": "חיי דת", "Event": "אירוע",
           "About the name": "על השם", "Note": "הערה", "Divorce": "גירושין", "Betrothal": "אירוסין", "Inheritance": "ירושה",
           "Will": "צוואה"}
LIFE = ("Birth", "Death", "Burial", "Marriage", "Divorce", "Betrothal", "Inheritance", "Will")
CATEGORIES = {"A": ("relation not known", "קשר לא ידוע"), "B": ("a hint only, nothing concrete", "חשד בלבד, בלי מידע קונקרטי"),
              "C": ("likely or strong, not verified", "סביר או חזק, לא מאומת"), "D": ("verified", "מאומת")}
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()

# name: (file, number column, letter, columns)
TABLES = {k: (f, c.split("|")[0] if p else None, p, c.split("|")) for k, f, p, c in [
    ("people", "people.csv", "I", "Person ID|Given name|Surname|Sex|Hebrew name|Other names|Living|Share with relatives|Notes"),
    ("couples", "couples.csv", "C", "Family ID|Husband|Wife|Marriage event|Note|Sources|Unverified"),
    ("links", "parent links.csv", "", "Family ID|Child|Parent|Parent is|Confidence|Why|What is missing|Sources|Unverified|Kinship stated"),
    ("facts", "facts.csv", "I-", "Fact ID|Person ID|Type|Event ID|Date|Date EDTF|Place ID|What is known|Confidence|Sources|Short text for relatives|Short text in Hebrew"),
    ("events", "events.csv", "E", "Event ID|Type|What happened|In Hebrew|Date|Date EDTF|Place ID|Sources|Note"),
    ("places", "places.csv", "PL", "Place ID|Name|Name in Hebrew|Other and older names|Latitude|Longitude|How exact|Note"),
    ("sources", "sources.csv", "S", "Source ID|Title|Author|Year|Repository or publisher|Link|Type|Read|What was read, and what was not|Where to get it|Exact words|Our reading|Picture|Mentioned in|Notes|Accessed|Counts as one source with|Weight in the tree file"),
    ("findings", "findings.csv", "F", "Finding ID|People|Claim|Confidence|Sources|Exact words|Reasoning|Evidence against or doubts|What would change our mind|Second reader|Status|History"),
    ("leads", "leads.csv", "L", "Lead ID|People|What was found|Sources|Next step|Status|Evidence for|Evidence against"),
    ("questions", "questions.csv", "Q", "Question ID|Tree|Question|People|What is known|What would settle it|Ask the family|Next step|Status|Answer"),
    ("searches", "searches.csv", "R", "Search ID|Date|Site|Tool used|What was searched|People|Outcome|Result|Not read, and where to restart|How the search was tested"),
    ("told", "what the family told us.csv", "T", "Statement ID|Who said it|When|About|In their own words|What we understood|Who they heard it from|Confirmed with them|Used in facts|How it stands now"),
    ("photos", "photos.csv", "", "File|Person ID|Who identified them|Caption|Caption in Hebrew|Date|Taken from|Sources|May be shared|Other families visible"),
    ("outside", "people outside the tree.csv", "N", "Catalogue ID|Group|Name|Name in Hebrew|Living|May be close to|What is known|Why this group|What would confirm it|Leads|Sources|Listed with|Pictures|In the tree as"),
    ("outside_facts", "facts outside the tree.csv", "N-", "Fact ID|Catalogue ID|Type|Date|Date EDTF|Place ID|What is known|Confidence|Sources"),
    ("ties", "links outside the tree.csv", "", "Tree|Relation|Person|Related to|Confidence|Unverified|Why|Evidence against|Sources"),
    ("documents", "documents.csv", "D", "Doc ID|Title|What it shows|People|Archive|Reference|Link|Accessed|Original file|SHA-256|Source ID|Notes"),
    ("gravestones", "gravestones.csv", "G", "Grave ID|Person ID|Lead|Name on the stone|Cemetery|Plot|Date|Date as written|Exact words|Status|Picture file|Source ID|Link|Note"),
    ("letters", "letters.csv", "M", "Letter ID|To|Channel|Subject|People|File|Status|Approved on|Sent on|Case number or message|Proof of sending|Answer|Next step and date"),
    ("spellings", "spellings.csv", "", "Name|Forms|Where seen"),
]}
CATALOGUE = ROOT / "sources/catalogue.csv"
ALLOWED = {
    ("people", "Living"): ("deceased", "living", "unknown"), ("people", "Sex"): ("M", "F", ""),
    ("people", "Share with relatives"): ("yes", "no", ""),
    ("couples", "Unverified"): ("yes", ""), ("links", "Unverified"): ("yes", ""), ("links", "Kinship stated"): ("yes", ""),
    ("links", "Parent is"): ("father", "mother"), ("links", "Confidence"): CONFIDENCE,
    ("facts", "Type"): tuple(GED_TAG), ("facts", "Confidence"): CONFIDENCE,
    ("outside_facts", "Type"): tuple(TYPE_HE), ("outside_facts", "Confidence"): CONFIDENCE,
    ("sources", "Read"): ("yes", "partly", "no", "closed"), ("sources", "Weight in the tree file"): ("0", "1", "2", "3"),
    ("findings", "Confidence"): CONFIDENCE,
    ("leads", "Status"): ("open", "waiting for an answer", "needs the family", "name only, no link known", "low priority", "not ours", "resolved"),
    ("questions", "Status"): ("open", "answered", "dropped"), ("questions", "Ask the family"): ("yes", ""),
    ("searches", "Outcome"): ("found something", "nothing found", "blocked", "partly read", "not searched", "sent, waiting"),
    ("told", "Confirmed with them"): ("yes", "no"),
    ("photos", "May be shared"): ("yes", "no", "not asked"), ("photos", "Other families visible"): ("yes", "no"),
    ("outside", "Group"): ("A", "B", "in the tree"), ("outside", "Living"): ("deceased", "living", "unknown"),
    ("ties", "Relation"): ("child of", "married to", "brother or sister of", "same person as", "descendant of"),
    ("ties", "Confidence"): ("Good", "Strong", "Likely, not proven", "Hint"), ("ties", "Unverified"): ("yes", ""),
    ("gravestones", "Status"): ("proven", "lead", "no picture yet"),
    ("letters", "Status"): ("draft", "approved", "sent", "answered", "refused", "not sending"),
}
# column: table it points to. Several numbers in one cell are separated by "; "
POINTS = {"couples": {"Husband": "people", "Wife": "people", "Marriage event": "events"},
          "links": {"Family ID": "couples", "Child": "people", "Parent": "people"},
          "facts": {"Person ID": "people", "Event ID": "events", "Place ID": "places"}, "events": {"Place ID": "places"},
          "findings": {"People": "people"}, "leads": {"People": "people"}, "questions": {"People": "people"},
          "searches": {"People": "people"}, "told": {"Used in facts": "facts"}, "photos": {"Person ID": "people"},
          "outside": {"May be close to": "people", "In the tree as": "people", "Listed with": "outside", "Leads": "leads"},
          "outside_facts": {"Catalogue ID": "outside", "Place ID": "places"}, "ties": {"Person": "outside", "Related to": "outside"},
          "documents": {"People": "people", "Source ID": "sources"}, "letters": {"People": "people"},
          "gravestones": {"Person ID": "people", "Lead": "leads", "Source ID": "sources"},
          "sources": {"Mentioned in": "sources", "Counts as one source with": "sources"}}
NEEDED = {"people": ["Living"], "links": ["Family ID", "Child", "Parent", "Why", "Sources"], "couples": ["Sources"],
          "facts": ["Person ID", "Sources"], "events": ["Sources"], "sources": ["Title"],
          "findings": ["People", "Claim", "Sources", "Exact words"], "leads": ["What was found"],
          "questions": ["Tree", "Question"], "searches": ["Date", "Site", "Tool used", "What was searched"],
          "told": ["Who said it", "When", "In their own words"], "photos": ["File", "Person ID", "Sources"],
          "outside": ["Name", "What is known", "Why this group", "Sources"], "outside_facts": ["Catalogue ID", "Sources"],
          "ties": ["Tree", "Person", "Related to", "Why", "Sources"], "documents": ["Title", "Original file", "SHA-256"],
          "gravestones": ["Name on the stone", "Cemetery"], "letters": ["To", "Channel", "Subject"], "spellings": ["Name", "Forms"]}
WITH_SOURCES = ("couples", "links", "facts", "events", "findings", "leads", "photos", "outside", "outside_facts", "ties")


def say(he, en):
    return he if HEBREW else en


# ---------- reading and writing ----------
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def csv_text(rows, columns):
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=list(columns), extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return "\ufeff" + f.getvalue()


def write(path, text):
    """Write beside the file and swap, so that a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    beside = path.with_name(path.name + ".new")
    beside.write_bytes(text.encode("utf-8"))
    os.replace(beside, path)


@contextmanager
def writing():
    """Only one program changes the tables at a time."""
    lock = HERE / ".writing"
    if lock.exists() and time.time() - lock.stat().st_mtime > 1800:
        lock.unlink()                       # left behind by a run that was stopped
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        sys.exit("Another run is changing the tables now. Wait a minute and run this again. Your batch stays in the inbox.")
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def load():
    t = {k: read_csv(HERE / v[0]) for k, v in TABLES.items()}
    t["catalogue"] = read_csv(CATALOGUE)
    return t


def split(s):
    return [x.strip() for x in s.split(";") if x.strip()]


def cites(s):
    return [{"source": c.split()[0], "where": " ".join(c.split()[1:])} for c in split(s)]


def number(s):
    return int(re.findall(r"\d+", s)[-1])


def headers_ok():
    bad = []
    for f, _, _, columns in TABLES.values():
        path = HERE / f
        if not path.exists():
            bad.append(f"{f}: the table is missing")
            continue
        with open(path, encoding="utf-8-sig", newline="") as h:
            if next(csv.reader(h), []) != columns:
                bad.append(f"{f}: the columns are not the ones this program knows")
    return bad


# ---------- dates ----------
def edtf(d):
    """The machine-readable form (EDTF) of a date written as in a tree file: ABT 1905, 6 FEB 1936, BET 1913 AND 1916."""
    def one(w):
        about = w[0] == "ABT"
        w = w[1:] if about else w
        if len(w) > 3 or not re.fullmatch(r"\d{3,4}", w[-1]):
            raise ValueError(d)
        parts = [w[-1].zfill(4)] + ([f"{MONTHS.index(w[-2]) + 1:02d}"] if len(w) > 1 else []) + \
                ([f"{int(w[0]):02d}"] if len(w) > 2 else [])
        if len(parts) == 3:
            date(*map(int, parts))          # raises on a day that does not exist
        return "-".join(parts) + ("~" if about else "")
    w = d.split()
    if not w:
        return ""
    if w[0] == "BET":
        k = w.index("AND")
        return f"[{one(w[1:k])}..{one(w[k + 1:])}]"
    if w[0] == "FROM":
        if "TO" in w:
            k = w.index("TO")
            return f"{one(w[1:k])}/{one(w[k + 1:])}"
        return one(w[1:]) + "/.."
    if w[0] == "AFT":
        return f"[{one(w[1:])}..]"
    if w[0] == "BEF":
        return f"[..{one(w[1:])}]"
    return one(w)


def year_span(e):
    """Earliest and latest year an EDTF date allows; None where it is open."""
    years = [int(y) for y in re.findall(r"(?<![\d-])(\d{4})", e or "")]
    if not years:
        return None, None
    slack = 10 if "~" in e else 0           # ages and years in old lists are often wrong by several years
    return (None if e.startswith("[..") else years[0] - slack), (None if e.endswith(("..]", "/..")) else years[-1] + slack)


def nice_date(d):
    words = {"ABT": say("בערך", "about"), "BEF": say("לפני", "before"), "AFT": say("אחרי", "after"), "BET": say("בין", "between"),
             "AND": say("ל-", "and"), "FROM": say("מ-", "from"), "TO": say("עד", "to")}
    he = dict(zip(MONTHS, "בינואר בפברואר במרץ באפריל במאי ביוני ביולי באוגוסט בספטמבר באוקטובר בנובמבר בדצמבר".split()))
    return re.sub(r"(ל-|מ-) ", r"\1", " ".join(words.get(w) or (say(he[w], w.capitalize()) if w in MONTHS else w) for w in d.split()))


# ---------- joining the tables ----------
def shown_name(r):
    latin = f"{r['Given name']} {r['Surname']}".strip()
    return say(r["Hebrew name"] or latin, latin or r["Hebrew name"]) or r["Person ID"]


def assemble(t):
    places = {r["Place ID"]: r for r in t["places"]}
    events = {r["Event ID"]: r for r in t["events"]}
    place = lambda i: (say(places[i]["Name in Hebrew"] or places[i]["Name"], places[i]["Name"]) if i else "")
    people = {}
    for r in t["people"]:
        people[r["Person ID"]] = {
            "id": r["Person ID"], "name": shown_name(r), "given": r["Given name"], "surname": r["Surname"], "sex": r["Sex"],
            "hebrew_name": r["Hebrew name"], "other_names": split(r["Other names"]), "living": r["Living"],
            "facts": [], "photos": [], "documents": [], "findings": [], "leads": [], "questions": [], "told": [], "graves": [],
            "family_as_child": "", "families_as_spouse": [], "parents": [], "spouses": [], "children": [], "siblings": [], "parent_links": []}
    for r in t["facts"]:
        d = events.get(r["Event ID"]) or r  # a shared event holds the date and place once
        people[r["Person ID"]]["facts"].append({
            "id": r["Fact ID"], "type": r["Type"], "date": d["Date"], "edtf": d["Date EDTF"], "place": place(d["Place ID"]),
            "text": r["What is known"], "confidence": r["Confidence"], "sources": cites(r["Sources"])})
    for r in t["photos"]:
        people[r["Person ID"]]["photos"].append({"file": r["File"], "caption": say(r["Caption in Hebrew"] or r["Caption"], r["Caption"]),
                                                 "sources": cites(r["Sources"])})
    for r in t["gravestones"]:
        if r["Person ID"]:
            people[r["Person ID"]]["graves"].append(r)
    for table, key, keep in (("questions", "questions", lambda r: r["Status"] == "open"), ("findings", "findings", lambda r: r["Status"] == "current"),
                             ("leads", "leads", lambda r: r["Status"] not in ("not ours", "resolved")), ("documents", "documents", lambda r: True)):
        for r in filter(keep, t[table]):
            for p in split(r["People"]):
                people[p][key].append(r)
    fams = {}
    for r in t["couples"]:
        e = events.get(r["Marriage event"])
        fams[r["Family ID"]] = {"id": r["Family ID"], "husband": r["Husband"], "wife": r["Wife"], "children": [], "note": r["Note"],
                                "marriage_date": e["Date"] if e else "", "marriage_place": place(e["Place ID"]) if e else "",
                                "sources": cites(r["Sources"]), "unverified": r["Unverified"] == "yes"}
    for r in t["links"]:
        f, c = fams[r["Family ID"]], people[r["Child"]]
        if r["Child"] not in f["children"]:
            f["children"].append(r["Child"])
        c["family_as_child"] = r["Family ID"]
        c["parents"].append(r["Parent"])
        c["parent_links"].append({"parent": r["Parent"], "role": r["Parent is"], "confidence": r["Confidence"], "why": r["Why"],
                                  "missing": r["What is missing"], "sources": cites(r["Sources"]), "unverified": r["Unverified"] == "yes",
                                  "stated": r["Kinship stated"] == "yes"})
    for f in fams.values():
        couple = [x for x in (f["husband"], f["wife"]) if x]
        for x in couple:
            people[x]["families_as_spouse"].append(f["id"])
            people[x]["spouses"] += [y for y in couple if y != x]
            people[x]["children"] += f["children"]
    for i, p in people.items():
        p["siblings"] = list(dict.fromkeys(c for x in p["parents"] for c in people[x]["children"] if c != i))
    chains = paths(people, fams, CENTRE)
    for i, p in people.items():
        weak = [step["text"] for step in chains[i] if step["weak"]] if i in chains else [say("לא נמצא בטבלאות קשר לאדם שבמרכז", "no link to the person at the centre was found in the tables")]
        p["category"], p["not_verified_on_the_way"] = ("C" if weak else "D"), weak
    return people, fams


def paths(people, fams, start):
    """For everyone, the steps that lead to one person, with the fewest unverified links."""
    near = defaultdict(list)
    he = {"father": "אבא", "mother": "אמא"}
    def join(a, b, weak, ab, ba):
        text = f"{people[a]['name']} ({a}) {ab} {people[b]['name']} ({b})"
        near[a].append((b, weak, text, ba))
        near[b].append((a, weak, text, ab))
    for p in people.values():
        child = say({"M": "בן של", "F": "בת של"}.get(p["sex"], "בן או בת של"), {"M": "son of", "F": "daughter of"}.get(p["sex"], "child of"))
        for x in p["parent_links"]:
            join(x["parent"], p["id"], x["unverified"] and not x["stated"], say(he[x["role"]] + " של", x["role"] + " of"), child)
    for f in fams.values():
        if f["husband"] and f["wife"]:
            join(f["husband"], f["wife"], f["unverified"], say("בן הזוג של", "husband of"), say("בת הזוג של", "wife of"))
    best, cost, queue = {start: []} if start in people else {}, {start: 0}, deque([start] if start in people else [])
    while queue:
        a = queue.popleft()
        for b, weak, text, is_to_a in near[a]:
            c = cost[a] + bool(weak)
            if b not in cost or c < cost[b]:
                cost[b], best[b] = c, [{"from": b, "to": a, "words": is_to_a, "weak": bool(weak), "text": text}] + best[a]
                (queue.append if weak else queue.appendleft)(b)
    return best


# ---------- cards ----------
def file_name(i, name):
    return f"{i} {re.sub(r'[^0-9A-Za-zא-ת' + chr(39) + r' -]', '', name).strip()}"[:90].strip() + ".md"


def url(name):
    return name.replace(" ", "%20")


def cite_text(cs):
    return "; ".join((c["source"] + " " + c["where"]).strip() for c in cs)


def sure(c):
    return CONFIDENCE_HE.get(c, c) if HEBREW else c


def sentence(text):
    return text if not text or re.search(r'[.!?"]$', text) else text + "."


def source_lines(used, t):
    rows = {r["Source ID"]: r for r in t["sources"]}
    out = []
    for s in sorted(set(used), key=number):
        r = rows[s]
        link = f" {r['Link']}" if r["Link"].startswith("http") else ""
        out.append(f"- **{s}** " + sentence(", ".join(v for v in (r["Title"], r["Author"], r["Year"], r["Repository or publisher"]) if v)) + link)
    return out


def card(p, people, t):
    def who(ids, conf=None):
        return ", ".join(f"[{people[i]['name']}]({url(file_name(i, people[i]['name']))}) ({i}{', ' + conf[i] if conf else ''})" for i in dict.fromkeys(ids))
    def section(title, lines):
        return ["", "## " + title, ""] + lines if lines else []
    living = {"deceased": say("לא בחיים", "no"), "living": say("בחיים. לשמור פרטי", "yes. Keep private"),
              "unknown": say("לא ידוע. להתייחס כמי שבחיים", "not known. Treat as living")}[p["living"]]
    out = [f"# {p['name']} ({p['id']})", "", f"## {CATEGORIES[p['category']][1 if HEBREW else 0]}", ""]
    if p["category"] == "C":
        out += [say("מה לא מאומת בדרך לאדם שבמרכז: ", "Not verified on the way to the centre: ") + "; ".join(p["not_verified_on_the_way"]), ""]
    other = [n for n in [f"{p['given']} {p['surname']}".strip(), p["hebrew_name"]] + p["other_names"] if n and n != p["name"]]
    if other:
        out.append(f"- **{say('שמות נוספים', 'Other names')}:** {', '.join(dict.fromkeys(other))}")
    out.append(f"- **{say('בחיים', 'Living')}:** {living}")
    for label, key in ((say("הורים", "Parents"), "parents"), (say("אחים ואחיות", "Brothers and sisters"), "siblings"),
                       (say("בני זוג", "Married to"), "spouses"), (say("ילדים", "Children"), "children")):
        if p[key]:
            out.append(f"- **{label}:** {who(p[key], {x['parent']: sure(x['confidence']) for x in p['parent_links']} if key == 'parents' else None)}")
    facts = []
    for x in p["facts"]:
        head = ", ".join(v for v in (nice_date(x["date"]), x["place"]) if v)
        body = ". ".join(v for v in (head, x["text"]) if v) or say("התאריך והמקום לא ידועים", "Date and place not known")
        facts.append(f"- **{say(TYPE_HE[x['type']], x['type'])}:** {sentence(body)} *{sure(x['confidence'])}* [{cite_text(x['sources'])}]")
    out += section(say("מה ידוע", "What is known"), facts)
    out += section(say("למה אלה ההורים", "Why these parents"), [
        f"- **{people[x['parent']]['name']}:** {sentence(x['why'])} *{sure(x['confidence'])}*" +
        (f" {say('מה חסר', 'What is missing')}: {sentence(x['missing'])}" if x["missing"] else "") + f" [{cite_text(x['sources'])}]" for x in p["parent_links"]])
    out += section(say("תמונות", "Photos"), [f"- [{q['caption'] or Path(q['file']).stem}](../{url(q['file'])}) [{cite_text(q['sources'])}]" for q in p["photos"]])
    out += section(say("מצבה", "Gravestone"), [f"- **{g['Grave ID']}** {sentence(', '.join(v for v in (g['Name on the stone'], g['Cemetery'], g['Plot'], g['Date as written']) if v))}" for g in p["graves"]])
    out += section(say("מסמכים", "Documents"), [f"- **{d['Doc ID']}** {d['Title']}" for d in p["documents"]])
    out += section(say("ממצאים", "Findings"), [f"- **{f['Finding ID']}** {sentence(f['Claim'])} *{sure(f['Confidence'])}*" for f in p["findings"]])
    out += section(say("כיוונים, לא מוכח", "Leads, not proven"), [f"- **{x['Lead ID']}** {sentence(x['What was found'])}" for x in p["leads"]])
    out += section(say("שאלות פתוחות", "Open questions"), [f"- **{q['Question ID']}** {q['Question']}" for q in p["questions"]])
    out += section(say("מקורות", "Sources"), source_lines([c["source"] for x in p["facts"] + p["photos"] + p["parent_links"] for c in x["sources"]], t))
    return "\n".join(out) + "\n"


def outside_name(r):
    return say(r["Name in Hebrew"] or r["Name"], r["Name"])


def outside_card(r, people, t, index):
    """The card of someone outside the tree, kept in a folder of its own so that nobody takes them for a relative."""
    rows, leads, ties, facts, places = index
    i = r["Catalogue ID"]
    def person(n):
        return f"[{outside_name(rows[n])}]({url(file_name(n, outside_name(rows[n])))}) ({n})"
    out = [f"# {outside_name(r)} ({i})", "", f"## {CATEGORIES[r['Group']][1 if HEBREW else 0]}", "", say("**לא בעץ המשפחה.**", "**Not in the family tree.**"), ""]
    if r["Name"] != outside_name(r):
        out.append(f"- **{say('שם במקור', 'Name in Latin letters')}:** {r['Name']}")
    if r["Living"] != "deceased":
        out.append("- " + say("**בחיים:** לא ידוע שנפטרו. לשמור פרטי", "**Living:** not known to have died. Keep private"))
    if r["May be close to"]:
        out.append(f"- **{say('אולי קשור אל', 'May be close to')}:** " + ", ".join(f"[{people[x]['name']}](../cards/{url(file_name(x, people[x]['name']))}) ({x})" for x in split(r["May be close to"])))
    if r["Listed with"]:
        out.append(f"- **{say('באותו רישום', 'In the same record')}:** " + ", ".join(person(x) for x in split(r["Listed with"])))
    out += ["", "## " + say("באיזה הקשר", "In what context"), "", sentence(r["What is known"])]
    for f in facts[i]:
        place = places.get(f["Place ID"], {})
        head = ", ".join(v for v in (nice_date(f["Date"]), say(place.get("Name in Hebrew"), place.get("Name"))) if v)
        out.append(f"- **{say(TYPE_HE[f['Type']], f['Type'])}:** {sentence('. '.join(v for v in (head, f['What is known']) if v))} *{sure(f['Confidence'])}* [{f['Sources']}]")
    if ties[i]:
        he = {"child of": "ילד או ילדה של", "parent of": "הורה של", "married to": "נשוי או נשואה אל", "brother or sister of": "אח או אחות של",
              "same person as": "אותו אדם כמו", "descendant of": "צאצא של", "ancestor of": "אב קדמון של"}
        out += ["", "## " + say("קשרי משפחה בעץ אחר", "Family ties in another tree"), ""]
        for what, n, x in ties[i]:
            against = f" {say('נגד', 'Against')}: {sentence(x['Evidence against'])}" if x["Evidence against"] else ""
            out.append(f"- {x['Tree']}: **{say(he[what], what)}** {person(n)}. *{sure(x['Confidence'])}* {sentence(x['Why'])}{against} [{x['Sources']}]")
    out += ["", "## " + say("למה הקטגוריה הזאת", "Why this category"), "", sentence(r["Why this group"])]
    if r["What would confirm it"]:
        out += ["", "## " + say("מה יאשר את הקשר", "What would confirm it"), "", sentence(r["What would confirm it"])]
    if r["Pictures"]:
        out += ["", "## " + say("תמונות", "Photos"), ""] + [f"- [{Path(q).stem}](../../{url(q)})" for q in split(r["Pictures"])]
    if r["Leads"]:
        out += ["", "## " + say("כיוונים", "Leads"), ""] + [f"- **{x}** {sentence(leads[x]['What was found'])}" for x in split(r["Leads"])]
    out += ["", "## " + say("מקורות", "Sources"), ""] + source_lines([c["source"] for c in cites(r["Sources"])], t)
    return "\n".join(out) + "\n"


def outside_index(t):
    ties, facts = defaultdict(list), defaultdict(list)
    back = {"child of": "parent of", "descendant of": "ancestor of"}
    for x in t["ties"]:
        ties[x["Person"]].append((x["Relation"], x["Related to"], x))
        ties[x["Related to"]].append((back.get(x["Relation"], x["Relation"]), x["Person"], x))
    for f in t["outside_facts"]:
        facts[f["Catalogue ID"]].append(f)
    return {r["Catalogue ID"]: r for r in t["outside"]}, {r["Lead ID"]: r for r in t["leads"]}, ties, facts, {r["Place ID"]: r for r in t["places"]}


# ---------- tree file (GEDCOM 5.5.1) ----------
def ged_text(level, tag, text):
    """Split long values into CONC lines, never breaking at a space."""
    text, lines, first = " ".join(text.split()), [], True
    while text:
        cut = min(180, len(text))
        while cut < len(text) and (text[cut] == " " or text[cut - 1] == " "):
            cut -= 1
        lines.append(f"{level} {tag} {text[:cut]}" if first else f"{level + 1} CONC {text[:cut]}")
        text, first = text[cut:], False
    return lines


def gedcom(people, fams, t):
    sources = {r["Source ID"]: r for r in t["sources"]}
    def ged_cites(level, cs):
        out = []
        for c in cs:
            out.append(f"{level} SOUR @{c['source']}@")
            if c["where"]:
                out.append(f"{level + 1} PAGE {c['where']}")
            out.append(f"{level + 1} QUAY {sources[c['source']]['Weight in the tree file']}")
        return out
    today = date.today()
    g = ["0 HEAD", "1 SOUR genealogy-research-template", "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED", "1 CHAR UTF-8",
         f"1 DATE {today.day} {MONTHS[today.month - 1]} {today.year}", "1 SUBM @U1@", "0 @U1@ SUBM", f"1 NAME {CONFIG['project']}"]
    for p in people.values():
        given, surname = (p["given"], p["surname"]) if p["given"] or p["surname"] else (p["hebrew_name"], "")
        g += [f"0 @{p['id']}@ INDI", f"1 NAME {given} /{surname}/"]
        for n in ([p["hebrew_name"]] if p["hebrew_name"] and given != p["hebrew_name"] else []) + p["other_names"]:
            g += [f"1 NAME {n}", "2 TYPE aka"]
        g.append(f"1 SEX {p['sex'] or 'U'}")
        for x in p["facts"]:
            tag, note = GED_TAG[x["type"]], f"{x['text']} [Confidence: {x['confidence']}]".strip()
            if tag == "MARR":               # written once, on the family record
                continue
            if tag in ("NOTE", "NAME") and not x["date"]:
                g += ged_text(1, "NOTE", note) + ged_cites(2, x["sources"])
                continue
            tag = "EVEN" if tag in ("NOTE", "NAME", "RELI") else tag
            if tag in ("OCCU", "EDUC"):
                g += ged_text(1, tag, x["text"][:88]) or [f"1 {tag}"]
            else:
                g.append(f"1 {tag}" + (" Y" if tag in ("BIRT", "DEAT", "IMMI") and not (x["date"] or x["place"]) else ""))
            if tag == "EVEN":
                g.append(f"2 TYPE {x['type']}")
            g += [f"2 DATE {x['date']}"] if x["date"] else []
            g += [f"2 PLAC {x['place']}"] if x["place"] else []
            g += ged_text(2, "NOTE", note) + ged_cites(2, x["sources"])
        g += [f"1 REFN {p['id']}", "2 TYPE Person record", f"1 NOTE CATEGORY: {CATEGORIES[p['category']][0]}"]
        if p["family_as_child"]:
            g.append(f"1 FAMC @{p['family_as_child']}@")
            for x in p["parent_links"]:
                g += ged_text(2, "NOTE", f"{x['role'].capitalize()}, {people[x['parent']]['name']}: {x['why']} [Confidence: {x['confidence']}] "
                                         f"{'[NOT VERIFIED YET] ' if x['unverified'] else ''}[Sources: {cite_text(x['sources'])}]")
        g += [f"1 FAMS @{f}@" for f in p["families_as_spouse"]]
    for f in fams.values():
        g.append(f"0 @{f['id']}@ FAM")
        g += [f"1 {x} @{f[k]}@" for x, k in (("HUSB", "husband"), ("WIFE", "wife")) if f[k]] + [f"1 CHIL @{c}@" for c in f["children"]]
        if f["marriage_date"] or f["marriage_place"]:
            g += ["1 MARR"] + ([f"2 DATE {f['marriage_date']}"] if f["marriage_date"] else []) + ([f"2 PLAC {f['marriage_place']}"] if f["marriage_place"] else [])
        g += ged_text(1, "NOTE", "NOT VERIFIED YET: this couple") if f["unverified"] else []
        g += ged_text(1, "NOTE", f["note"]) + ged_cites(1, f["sources"])
    for s, r in sources.items():
        g.append(f"0 @{s}@ SOUR")
        g += ged_text(1, "TITL", r["Title"]) + ged_text(1, "AUTH", r["Author"]) + ged_text(1, "PUBL", r["Repository or publisher"])
        g += ged_text(1, "NOTE", " ".join(v for v in (r["Link"], r["Notes"]) if v))
    return "\n".join(g + ["0 TRLR"]) + "\n"


# ---------- pages ----------
PAGE = """<!DOCTYPE html>
<html lang="@LANG@" dir="@DIR@"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>@TITLE@</title>
<style>
:root{--bg:#faf8f4;--card:#fff;--ink:#23201b;--soft:#6a6358;--line:#e0dacd;--a:#8a3b12}
@media(prefers-color-scheme:dark){:root{--bg:#1b1a17;--card:#25231f;--ink:#eeeae1;--soft:#b0a898;--line:#3c3932;--a:#eb9a6b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Segoe UI",Arial,sans-serif}
main{max-width:900px;margin:auto;padding:24px 16px 60px}h1{font-size:28px;line-height:1.25;margin:0 0 8px}p{margin:0 0 8px}.soft{color:var(--soft);font-size:15px}
.bar{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0 10px}label{flex:1 1 200px;font-size:14px;color:var(--soft)}
input,select{width:100%;font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:9px 10px}:focus-visible{outline:2px solid var(--a)}
article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:10px 0;overflow:hidden;overflow-wrap:anywhere}
h2{font-size:18px;margin:0}.g{color:var(--a);font-weight:600;font-size:15px}img{max-width:100%;max-height:420px;border-radius:6px;margin:8px 0;display:block}a{color:var(--a)}
</style></head><body><main><h1>@TITLE@</h1><p class="soft">@INTRO@</p>
<div class="bar"><label>@SEARCH@<input id="q" type="search"></label><label>@SHOW@<select id="g"></select></label></div>
<p id="n" class="soft" aria-live="polite"></p><div id="out"></div></main><script>
const D=@DATA@,$=i=>document.getElementById(i),el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const norm=s=>s.toLowerCase().replace(/[\\u0591-\\u05c7"'׳״]/g,'');
for(const [v,x] of [['',"@ALL@"],...[...new Set(D.map(r=>r.g))].map(g=>[g,g])]){const o=el('option','',x+' ('+D.filter(r=>!v||r.g==v).length+')');o.value=v;$('g').append(o)}
D.forEach(r=>r.s=norm([r.t,r.g,...r.l].join(' ')));
function run(){const q=norm($('q').value).split(/\\s+/).filter(Boolean),g=$('g').value,hits=D.filter(r=>(!g||r.g==g)&&q.every(w=>r.s.includes(w)));
$('n').textContent=hits.length.toLocaleString()+(hits.length>300?' (300)':'');$('out').replaceChildren(...hits.slice(0,300).map(r=>{const a=el('article');
a.append(el('h2','',r.t),el('p','g',r.g));if(r.p){const i=el('img');i.src=r.p;i.alt=r.t;i.loading='lazy';a.append(i)}r.l.forEach(x=>a.append(el('p','',x)));
if(r.u){const u=el('a','',"@LINK@");u.href=r.u;u.rel='noopener';u.target='_blank';a.append(u)}return a}))}
$('q').oninput=$('g').oninput=run;run();
</script></body></html>
"""


def page(title, intro, rows):
    """rows: t title, g group, l lines of text, and if there are p a picture and u a link."""
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", " ").replace("\u2029", " ")
    text = PAGE
    for k, v in (("LANG", CONFIG["language"]), ("DIR", say("rtl", "ltr")), ("TITLE", esc(title)), ("INTRO", esc(intro)), ("SEARCH", say("חיפוש", "Search")),
                 ("SHOW", say("להציג", "Show")), ("ALL", say("הכול", "Everything")), ("LINK", say("למקור", "The source"))):
        text = text.replace(f"@{k}@", v)
    return text.replace("@DATA@", data)


def life_events(t, people, fams):
    """Births, marriages, deaths and the like, of everyone. Whoever is not known to have died is left out and counted."""
    places = {r["Place ID"]: r for r in t["places"]}
    events = {r["Event ID"]: r for r in t["events"]}
    place = lambda i: say(places[i]["Name in Hebrew"] or places[i]["Name"], places[i]["Name"]) if i else ""
    out, hidden, married = {}, 0, set()
    def add(key, kind, d, where, text, name, group, srcs):
        e = out.setdefault(key, {"kind": kind, "date": d, "where": where, "texts": [], "names": [], "groups": set(), "sources": []})
        e["names"] += [name] if name not in e["names"] else []
        e["texts"] += [text] if text and text not in e["texts"] else []
        e["sources"] += [s for s in split(srcs) if s not in e["sources"]]
        e["groups"].add(group)
    for f in t["facts"]:
        e, p = events.get(f["Event ID"]), people[f["Person ID"]]
        kind = e["Type"] if e and e["Type"] in LIFE else f["Type"]
        if kind not in LIFE:
            continue
        if p["living"] != "deceased":
            hidden += 1
            continue
        if kind == "Marriage":
            married.add(p["id"])
        d = e or f
        add(f["Event ID"] or f["Fact ID"], kind, d["Date"], place(d["Place ID"]), f["What is known"], f"{p['name']} ({p['id']})", CATEGORIES[p["category"]], f["Sources"])
    for f in fams.values():
        two = [people[i] for i in (f["husband"], f["wife"]) if i]
        if len(two) == 2 and not {p["id"] for p in two} & married:
            if any(p["living"] != "deceased" for p in two):
                hidden += 1
                continue
            for p in two:
                add(f["id"], "Marriage", f["marriage_date"], f["marriage_place"], f["note"], f"{p['name']} ({p['id']})", CATEGORIES["C" if f["unverified"] else p["category"]], cite_text(f["sources"]))
    rows = {r["Catalogue ID"]: r for r in t["outside"]}
    for f in t["outside_facts"]:
        r, last = rows[f["Catalogue ID"]], year_span(f["Date EDTF"])[1]
        if f["Type"] not in LIFE or r["Group"] == "in the tree":
            continue
        if r["Living"] != "deceased" and not (last and last < date.today().year - 110):
            hidden += 1
            continue
        add(f["Fact ID"], f["Type"], f["Date"], place(f["Place ID"]), f["What is known"], f"{outside_name(r)} ({f['Catalogue ID']})", CATEGORIES[r["Group"]], f["Sources"])
    def year(e):
        y = re.findall(r"\b\d{4}\b", e["date"])
        return (not y, y[0] if y else "", e["kind"])
    done = sorted(out.values(), key=year)
    rows = [{"t": ", ".join(e["names"]), "g": say(TYPE_HE[e["kind"]], e["kind"]),
             "l": [v for v in (", ".join(x for x in (nice_date(e["date"]), e["where"]) if x), *e["texts"],
                               say("קשר למשפחה: ", "Tie to the family: ") + ", ".join(sorted(g[1 if HEBREW else 0] for g in e["groups"])),
                               say("מקורות: ", "Sources: ") + "; ".join(e["sources"])) if v]} for e in done]
    table = [{"Type": e["kind"], "Date": e["date"], "Place": e["where"], "People": "; ".join(e["names"]), "What happened": " ".join(e["texts"]),
              "Tie to the family": "; ".join(sorted(g[0] for g in e["groups"])), "Sources": "; ".join(e["sources"])} for e in done]
    return rows, table, hidden


def picture(path):
    """A picture as part of the page, so that the page can be opened anywhere. Made smaller when Pillow is installed."""
    data, kind = path.read_bytes(), "png" if path.suffix.lower() == ".png" else "jpeg"
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        im.thumbnail((900, 1100))
        f = io.BytesIO()
        im.save(f, "JPEG", quality=80)
        data, kind = f.getvalue(), "jpeg"
    except (ImportError, OSError, ValueError, SyntaxError):      # no Pillow, or a picture it cannot read: use the file as it is
        pass
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()


def pages(t, people, fams):
    out = {}
    events, table, hidden = life_events(t, people, fams)
    out["pages/life events.html"] = page(say("אירועי חיים", "Life events"), say(
        f"לידות, נישואין, פטירות ועוד, מהמוקדם למאוחר. אנשים שלא ידוע שנפטרו לא מוצגים ({hidden} פריטים).",
        f"Births, marriages, deaths and more, earliest first. People not known to have died are not shown ({hidden} items)."), events)
    out["people/life events.csv"] = csv_text(table, ["Type", "Date", "Place", "People", "What happened", "Tie to the family", "Sources"])
    word = {"proven": say("מוכח", "proven"), "lead": say("לא הוכח שזה מהמשפחה", "not proven to be ours"), "no picture yet": say("עוד אין תמונה", "no picture yet")}
    out["pages/gravestones.html"] = page(say("כל המצבות", "All gravestones"), say("כל מצבה שנמצאה, עם התמונה, מה שכתוב עליה והמקום.", "Every stone found, with its picture, its words and its place."), [
        {"t": (people[r["Person ID"]]["name"] + f" ({r['Person ID']})") if r["Person ID"] else r["Name on the stone"], "g": word[r["Status"]],
         "l": [v for v in (", ".join(x for x in (r["Cemetery"], r["Plot"]) if x), r["Date as written"] or nice_date(r["Date"]), r["Exact words"], r["Note"]) if v],
         "p": picture(ROOT / "gravestones" / r["Picture file"]) if r["Picture file"] else "", "u": r["Link"] if r["Link"].startswith("https://") else ""}
        for r in t["gravestones"]])
    state = {"no": say("עוד לא נקרא", "not read yet"), "partly": say("נקרא חלקית", "partly read"), "closed": say("סגור", "closed"), "yes": say("נקרא", "read")}
    out["pages/sources.html"] = page(say("המקורות", "The sources"), say("מה נקרא, מה עוד לא, ואיפה משיגים.", "What was read, what was not, and where to get it."), [
        {"t": f"{r['Title']} ({r['Source ID']})", "g": state[r["Read"]], "u": r["Link"] if r["Link"].startswith("https://") else "",
         "l": [v for v in (", ".join(x for x in (r["Author"], r["Year"], r["Repository or publisher"]) if x), r["What was read, and what was not"],
                           r["Where to get it"] and say("איפה משיגים: ", "Where to get it: ") + r["Where to get it"],
                           r["Mentioned in"] and say("הוזכר ב: ", "Mentioned in: ") + r["Mentioned in"]) if v]}
        for r in sorted(t["sources"], key=lambda r: list(state).index(r["Read"]))])
    for tree in dict.fromkeys(r["Tree"] for r in t["questions"]):
        mine = [r for r in t["questions"] if r["Tree"] == tree]
        ask = [r for r in mine if r["Status"] == "open" and r["Ask the family"]]
        text = [f"# {say('שאלות פתוחות', 'Open questions')}: {tree}", "", say("הקובץ נבנה מהטבלה questions.csv. מתקנים שם, ולא כאן.", "Built from questions.csv. Change it there, not here."), ""]
        if ask:
            text += ["## " + say("מה כדאי לשאול במשפחה", "What to ask the family"), ""] + [f"- {r['Question']} ({r['Question ID']})" for r in ask] + [""]
        for r in mine:
            head = {"open": "", "answered": say(" (נסגרה)", " (closed)"), "dropped": say(" (ירדה)", " (dropped)")}[r["Status"]]
            text += [f"## {r['Question ID']}. {r['Question']}{head}", ""]
            text += [f"- **{k}:** {sentence(r[c])}" for k, c in ((say("תשובה", "Answer"), "Answer"), (say("מה ידוע", "What is known"), "What is known"),
                     (say("מה יכריע", "What would settle it"), "What would settle it"), (say("הצעד הבא", "Next step"), "Next step")) if r[c]] + [""]
        out["written reports/" + file_name(say("שאלות פתוחות,", "Open questions,"), tree)] = "\n".join(text)
    return out


def coverage(t, people, fams):
    """Who was looked for where, and when. An empty cell means that nobody has looked yet."""
    last = {}
    for r in sorted(t["searches"], key=lambda r: r["Date"]):
        for p in split(r["People"]):
            last[p, r["Site"]] = f"{r['Date']}: {r['Outcome']} ({r['Search ID']})"
    sites = [r["Key"] for r in t["catalogue"] if r["Searchable by name"] == "yes"]
    far = {i: len(c) for i, c in paths(people, fams, CENTRE).items()}
    return csv_text([{"ID": i, "Name": people[i]["name"], "Steps from the centre": far.get(i, ""), **{s: last.get((i, s), "") for s in sites}}
                     for i in sorted(people, key=lambda i: (far.get(i, 999), number(i)))], ["ID", "Name", "Steps from the centre"] + sites)


# ---------- generated files ----------
def outputs(t):
    people, fams = assemble(t)
    out = {"people/cards/" + file_name(i, p["name"]): card(p, people, t) for i, p in people.items()}
    index = outside_index(t)
    far = [r for r in t["outside"] if r["Group"] != "in the tree"]
    out.update({"people/outside the tree/" + file_name(r["Catalogue ID"], outside_name(r)): outside_card(r, people, t, index) for r in far})
    everyone = [{"Category": CATEGORIES[p["category"]][0], "Category in Hebrew": CATEGORIES[p["category"]][1], "ID": i, "Name": p["name"],
                 "Not verified on the way": "; ".join(p["not_verified_on_the_way"]), "Card": "cards/" + file_name(i, p["name"])}
                for i, p in sorted(people.items(), key=lambda x: x[1]["category"], reverse=True)]
    everyone += [{"Category": CATEGORIES[r["Group"]][0], "Category in Hebrew": CATEGORIES[r["Group"]][1], "ID": r["Catalogue ID"], "Name": outside_name(r),
                  "Not verified on the way": "", "Card": "outside the tree/" + file_name(r["Catalogue ID"], outside_name(r))} for r in far]
    out["people/everyone by category.csv"] = csv_text(everyone, ["Category", "Category in Hebrew", "ID", "Name", "Not verified on the way", "Card"])
    out["people/who was checked where.csv"] = coverage(t, people, fams)
    out["people/family tree.ged"] = gedcom(people, fams, t)
    out.update(pages(t, people, fams))
    return out


def undated(text):
    """The text without the day it was built and without the pictures inside it, which another computer makes a little differently."""
    text = re.sub(r"(?m)^1 DATE \d+ [A-Z]{3} \d{4}$", "", text).replace("\r\n", "\n")
    return re.sub(r"(data:image/)\w+;base64,[\w+/=]*", lambda m: m[1], text)


def mark(text):
    return hashlib.sha256(undated(text).encode("utf-8")).hexdigest()


def build(t, everything=False):
    """Write what changed since the last build. Files nobody needs any more move to earlier versions/, and are never deleted."""
    path = ROOT / "people/.built.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    want = outputs(t)
    new = {rel: mark(text) for rel, text in want.items()}
    written = 0
    for rel, text in want.items():
        if everything or old.get(rel) != new[rel] or not (ROOT / rel).exists():
            write(ROOT / rel, text)
            written += 1
    gone = [rel for rel in old if rel not in new and (ROOT / rel).exists()]
    for rel in gone:
        to = ROOT / "earlier versions" / f"replaced by the build, {date.today().isoformat()}" / rel
        to.parent.mkdir(parents=True, exist_ok=True)
        os.replace(ROOT / rel, to)
    write(path, json.dumps(new, ensure_ascii=False, indent=0))
    print(f"{len(want)} files are built from the tables. {written} were written now" + (f", and {len(gone)} moved to earlier versions." if gone else "."))


# ---------- the check ----------
def table_problems(t):
    bad = headers_ok()
    for k, (f, col, letter, _) in TABLES.items():
        for n, r in enumerate(t[k], 2):
            if None in r or None in r.values():
                bad.append(f"{f} line {n}: wrong number of columns")
        for i, n in Counter(r.get(col) for r in t[k]).items() if col else ():
            if n > 1:
                bad.append(f"{f}: {i} is used {n} times")
            if not re.fullmatch((letter[0] + r"\d+-\d+") if letter.endswith("-") else letter + r"\d+", i or ""):
                bad.append(f"{f}: '{i}' is not a valid number")
    if bad:
        return bad                          # the rest needs whole tables
    ids = {k: {r[v[1]] for r in t[k]} for k, v in TABLES.items() if v[1]}
    sites = {r["Key"] for r in t["catalogue"]}

    def name(k, r):
        f, col = TABLES[k][:2]
        return r[col] if col else {"links": f"{f}, {r.get('Child')} and {r.get('Parent')}", "ties": f"{f}, {r.get('Person')} and {r.get('Related to')}",
                                   "photos": f"{f}, {r.get('File')}"}.get(k, f"{f}, {r.get('Name')}")

    for k in TABLES:
        for r in t[k]:
            w = name(k, r)
            for c in NEEDED.get(k, ()):
                if not r[c]:
                    bad.append(f"{w}: '{c}' is empty")
            for (k2, c), allowed in ALLOWED.items():
                if k2 == k and r[c] not in allowed:
                    bad.append(f"{w}: {c} is '{r[c]}', which is not one of: {'; '.join(x for x in allowed if x)}")
            for c, to in POINTS.get(k, {}).items():
                for i in split(r[c]):
                    if i not in ids[to]:
                        bad.append(f"{w}: {c}: {i} is not in {TABLES[to][0]}")
            if k in WITH_SOURCES:
                for c in cites(r["Sources"]):
                    if c["source"] not in ids["sources"]:
                        bad.append(f"{w}: {c['source']} is not in sources.csv")
            if "Date EDTF" in r:
                try:
                    if edtf(r["Date"]) != r["Date EDTF"]:
                        bad.append(f"{w}: Date EDTF should be '{edtf(r['Date'])}'")
                except (ValueError, IndexError):
                    bad.append(f"{w}: the date '{r['Date']}' cannot be read")
    dead = {r["Person ID"] for r in t["facts"] if r["Type"] in ("Death", "Burial")}
    for r in t["people"]:
        if (r["Person ID"] in dead) != (r["Living"] == "deceased"):
            bad.append(f"{r['Person ID']}: 'Living' and the facts about the death do not agree")
        if not (r["Given name"] or r["Surname"] or r["Hebrew name"]):
            bad.append(f"{r['Person ID']}: no name")
    for k, owner in (("facts", "Person ID"), ("outside_facts", "Catalogue ID")):
        for r in t[k]:
            if r["Fact ID"].split("-")[0] != r[owner]:
                bad.append(f"{r['Fact ID']}: the number does not belong to {r[owner]}")
    for r in t["facts"]:
        if r["Event ID"] and (r["Date"] or r["Place ID"]):
            bad.append(f"{r['Fact ID']}: has a shared event, so its date and place belong in events.csv only")
    couple, seen, family = {r["Family ID"]: r for r in t["couples"]}, set(), {}
    sex = {r["Person ID"]: r["Sex"] for r in t["people"]}
    for r in t["couples"]:
        if not r["Husband"] and not r["Wife"]:
            bad.append(f"{r['Family ID']}: nobody is in this couple")
        for c, wrong in (("Husband", "F"), ("Wife", "M")):
            if sex.get(r[c]) == wrong:
                bad.append(f"{r['Family ID']}: {r[c]} is the {c.lower()}, and people.csv says {wrong}")
    for r in t["links"]:
        w = name("links", r)
        if (r["Child"], r["Parent"]) in seen:
            bad.append(f"{w}: listed twice")
        seen.add((r["Child"], r["Parent"]))
        if family.setdefault(r["Child"], r["Family ID"]) != r["Family ID"]:
            bad.append(f"{w}: the child is in two families")
        if couple.get(r["Family ID"], {}).get("Husband" if r["Parent is"] == "father" else "Wife") != r["Parent"]:
            bad.append(f"{w}: does not match {r['Family ID']} in couples.csv")
    for k in ("links", "ties"):
        for r in t[k]:
            if (r["Confidence"] == "Good") == (r["Unverified"] == "yes"):
                bad.append(f"{name(k, r)}: a link is verified when its confidence is Good, and only then")
    up = defaultdict(set)
    for r in t["links"]:
        up[r["Child"]].add(r["Parent"])
    for i in list(up):
        above, todo = set(), list(up[i])
        while todo:
            j = todo.pop()
            if j not in above:
                above.add(j)
                todo += up.get(j, ())
        if i in above:
            bad.append(f"{i}: is their own ancestor")
    for r in t["findings"]:
        if r["Confidence"] in ("Likely, not proven", "Open") and not r["What would change our mind"]:
            bad.append(f"{r['Finding ID']}: not proven, so 'What would change our mind' must be filled in")
        m = re.fullmatch(r"replaced by (F\d+)", r["Status"])
        if r["Status"] != "current" and not (m and m[1] in ids["findings"]):
            bad.append(f"{r['Finding ID']}: Status must be 'current' or 'replaced by F..'")
    for r in t["questions"]:
        need = {"open": "Next step", "answered": "Answer", "dropped": "Answer"}.get(r["Status"])
        if need and not r[need]:
            bad.append(f"{r['Question ID']}: is {r['Status']}, but '{need}' is empty")
    for r in t["searches"]:
        if r["Site"] not in sites:
            bad.append(f"{r['Search ID']}: the site '{r['Site']}' is not a Key in sources/catalogue.csv")
        if r["Outcome"] == "nothing found" and not r["How the search was tested"]:
            bad.append(f"{r['Search ID']}: 'nothing found' needs 'How the search was tested'. If it was not tested, the outcome is 'not searched'")
        if r["Outcome"] in ("blocked", "partly read", "not searched") and not r["Not read, and where to restart"]:
            bad.append(f"{r['Search ID']}: 'Not read, and where to restart' is empty")
    for r in t["sources"]:
        if r["Read"] in ("yes", "partly") and not (r["Exact words"] or r["What was read, and what was not"]):
            bad.append(f"{r['Source ID']}: was read, but neither its words nor what was read is written down")
        if r["Picture"] and not (ROOT / r["Picture"]).exists():
            bad.append(f"{r['Source ID']}: the picture is missing: {r['Picture']}")
    for r in t["photos"]:
        if not (ROOT / "people" / r["File"]).exists():
            bad.append(f"photos.csv: the file is missing: {r['File']}")
        if r["May be shared"] == "yes" and r["Other families visible"] == "yes":
            bad.append(f"{r['File']}: marked for sharing, but other families are visible")
    for r in t["outside"]:
        if (r["Group"] == "in the tree") != bool(r["In the tree as"]):
            bad.append(f"{r['Catalogue ID']}: 'In the tree as' goes with the group 'in the tree', and only with it")
        for q in split(r["Pictures"]):
            if not (ROOT / q).exists():
                bad.append(f"{r['Catalogue ID']}: the picture is missing: {q}")
    for r in t["gravestones"]:
        if r["Picture file"] and not (ROOT / "gravestones" / r["Picture file"]).exists():
            bad.append(f"{r['Grave ID']}: the picture is missing: {r['Picture file']}")
        if r["Status"] == "proven" and not r["Person ID"] or r["Status"] == "lead" and not (r["Lead"] or r["Person ID"]):
            bad.append(f"{r['Grave ID']}: a proven stone needs a person, and a lead needs its lead")
    listed = {r["Picture file"] for r in t["gravestones"]}
    for f in (ROOT / "gravestones").glob("*.*"):
        if f.suffix.lower() in (".jpg", ".jpeg", ".png") and f.name not in listed:
            bad.append(f"gravestones/{f.name}: has no row in gravestones.csv")
    for r in t["letters"]:
        if r["Status"] in ("sent", "answered", "refused") and not (r["Approved on"] and r["Sent on"] and r["Proof of sending"]):
            bad.append(f"{r['Letter ID']}: was sent, so 'Approved on', 'Sent on' and 'Proof of sending' must be filled in")
    if t["people"] and CENTRE not in ids["people"]:
        bad.append(f"project.json: the person at the centre, {CENTRE}, is not in people.csv")
    # numbers mentioned inside any sentence
    kinds = {"S": "sources", "F": "findings", "L": "leads", "I": "people", "Q": "questions", "R": "searches", "N": "outside"}
    for k in TABLES:
        for r in t[k]:
            for c, v in r.items():
                if c in POINTS.get(k, {}) or "http" in v or c in ("Exact words", "In their own words", "Plot", "Reference", "Case number or message", "SHA-256"):
                    continue
                for a, n in re.findall(r"(?<![\w-])([SFLIQRN])(\d{1,6})(?![\w-]|\.\d)", v):
                    if a + n not in ids[kinds[a]]:
                        bad.append(f"{name(k, r)}: {c} mentions {a}{n}, which does not exist")
    # official numbers stay in private/
    for k in TABLES:
        for r in t[k]:
            for c, v in r.items():
                for n in re.findall(r"(?<![\d/.-])\d{9}(?![\d/.-])", v if "http" not in v and c not in ("SHA-256", "Case number or message", "Reference") else ""):
                    if sum(sum(divmod(int(d) * (1 + i % 2), 10)) for i, d in enumerate(n)) % 10 == 0:
                        bad.append(f"{name(k, r)}: {c} seems to hold an identity number. Those are kept only in private/")
    return bad + date_problems(t)


def date_problems(t):
    bad, events = [], {r["Event ID"]: r for r in t["events"]}
    span = defaultdict(lambda: {"Birth": (None, None), "Death": (None, None)})
    for r in t["facts"]:
        if r["Type"] in ("Birth", "Death"):
            span[r["Person ID"]][r["Type"]] = year_span((events.get(r["Event ID"]) or r)["Date EDTF"])
    late = lambda a, b: a is not None and b is not None and a > b
    for r in t["facts"]:
        lo, hi = year_span((events.get(r["Event ID"]) or r)["Date EDTF"])
        s = span[r["Person ID"]]
        if late(s["Birth"][0], hi):
            bad.append(f"{r['Fact ID']}: dated before the person was born")
        if r["Type"] in ("Marriage", "Immigration", "Residence", "Work", "Education") and late(lo, s["Death"][1]):
            bad.append(f"{r['Fact ID']}: dated after the person died")
    for r in t["links"]:
        c, p = span[r["Child"]]["Birth"], span[r["Parent"]]
        if c[1] is not None and p["Birth"][0] is not None and c[1] - p["Birth"][0] < 12:
            bad.append(f"parent links.csv: {r['Parent']} is under 12 at the birth of {r['Child']}")
        if late(c[0], None if p["Death"][1] is None else p["Death"][1] + 1):
            bad.append(f"parent links.csv: {r['Child']} is born after {r['Parent']} died")
    return bad


def document_problems(t):
    """Compare every original with the fingerprint taken when it was saved."""
    bad, folder = [], ROOT / "documents/originals"
    for r in t["documents"]:
        path = folder / r["Original file"]
        if not path.exists():
            bad.append(f"{r['Doc ID']}: the original is missing: {r['Original file']}")
            continue
        have = {hashlib.sha256(path.read_bytes()).hexdigest()}
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as z:
                have |= {hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
        if r["SHA-256"] not in have:
            bad.append(f"{r['Doc ID']}: the original was changed, or its fingerprint is wrong: {r['Original file']}")
    known = {r["Original file"] for r in t["documents"]}
    return bad + [f"documents/originals/{f.name}: has no row in documents.csv" for f in folder.glob("*") if f.name not in known and not f.name.startswith(".")]


def output_problems(t):
    bad, want = [], outputs(t)
    for rel, text in want.items():
        path = ROOT / rel
        if not path.exists():
            bad.append(f"not built yet, run build: {rel}")
        elif undated(path.read_bytes().decode("utf-8")) != undated(text):
            bad.append(f"differs from the tables: {rel}. If someone edited it by hand, move the edit into the tables, then run build --all")
    for folder in ("people/cards", "people/outside the tree"):
        bad += [f"a card with no person in the tables: {folder}/{p.name}" for p in (ROOT / folder).glob("*.md") if f"{folder}/{p.name}" not in want]
    return bad


def page_problems():
    bad = []
    for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "Where we stand.md", "How to research and check.md", "0 Start here.md", "records/0 Read me first.md", "records/Session log.md"):
        path = ROOT / name
        if not path.exists():
            bad.append(f"the page is missing: {name}")
            continue
        text = path.read_text(encoding="utf-8")
        if name == "AGENTS.md" and len(text.encode()) > 32000:
            bad.append("AGENTS.md is over 32,000 bytes, and some agents cut it there")
        for link in re.findall(r"\]\((?!https?:|#|mailto:)<?([^)>]+)>?\)", text):
            if not (path.parent / link.replace("%20", " ")).exists():
                bad.append(f"{name}: broken link to {link}")
    return bad


def check(t, built=True):
    bad = table_problems(t)
    if not bad and built:
        bad += output_problems(t)
    bad += document_problems(t) + page_problems()
    print("Checked " + ", ".join(f"{len(t[k])} {k.replace('_', ' ')}" for k in ("people", "facts", "sources", "findings", "leads", "questions", "searches", "outside", "documents")) + ".")
    print("No problems found." if not bad else f"{len(bad)} problems found:\n" + "\n".join("- " + p for p in bad))
    return not bad


# ---------- the inbox ----------
def top_numbers(t):
    return {v[2]: max([number(r[v[1]]) for r in t[k]], default=0) for k, v in TABLES.items() if v[1] and not v[2].endswith("-")}


def merge_one(t, folder):
    """The tables with one batch added. New rows are numbered S+1, N+2 and so on inside the batch; real numbers are given here."""
    t, bad, added, real = {k: [dict(r) for r in v] for k, v in t.items()}, [], [], {}
    files = {v[0]: k for k, v in TABLES.items()}
    top, batch, changes = top_numbers(t), {}, []
    for path in sorted(folder.iterdir()):
        if path.name.startswith(".") or path.suffix.lower() != ".csv":
            continue
        with open(path, encoding="utf-8-sig", newline="") as h:
            columns = next(csv.reader(h), [])
        if path.name == "changes.csv":
            want = ["Table", "Row", "Column", "Old value", "New value", "Why"]
            changes = read_csv(path)
        elif path.name in files:
            want = TABLES[files[path.name]][3]
            batch[files[path.name]] = read_csv(path)
        else:
            bad.append(f"{path.name}: no table has this name")
            continue
        if columns != want:
            bad.append(f"{path.name}: its columns must be: {', '.join(want)}")
    if any(None in r or None in r.values() for rows in [*batch.values(), changes] for r in rows):
        bad.append("a row has the wrong number of columns")
    if bad or not (batch or changes):
        return t, bad or ["the batch is empty"], added
    for k, rows in batch.items():
        col, letter = TABLES[k][1], TABLES[k][2]
        for r in rows if col and not letter.endswith("-") else ():
            if not re.fullmatch(re.escape(letter) + r"\+\w+", r[col]):
                bad.append(f"{TABLES[k][0]}: '{r[col]}' must be written {letter}+1, {letter}+2 and so on. Real numbers are given by the merge")
            elif r[col] in real:
                bad.append(f"{TABLES[k][0]}: {r[col]} is there twice")
            else:
                top[letter] += 1
                real[r[col]] = f"{letter}{top[letter]}"
    fix = lambda v: re.sub(r"(?<![\w+])(?:PL|[A-Z])\+\w+", lambda m: real.get(m[0], m[0]), v)
    for k, rows in batch.items():
        for r in rows:
            r.update({c: fix(v) for c, v in r.items()})
            if TABLES[k][2].endswith("-"):
                owner = r[TABLES[k][3][1]]
                last = max([number(x["Fact ID"]) for x in t[k] if x["Fact ID"].startswith(owner + "-")], default=0)
                r["Fact ID"] = f"{owner}-{last + 1:02d}"
            for c, v in r.items():
                for token in re.findall(r"^(?:PL|[A-Z])\+\w+$", v):
                    bad.append(f"{TABLES[k][0]}: {c}: {token} is used, but the batch has no such row")
            t[k].append(r)
            added.append(r[TABLES[k][1]] if TABLES[k][1] else TABLES[k][0])
    for n, c in enumerate(changes, 2):
        k, w = files.get(c["Table"]), f"changes.csv line {n}"
        if not k or c["Column"] not in TABLES[k][3] or c["Column"] == TABLES[k][1]:
            bad.append(f"{w}: no such table or column, or the column is the number itself")
            continue
        key = {"links": ("Child", "Parent"), "ties": ("Person", "Related to"), "photos": ("File", "Person ID"), "spellings": ("Name",)}.get(k, (TABLES[k][1],))
        rows = [r for r in t[k] if " ".join(r[x] for x in key) == c["Row"]]
        if len(rows) != 1:
            bad.append(f"{w}: {c['Row']} fits {len(rows)} rows of {c['Table']}")
        elif rows[0][c["Column"]] != c["Old value"]:
            bad.append(f"{w}: {c['Row']}, {c['Column']} is no longer '{c['Old value']}'. Someone changed it. Look again before you change it")
        elif not c["Why"]:
            bad.append(f"{w}: 'Why' is empty")
        else:
            rows[0][c["Column"]] = fix(c["New value"])
            added.append(f"{c['Row']} changed")
    return t, bad, added


def merge(only=None):
    inbox = HERE / "inbox"
    with writing():
        t, before, refused = load(), None, False
        waiting = [f for f in sorted(inbox.iterdir()) if f.is_dir() and f.name != "done" and not f.name.startswith((".", "draft")) and only in (None, f.name)]
        if not waiting:
            print("Nothing is waiting in the inbox." if only is None else f"There is no batch named {only}.")
            return only is None
        for folder in waiting:
            before = set(table_problems(t))
            new, bad, added = merge_one(t, folder)
            bad = bad or [p for p in table_problems(new) if p not in before]
            if bad:
                refused = True
                print(f"{folder.name}: nothing was added. Fix the batch and run merge again:\n" + "\n".join("- " + p for p in bad))
                continue
            stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
            kept = ROOT / "earlier versions/tables" / f"{stamp}, before {folder.name}"
            for k, v in TABLES.items():
                if new[k] != t[k]:
                    kept.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(HERE / v[0], kept / v[0])
                    write(HERE / v[0], csv_text(new[k], v[3]))
            (inbox / "done").mkdir(exist_ok=True)
            os.replace(folder, inbox / "done" / f"{stamp} {folder.name}")
            t = {**new, "catalogue": t["catalogue"]}
            print(f"{folder.name}: added. " + ", ".join(dict.fromkeys(added)))
    return not refused


# ---------- other commands ----------
def next_numbers(t):
    top = top_numbers(t)
    for f, col, letter, _ in TABLES.values():
        if col and not letter.endswith("-"):
            print(f"{f}: {letter}{top[letter] + 1}")


def status(t):
    people, _ = assemble(t)
    n = Counter(p["category"] for p in people.values())
    def generations(i, seen=()):
        return 1 + max([generations(x, seen + (i,)) for x in people[i]["parents"] if x not in seen], default=0)
    waiting = [f.name for f in (HERE / "inbox").iterdir() if f.is_dir() and f.name != "done" and not f.name.startswith(".")]
    lines = [(say("אנשים בעץ", "People in the tree"), f"{len(people)} ({n['D']} {say('מאומתים', 'verified')}, {n['C']} {say('לא מאומתים', 'not verified')})"),
             (say("דורות מהאדם שבמרכז למעלה", "Generations up from the centre"), generations(CENTRE) if CENTRE in people else 0),
             (say("אנשים מחוץ לעץ", "People outside the tree"), sum(r["Group"] != "in the tree" for r in t["outside"])),
             (say("מקורות: נקראו, חלקית, עוד לא", "Sources: read, partly, not yet"), ", ".join(str(sum(r["Read"] == x for r in t["sources"])) for x in ("yes", "partly", "no"))),
             (say("שאלות פתוחות", "Open questions"), sum(r["Status"] == "open" for r in t["questions"])),
             (say("שאלות לבני המשפחה", "Questions for the family"), sum(r["Status"] == "open" and r["Ask the family"] == "yes" for r in t["questions"])),
             (say("מכתבים שמחכים לאישור", "Letters waiting for approval"), sum(r["Status"] == "draft" for r in t["letters"])),
             (say("מכתבים שמחכים לתשובה", "Letters waiting for an answer"), sum(r["Status"] == "sent" for r in t["letters"])),
             (say("חיפושים שלא הושלמו", "Searches not finished"), sum(r["Outcome"] in ("blocked", "partly read", "not searched") for r in t["searches"])),
             (say("מחכה בתיבת הכניסה", "Waiting in the inbox"), ", ".join(waiting) or 0)]
    print("\n".join(f"{a}: {b}" for a, b in lines))


def kin(t, a, b=None):
    people, fams = assemble(t)
    b = b or CENTRE
    for i in (a, b):
        if i not in people:
            sys.exit(f"{i} is not in people.csv")
    steps = paths(people, fams, b).get(a)
    if steps is None:
        sys.exit(say("אין ביניהם קשר בטבלאות", "The tables hold no link between them"))
    print(f"{people[a]['name']} ({a})" + "".join(f" {s['words']} {people[s['to']]['name']} ({s['to']})" + (say(" [לא מאומת]", " [not verified]") if s["weak"] else "") for s in steps))


def main():
    a = sys.argv[1:]
    command = a[0] if a else ""
    sizes = {"merge": (1, 2), "build": (1, 2), "check": (1,), "next": (1,), "status": (1,), "kin": (2, 3)}
    if len(a) not in sizes.get(command, ()) or command == "build" and a[1:] not in ([], ["--all"]):
        sys.exit(__doc__)
    if command == "merge":
        sys.exit(0 if merge(*a[1:]) else 1)
    bad = headers_ok()
    if bad:
        sys.exit("\n".join("- " + p for p in bad))
    t = load()
    if command == "check":
        sys.exit(0 if check(t) else 1)
    if command == "next":
        return next_numbers(t)
    bad = table_problems(t)
    if bad:
        sys.exit("Nothing was written. Fix the tables first:\n" + "\n".join("- " + p for p in bad))
    if command == "status":
        return status(t)
    if command == "kin":
        return kin(t, *a[1:])
    with writing():
        build(t, "--all" in a)
    sys.exit(0 if check(t, built=False) else 1)


if __name__ == "__main__":
    main()
