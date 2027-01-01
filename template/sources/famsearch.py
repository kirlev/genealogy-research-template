#!/usr/bin/env python3
"""famsearch: search genealogy sources for this family research.

Commands
  jdc NAME [--exact] [--list "LIST NAME"] [--page N]   search the JDC Archives names index
  jdc-doc ID [--scan]                       one JDC list entry (a household); --scan saves the PDF
  register-get RECORD_ID URL_FILE           save an Israel State Archives scan (link comes from state_archives.js)
  register-find FILE.pdf NAME [NAME ...]    find names in a saved register, allowing for misread letters
  nli TEXT [--type archives|manuscripts|NEWSPAPER|images|books] [--page N]
  names NAME                                spellings to try, from records/spellings.csv

Every search, including one that finds nothing, is added to captures/search-log.csv,
and the raw answer is kept under captures/.  Python standard library only;
register-find also needs the pdftotext program (poppler-utils).
"""
import argparse, csv, datetime, json, os, pathlib, re, shutil, subprocess, sys, time
import urllib.error, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(os.environ.get("FAMSEARCH_OUT", HERE / "captures"))
JDC = "https://names.archives.jdc.org"
SPELLINGS = HERE.parent / "records" / "spellings.csv"
# JDC's terms bar tools that send more requests than a person could by hand,
# and bar harvesting. Keep these limits.
PACE = {"jdc": (6, 150), "nli": (2, 300)}  # seconds between requests, requests per day



def die(msg):
    sys.exit("famsearch: " + msg)


def log(source, query, hits, saved, note=""):
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "search-log.csv"
    new = not f.exists()
    with f.open("a", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        if new:
            w.writerow(["searched_at_utc", "source", "query", "results", "saved_as", "note"])
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
        w.writerow([now, source, query, hits, saved, note])


def save(source, label, data):
    d = OUT / source
    d.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    f = d / (re.sub(r"[^\w-]+", "_", label)[:60] + f"-{stamp}.json")
    # drop the temporary access codes the sites add to file links
    text = re.sub(r'\?sv=[^"\\]+', "", json.dumps(data, ensure_ascii=False, indent=1))
    f.write_text(text, encoding="utf-8")
    return str(f.relative_to(OUT))


def pace(source):
    """Wait between requests and stop at the daily limit, across separate runs."""
    gap, cap = PACE[source]
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / ".pace.json"
    try:
        state = json.loads(f.read_text())
    except (OSError, ValueError):
        state = {}
    today = datetime.date.today().isoformat()
    s = state.get(source, {})
    if s.get("day") != today:
        s = {"day": today, "n": 0, "last": s.get("last", 0)}
    if s["n"] >= cap:
        die(f"daily limit of {cap} requests to {source} reached; carry on tomorrow")
    wait = gap - (time.time() - s["last"])
    if 0 < wait <= gap:
        time.sleep(wait)
    s.update(n=s["n"] + 1, last=time.time())
    state[source] = s
    f.write_text(json.dumps(state))


def get(url, body=None, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "famsearch/1.0 (personal family research)", **(headers or {})})
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        host = urllib.parse.urlsplit(url).netloc
        if host == "api.nli.org.il" and e.code == 403:
            die("the National Library refused the key; check the network secret for api.nli.org.il (header X-Api-Key)")
        if host == "api.nli.org.il" and e.code == 500:
            die("the National Library's own search service failed; the key was accepted, so try again later")
        die(f"{host} answered {e.code} {e.reason}")
    except urllib.error.URLError as e:
        die(f"could not reach {urllib.parse.urlsplit(url).netloc}: {e.reason}")


def household(item):
    people = (item.get("data") or {}).get("persons") or []
    return [p.get("name", "") for p in people]


