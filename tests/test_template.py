"""Opens a research for an invented family, fills it, plants mistakes, and checks that they are caught.

    python3 tests/test_template.py
"""
import csv, hashlib, io, re, shutil, struct, subprocess, sys, tempfile, unittest, zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def png():
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\x80\x80\x80")) + chunk(b"IEND", b"")


def run(*a, ok=True):
    r = subprocess.run([sys.executable, "-I", *map(str, a)], capture_output=True, text=True)
    if ok is not None and (r.returncode == 0) != ok:
        raise AssertionError(f"{a}: {r.returncode}\n{r.stdout}{r.stderr}")
    return r.stdout + r.stderr


def columns(folder, table):
    with open(folder / "records" / table, encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def rows(folder, table):
    with open(folder / "records" / table, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def put(path, cols, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, restval="")
        w.writeheader()
        w.writerows(data)


def batch(folder, name, **tables):
    for table, data in tables.items():
        file = table.replace("_", " ") + ".csv"
        cols = ["Table", "Row", "Column", "Old value", "New value", "Why"] if table == "changes" else columns(folder, file)
        put(folder / "records/inbox" / name / file, cols, data)


def fill(folder):
    """Three generations of the Adler family, who never lived."""
    (folder / "gravestones/stone.png").write_bytes(png())
    (folder / "people/media/wedding.png").write_bytes(png())
    (folder / "documents/originals/list.txt").write_bytes(b"invented list")
    fact = lambda p, kind, d="", e="", text="", src="S+1", **k: {"Fact ID": p + "-+1", "Person ID": p, "Type": kind, "Date": d, "Date EDTF": e, "What is known": text, "Confidence": "Good", "Sources": src, **k}
    link = lambda c, p, role, conf="Good", fam="C+1": {"Family ID": fam, "Child": c, "Parent": p, "Parent is": role, "Confidence": conf, "Why": "The list says so", "Sources": "S+1 p. 2", "Unverified": "" if conf == "Good" else "yes"}
    batch(folder, "first family",
          people=[{"Person ID": "I+dad", "Given name": "Dov", "Surname": "Adler", "Sex": "M", "Hebrew name": "דב אדלר", "Living": "deceased"},
                  {"Person ID": "I+mum", "Given name": "Mina", "Surname": "Adler", "Sex": "F", "Hebrew name": "מינה אדלר", "Living": "unknown"},
                  {"Person ID": "I+old", "Given name": "Haim", "Surname": "Adler", "Sex": "M", "Hebrew name": "חיים אדלר", "Living": "deceased"}],
          couples=[{"Family ID": "C+1", "Husband": "I+dad", "Wife": "I+mum", "Marriage event": "E+1", "Sources": "S+1"},
                   {"Family ID": "C+2", "Husband": "I+old", "Sources": "S+1", "Unverified": "yes"}],
          parent_links=[link("I1", "I+dad", "father"), link("I1", "I+mum", "mother"), link("I+dad", "I+old", "father", "Strong", "C+2")],
          events=[{"Event ID": "E+1", "Type": "Marriage", "What happened": "The wedding", "Date": "6 FEB 1936", "Date EDTF": "1936-02-06", "Place ID": "PL+1", "Sources": "S+1"}],
          places=[{"Place ID": "PL+1", "Name": "Nowhere", "Name in Hebrew": "שום מקום"}],
          facts=[fact("I+dad", "Birth", "ABT 1905", "1905~"), fact("I+dad", "Death", "1970", "1970"), fact("I+dad", "Marriage", text="Married Mina", **{"Event ID": "E+1"}),
                 fact("I+old", "Birth", "BEF 1885", "[..1885]"), fact("I+old", "Death")],
          sources=[{"Source ID": "S+1", "Title": "Invented list", "Year": "1936", "Type": "list", "Read": "yes", "Exact words": "Dov son of Haim", "Weight in the tree file": "2"},
                   {"Source ID": "S+2", "Title": "Invented book", "Read": "no", "Mentioned in": "S+1", "Where to get it": "A library", "Weight in the tree file": "0"}],
          findings=[{"Finding ID": "F+1", "People": "I+dad; I+old", "Claim": "Dov was the son of Haim (L+1)", "Confidence": "Strong", "Sources": "S+1", "Exact words": "Dov son of Haim", "Status": "current"}],
          leads=[{"Lead ID": "L+1", "People": "I+old", "What was found": "Another Haim", "Sources": "S+1", "Status": "open"}],
          questions=[{"Question ID": "Q+1", "Tree": "Adler", "Question": "Who was Haim's wife?", "People": "I+old", "Ask the family": "yes", "Next step": "Ask", "Status": "open"}],
          searches=[{"Search ID": "R+1", "Date": "2026-01-02", "Site": "gravez", "Tool used": "built-in browser", "What was searched": "Adler", "People": "I+dad", "Outcome": "nothing found", "How the search was tested": "Found a known grave"}],
          photos=[{"File": "media/wedding.png", "Person ID": "I+dad", "Who identified them": "a daughter", "Caption": "Wedding", "Sources": "S+1", "May be shared": "not asked", "Other families visible": "no"}],
          people_outside_the_tree=[{"Catalogue ID": "N+1", "Group": "A", "Name": "Lev Stone", "Name in Hebrew": "לב סטון", "Living": "deceased", "What is known": "Witness at the wedding", "Why this group": "Only named", "Sources": "S+1", "Listed with": "N+2"},
                                   {"Catalogue ID": "N+2", "Group": "B", "Name": "Ida Stone", "Living": "unknown", "May be close to": "I+mum", "What is known": "On the same page", "Why this group": "Same street", "Sources": "S+1"}],
          facts_outside_the_tree=[{"Fact ID": "N+1-+1", "Catalogue ID": "N+1", "Type": "Divorce", "Date": "1890", "Date EDTF": "1890", "What is known": "Divorced", "Confidence": "Good", "Sources": "S+1"}],
          links_outside_the_tree=[{"Tree": "Stone", "Relation": "child of", "Person": "N+1", "Related to": "N+2", "Confidence": "Hint", "Unverified": "yes", "Why": "Same page", "Sources": "S+1"}],
          documents=[{"Doc ID": "D+1", "Title": "Invented list", "People": "I+dad", "Original file": "list.txt", "SHA-256": hashlib.sha256(b"invented list").hexdigest(), "Source ID": "S+1"}],
          gravestones=[{"Grave ID": "G+1", "Person ID": "I+dad", "Name on the stone": "דב אדלר", "Cemetery": "שום מקום", "Status": "proven", "Picture file": "stone.png", "Source ID": "S+1"}],
          letters=[{"Letter ID": "M+1", "To": "An archive", "Channel": "form", "Subject": "Haim", "People": "I+old", "Status": "draft"}])


class Template(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()).resolve()
        cls.family = cls.tmp / "adler-family"
        cls.opened = run(REPO / "new-family.py", "--name", "Adler family", "--owner", "Tal", "--centre", "טל אדלר", "--origin", "yemen,Atlantis", "--surnames", "אדלר,Adler", "--to", cls.family)
        fill(cls.family)
        cls.tool = cls.family / "records/records.py"
        cls.merged = run(cls.tool, "merge")
        cls.built = run(cls.tool, "build")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def copy(self):
        to = Path(tempfile.mkdtemp(dir=self.tmp)) / "f"
        shutil.copytree(self.family, to)
        return to

    def edit(self, folder, table, n, **values):
        data = rows(folder, table)
        data[n].update({k.replace("_", " "): v for k, v in values.items()})
        put(folder / "records" / table, list(data[0]), data)

    def test_opening(self):
        self.assertIn("No problems found", self.opened)
        self.assertIn("Atlantis", self.opened)
        for p in self.family.rglob("*.md"):
            if "code" not in p.parts:
                self.assertNotRegex(p.read_text(encoding="utf-8"), r"\{\{[A-Z]+\}\}", p.name)
        self.assertFalse((self.family / ".git").exists())
        keys = [r["Key"] for r in csv.DictReader(io.StringIO((self.family / "sources/catalogue.csv").read_text(encoding="utf-8-sig")))]
        self.assertIn("eele-betamar", keys)
        self.assertEqual(len(keys), len(set(keys)))

    def test_opening_refuses(self):
        self.assertIn("כבר קיימת", run(REPO / "new-family.py", "--name", "x", "--to", self.family, ok=False))
        inside = self.tmp / "repo"
        (inside / ".git").mkdir(parents=True)
        self.assertIn("Git", run(REPO / "new-family.py", "--name", "x", "--to", inside / "a/b", ok=False))
        self.assertFalse((inside / "a").exists())

    def test_merge_gives_numbers(self):
        self.assertEqual([r["Person ID"] for r in rows(self.family, "people.csv")], ["I1", "I2", "I3", "I4"])
        self.assertEqual([r["Fact ID"] for r in rows(self.family, "facts.csv")], ["I2-01", "I2-02", "I2-03", "I4-01", "I4-02"])
        self.assertEqual(rows(self.family, "findings.csv")[0]["Claim"], "Dov was the son of Haim (L1)")
        for p in (self.family / "records").glob("*.csv"):
            self.assertNotRegex(p.read_text(encoding="utf-8-sig"), r"(?:PL|[A-Z])\+\w", p.name)
        self.assertEqual([p.name for p in (self.family / "records/inbox").iterdir()], ["done"])

    def test_built_files(self):
        self.assertIn("No problems found", self.built)
        self.assertIn("No problems found", run(self.tool, "check"))
        cards = {p.name: p.read_text(encoding="utf-8") for p in (self.family / "people/cards").iterdir()}
        self.assertIn("## מאומת", cards["I2 דב אדלר.md"])
        self.assertIn("## סביר או חזק, לא מאומת", cards["I4 חיים אדלר.md"])
        self.assertIn("6 בפברואר 1936", cards["I2 דב אדלר.md"])
        self.assertIn("Witness at the wedding", (self.family / "people/outside the tree/N1 לב סטון.md").read_text(encoding="utf-8"))
        events = (self.family / "pages/life events.html").read_text(encoding="utf-8")
        self.assertIn("דב אדלר", events)
        self.assertIn("לב סטון", events)
        self.assertNotIn("מינה אדלר", events)          # not known to have died
        self.assertIn("data:image", (self.family / "pages/gravestones.html").read_text(encoding="utf-8"))
        self.assertIn("Who was Haim's wife?", next((self.family / "written reports").glob("*Adler*")).read_text(encoding="utf-8"))
        where = list(csv.DictReader(io.StringIO((self.family / "people/who was checked where.csv").read_text(encoding="utf-8-sig"))))
        self.assertIn("nothing found (R1)", next(r for r in where if r["ID"] == "I2")["gravez"])
        self.assertIn("1 FAMC @C1@", (self.family / "people/family tree.ged").read_text(encoding="utf-8"))

    def test_only_changes_are_written(self):
        f = self.copy()
        self.assertIn(" 0 were written", run(f / "records/records.py", "build"))
        batch(f, "one change", changes=[{"Table": "people.csv", "Row": "I3", "Column": "Hebrew name", "Old value": "מינה אדלר", "New value": "מינה אדלר לבית כץ", "Why": "a contract"}])
        run(f / "records/records.py", "merge")
        self.assertIn("1 moved to earlier versions", run(f / "records/records.py", "build"))
        self.assertTrue(list((f / "earlier versions").rglob("I3 מינה אדלר.md")))
        self.assertIn("No problems found", run(f / "records/records.py", "check"))

    def test_commands(self):
        self.assertIn("אבא של דב אדלר (I2) [לא מאומת] אבא של טל אדלר (I1)", run(self.tool, "kin", "I4"))
        self.assertIn("4 (3 מאומתים, 1 לא מאומתים)", run(self.tool, "status"))
        self.assertIn("people.csv: I5", run(self.tool, "next"))
        self.assertIn("Adler", run(self.family / "sources/famsearch.py", "names", "adler"))

    def test_inbox(self):
        f = self.copy()
        new = lambda t: [{"Source ID": "S+1", "Title": t, "Read": "no", "Weight in the tree file": "0"}]
        batch(f, "a", sources=new("from a"))
        batch(f, "b", sources=new("from b"))
        batch(f, "draft c", sources=new("not ready"))
        run(f / "records/records.py", "merge")
        self.assertEqual([(r["Source ID"], r["Title"]) for r in rows(f, "sources.csv")][2:], [("S3", "from a"), ("S4", "from b")])
        before = (f / "records/sources.csv").read_bytes()
        bad = {"old value": dict(changes=[{"Table": "sources.csv", "Row": "S1", "Column": "Year", "Old value": "1999", "New value": "1937", "Why": "x"}]),
               "own number": dict(sources=[{"Source ID": "S9", "Title": "x", "Read": "no", "Weight in the tree file": "0"}]),
               "points nowhere": dict(sources=new("x"), leads=[{"Lead ID": "L+1", "People": "I+7", "What was found": "x", "Status": "open"}]),
               "breaks a rule": dict(sources=[{"Source ID": "S+1", "Title": "x", "Read": "maybe", "Weight in the tree file": "0"}])}
        for name, tables in bad.items():
            batch(f, name, **tables)
            self.assertIn("nothing was added", run(f / "records/records.py", "merge", name, ok=False), name)
        self.assertEqual((f / "records/sources.csv").read_bytes(), before)
        (f / "records/.writing").touch()
        self.assertIn("Another run", run(f / "records/records.py", "merge", ok=False))

    def test_planted_mistakes(self):
        mistakes = {
            "used 2 times": ("sources.csv", 1, dict(Source_ID="S1")),
            "is not in people.csv": ("couples.csv", 0, dict(Wife="I99")),
            "S77 is not in sources.csv": ("facts.csv", 0, dict(Sources="S77")),
            "'Sources' is empty": ("facts.csv", 0, dict(Sources="")),
            "cannot be read": ("facts.csv", 0, dict(Date="31 FEB 1905")),
            "Date EDTF should be": ("facts.csv", 1, dict(Date="1971")),
            "verified when its confidence is Good": ("parent links.csv", 2, dict(Unverified="")),
            "does not match C1": ("parent links.csv", 0, dict(Parent="I4")),
            "under 12 at the birth": ("facts.csv", 3, dict(Date="1910", Date_EDTF="1910")),
            "facts about the death do not agree": ("people.csv", 1, dict(Living="living")),
            "mentions F99": ("leads.csv", 0, dict(What_was_found="See F99")),
            "needs 'How the search was tested'": ("searches.csv", 0, dict(How_the_search_was_tested="")),
            "is not a Key": ("searches.csv", 0, dict(Site="somewhere")),
            "the original was changed": ("documents.csv", 0, {"SHA-256": "0" * 64}),
            "the picture is missing": ("gravestones.csv", 0, dict(Picture_file="other.png")),
            "identity number": ("people.csv", 0, dict(Notes="number 1234" + "56782")),
            "'Proof of sending'": ("letters.csv", 0, dict(Status="sent")),
            "other families are visible": ("photos.csv", 0, dict(May_be_shared="yes", Other_families_visible="yes")),
            "people.csv says M": ("people.csv", 2, dict(Sex="M")),
            "'Exact words' is empty": ("findings.csv", 0, dict(Exact_words="")),
        }
        for words, (table, n, values) in mistakes.items():
            f = self.copy()
            self.edit(f, table, n, **values)
            self.assertIn(words, run(f / "records/records.py", "check", ok=False), words)
        f = self.copy()
        (f / "gravestones/stone.png").unlink()
        self.assertIn("the picture is missing", run(f / "records/records.py", "build", "--all", ok=False))
        f = self.copy()
        card = f / "people/cards/I2 דב אדלר.md"
        card.write_text(card.read_text(encoding="utf-8") + "by hand", encoding="utf-8")
        self.assertIn("differs from the tables", run(f / "records/records.py", "check", ok=False))

    def test_nothing_private_in_the_template(self):
        names = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split("\0")
        for name in filter(None, names):
            path = REPO / name
            if path.is_dir():                       # the website submodule has its own check
                continue
            self.assertNotRegex(name, r"(?i)\.(ged|pdf|jpe?g|png|zip|xlsx?|docx?)$")
            text = path.read_text(encoding="utf-8-sig")
            for what, pattern in {"an address": r"[\w.+-]+@[\w-]+\.[a-z]{2,}", "a path of one computer": r"/(?:Users|home)/\w",
                                  "a private link": r"claude\.ai/(?:artifact|code/session)|cmsg[_]", "a long number": r"(?<![\w.])\d{9}(?!\w)"}.items():
                found = re.search(pattern, text)
                self.assertIsNone(found, f"{name} holds {what}: {found and found.group()}")
            if name.startswith("template/records/") and name.endswith(".csv"):
                self.assertEqual(len(list(csv.reader(io.StringIO(text)))), 1, name + " must be empty")


if __name__ == "__main__":
    unittest.main()