def jdc(a):
    pace("jdc")
    filters = {"collection": "", "location": "", "document_name": a.list or "", "ship_name": ""}
    d = json.loads(get(JDC + "/api/search", {"q": a.name, "page": a.page, "limit": 25, "filters": filters,
                                              "sort": "relevance", "exactSearch": a.exact}))
    hits, total = d["hits"]["hits"], d["hits"]["total"]["value"]
    f = save("jdc", a.name, d["hits"])
    log("JDC names index", a.name + (" [exact]" if a.exact else "") + (f" [{a.list}]" if a.list else "")
        + f" page {a.page}", total, f)
    print(f"{total} results, showing {len(hits)} (page {a.page}). Saved: {f}")
    shown = set()
    for h in hits:  # people listed together share a document, so show each document once
        p = h["_source"]
        for it in p.get("related_items") or []:
            if it.get("id") in shown:
                continue
            shown.add(it.get("id"))
            print(f"\ndoc {it.get('id')}  {it.get('document_name_label') or it.get('collection_name')}  "
                  f"list {(it.get('data') or {}).get('notes') or 'number not given'}")
            print("  " + ("; ".join(household(it)) or p.get("name", "")))


def jdc_doc(a):
    pace("jdc")
    q = urllib.parse.urlencode({"collection": "list", "id": a.id, "page": 1, "limit": 100})
    d = json.loads(get(f"{JDC}/api/document-people?{q}"))
    hits = d["hits"]["hits"]
    item = next((i for h in hits for i in h["_source"].get("related_items") or [] if str(i.get("id")) == a.id), None)
    if not item:
        log("JDC names index", "document " + a.id, 0, "")
        die(f"document {a.id} was not found")
    f = save("jdc", "doc_" + a.id, d["hits"])
    log("JDC names index", "document " + a.id, len(household(item)), f)
    data = item.get("data") or {}
    print(f"Document {a.id}: {item.get('document_name')}\nList dates {data.get('date')} to {data.get('to_date')}, "
          f"list numbers {data.get('notes')}\nSaved: {f}")
    for n in household(item):
        print("  " + n)
    if a.scan:
        files = item.get("digital_objects") or []
        if not files:
            die("no scan is offered online for this document")
        for n, o in enumerate(files, 1):
            pace("jdc")
            blob = get(JDC + "/api/proxy-pdf?url=" + urllib.parse.quote(o["url"], safe=""))
            if not blob.startswith(b"%PDF"):
                die("the scan did not come back as a PDF")
            p = OUT / "jdc" / f"doc_{a.id}_scan{n}.pdf"
            p.write_bytes(blob)
            log("JDC names index", f"scan of document {a.id}", 1, str(p.relative_to(OUT)), o.get("filename_disk", ""))
            print(f"Scan saved: {p.relative_to(OUT)} ({len(blob):,} bytes)")


def register_get(a):
    url = pathlib.Path(a.url_file).read_text().strip().replace("%25", "%")
    host = urllib.parse.urlsplit(url).netloc
    if host != "archive-media-bucket-prod-isa.s3.il-central-1.amazonaws.com":
        die(f"{host} is not the State Archives file store")
    blob = get(url)
    if not blob.startswith(b"%PDF"):
        die("the file is not a PDF; the link lasts one hour, so fetch a new one")
    d = OUT / "state-archives"
    d.mkdir(parents=True, exist_ok=True)
    f = d / (re.sub(r"[^0-9a-z]", "", a.record_id) + ".pdf")
    f.write_bytes(blob)
    log("Israel State Archives", "record " + a.record_id, 1, str(f.relative_to(OUT)),
        "https://www.archives.gov.il/details/" + a.record_id)
    print(f"Saved {f.relative_to(OUT)} ({len(blob):,} bytes)")


# Letters the machine reading of the typed registers mixes up, folded to one form.
FOLD = str.maketrans("שםןץףךהחדר", "סמנצפכחחרר", "׳״'\"-.,()")


BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")  # invisible direction marks


def fold(s):
    return s.translate(FOLD)


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def find_in_pages(pages, name):
    """Yield (page number, exact?, line) for lines that contain the name."""
    want = [fold(w) for w in name.split()]
    for n, page in enumerate(pages, 1):
        for line in page.splitlines():
            raw = re.split(r"[\s/]+", BIDI.sub("", line).strip())  # parents are typed father/mother
            words = [fold(w) for w in raw]
            left, ok = list(words), True
            for w in want:  # each word on the line can match only one word of the name
                hit = next((x for x in left if w == x), None) or next(
                    (x for x in left if len(w) >= 5 and distance(w, x) <= 1), None)
                if hit is None:
                    ok = False
                    break
                left.remove(hit)
            if ok:
                exact = all(w in raw for w in name.split())
                yield n, exact, " ".join(raw)


def register_find(a):
    if not shutil.which("pdftotext"):
        die("pdftotext is missing; install poppler-utils")
    r = subprocess.run(["pdftotext", "-layout", a.file, "-"], capture_output=True)
    if r.returncode:
        die("could not read the PDF: " + r.stderr.decode(errors="replace")[:200])
    pages = r.stdout.decode("utf-8", "replace").split("\f")
    for name in a.names:
        rows = list(find_in_pages(pages, name))
        log("saved register " + pathlib.Path(a.file).name, name, len(rows), "")
        print(f"\n{name}: {len(rows)} lines")
        for n, exact, line in rows[:a.max]:
            print(f"  page {n}{'' if exact else ' (near match)'}: {line[:200]}")
    print("\nThe machine reading is rough. Read the scanned page before accepting or ruling out a match.")


def nli(a):
    pace("nli")
    # The key travels in the X-Api-Key header, never in the address. Normally the cloud
    # environment's network secret for api.nli.org.il replaces this placeholder.
    head = {"X-Api-Key": os.environ.get("NLI_API_KEY", "placeholder")}
    p = {"query": f"any,contains,{a.text}", "output_format": "json",
         "items_per_page": 50, "result_page": a.page}
    if a.type:
        p["material_type"] = a.type
    d = json.loads(get("https://api.nli.org.il/openlibrary/search?" + urllib.parse.urlencode(p), headers=head))
    rows = d if isinstance(d, list) else d.get("records", [])
    f = save("nli", a.text, d)
    log("National Library of Israel", f"{a.text} [{a.type or 'all'}] page {a.page}", len(rows), f)
    print(f"{len(rows)} records on this page. Saved: {f}")
    for r in rows:
        def val(k):
            v = next((v for kk, v in r.items() if kk.rsplit("/", 1)[-1] == k), None)
            return "; ".join(str(x.get("@value", x)) if isinstance(x, dict) else str(x)
                             for x in (v if isinstance(v, list) else [v] if v else [])).split("$$Q")[0]
        date = val("non_standard_date") or val("date")
        print(f"  {val('title')[:150]} | {val('creator')[:50]} | {date} | {val('type')} | "
              f"{val('accessRights')} | {val('recordid')}")


def variants(name):
    n, out = name.casefold(), []
    with open(SPELLINGS, encoding="utf-8-sig", newline="") as h:
        for row in csv.DictReader(h):
            group = [x.strip() for x in [row["Name"], *row["Forms"].split(";")] if x.strip()]
            if n in (g.casefold() for g in group):
                out += [g for g in group if g not in out]
    return out


def names(a):
    v = variants(a.name)
    print("; ".join(v) if v else "No spellings are listed for that name yet. Add a row to records/spellings.csv through the inbox")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("jdc"); c.add_argument("name"); c.add_argument("--exact", action="store_true")
    c.add_argument("--list", help="the exact name of one JDC list"); c.add_argument("--page", type=int, default=1); c.set_defaults(f=jdc)
    c = s.add_parser("jdc-doc"); c.add_argument("id"); c.add_argument("--scan", action="store_true"); c.set_defaults(f=jdc_doc)
    c = s.add_parser("register-get"); c.add_argument("record_id"); c.add_argument("url_file"); c.set_defaults(f=register_get)
    c = s.add_parser("register-find"); c.add_argument("file"); c.add_argument("names", nargs="+")
    c.add_argument("--max", type=int, default=40); c.set_defaults(f=register_find)
    c = s.add_parser("nli"); c.add_argument("text"); c.add_argument("--type"); c.add_argument("--page", type=int, default=1); c.set_defaults(f=nli)
    c = s.add_parser("names"); c.add_argument("name"); c.set_defaults(f=names)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into head
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
