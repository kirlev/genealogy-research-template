# The tables

These tables hold everything we know. Cards, tree and pages are built from them. The rules are in [AGENTS.md](../AGENTS.md).

All tables are CSV files in UTF-8. Several values in one cell are separated by `; `. A source may carry a page: `S49 p. 81; S50`.

| Table | One row is | Number |
|---|---|---|
| `people.csv` | a person in the tree, with all names used | I |
| `couples.csv` | a couple | C |
| `parent links.csv` | one child and one parent, with confidence, reason and what is missing | |
| `facts.csv` | one thing known about one person. `I14-09` is a fact about I14 | I..-.. |
| `events.csv` | something that happened to several people, with date and place written once | E |
| `places.csv` | a place, with its names and map point | PL |
| `sources.csv` | a source, whether it was read, its exact words, where to get it | S |
| `findings.csv` | a conclusion, with reasoning, doubts, and what would change our mind | F |
| `leads.csv` | a possible relative or a place to look | L |
| `questions.csv` | an open question, in one of the trees | Q |
| `searches.csv` | a search that was made, also when it found nothing | R |
| `what the family told us.csv` | one statement by a relative, in their own words | T |
| `photos.csv` | one photograph and one person in it. The file is in `people/media` | |
| `people outside the tree.csv` | someone named in a source and not proven to be ours | N |
| `facts outside the tree.csv` | one dated thing about one of them, such as a wedding | N..-.. |
| `links outside the tree.csv` | a tie between two of them, in another family's tree | |
| `documents.csv` | an untouched original in `documents/originals`, with its fingerprint | D |
| `gravestones.csv` | a grave. Its picture is in `gravestones/` | G |
| `letters.csv` | a letter, form or request: draft, approved, sent, answered | M |
| `spellings.csv` | a name and all its forms | |

## Adding finds: the inbox
Do not type into the tables. Make a folder in `inbox/` named after your work, for example `inbox/gravez search, 3 March/`. Put in it only the tables you add to, with the same file names and the same header line.

- **New rows** are numbered with a plus: `S+1`, `F+1`, `N+1`, `PL+1`. Use the same mark wherever your batch points to that row. The merge gives the real numbers.
- **Facts** are numbered `I14-+1`. A fact about a new person is `I+1-+1`.
- **Changes to rows that exist** go in `changes.csv`, with the header `Table,Row,Column,Old value,New value,Why`. `Table` is the file name, `Row` is the number. For a parent link it is `child parent`, such as `I3 I1`. If the old value is no longer there, the merge refuses, because someone else changed it.
- While you are still writing, begin the folder's name with `draft`. The merge skips it.

Then run `merge`. A batch goes in whole or not at all. Afterwards it moves to `inbox/done/`, and the tables as they were are kept in `earlier versions/tables/`.

## Columns that need care
- **Date** uses the tree file's form: `6 FEB 1936`, `ABT 1905`, `BEF 1905`, `AFT 1949`, `BET 1913 AND 1916`, `FROM 1902 TO 1932`. **Date EDTF** says the same for computers: `1936-02-06`, `1905~`, `[..1905]`, `[1949..]`, `[1913..1916]`, `1902/1932`. The check says what it should be.
- **Event ID** in `facts.csv`: when it is filled in, leave date and place empty. They come from `events.csv`.
- **Unverified** is `yes` whenever the confidence of a link is not `Good`. **Kinship stated** is `yes` when a source states the kinship outright although the link is not `Good`: the line stays dashed, and the person counts as verified.
- **Living:** `deceased`, `living` or `unknown`. Treat unknown as living. Whoever has a death fact is `deceased`.
- **Group** in `people outside the tree.csv`: `A` no known relation, `B` a hint, `in the tree` after the person was added to `people.csv` (then fill in `In the tree as`).
- **Read** in `sources.csv`: `yes`, `partly`, `no`, `closed`.
- **Outcome** in `searches.csv`: `found something`, `nothing found`, `blocked`, `partly read`, `not searched`, `sent, waiting`. **Site** is a `Key` from `sources/catalogue.csv`.
- **Status** in `leads.csv`: `open`, `waiting for an answer`, `needs the family`, `name only, no link known`, `low priority`, `not ours`, `resolved`.
- **Status** in `letters.csv`: `draft`, `approved`, `sent`, `answered`, `refused`, `not sending`. A letter is `sent` only with a date of approval and a proof.
- **Share with relatives**, **May be shared**, **Short text in Hebrew**: for the family website. Nothing is shared unless it says `yes`.
- When you change your mind, keep the old finding, set its status to `replaced by F..` and say why in `History`.

## A new document
1. Put the untouched download in `documents/originals`, and its row in `documents.csv` with its fingerprint: `shasum -a 256 "file"`.
2. Add a row in `sources.csv`: details, exact words, our reading, a picture.
3. Ask first whether it is really our person. If that does not hold, it is a lead.
4. If it holds: finding, facts, parent links, the question it answers, the lead it closes.
5. Everyone else it names gets a row outside the tree.

## The program
It needs Python 3.9 or newer, and nothing else. Pictures on the gravestone page come out smaller when Pillow is installed.

| Command | What it does |
|---|---|
| `python3 -I records/records.py merge` | Puts the waiting batches into the tables |
| `python3 -I records/records.py build` | Builds the cards, tree and pages that changed, then checks the tables |
| `python3 -I records/records.py check` | Checks everything, also whether someone edited a generated file |
| `python3 -I records/records.py status` | The state of the research in one minute |
| `python3 -I records/records.py kin I7` | How I7 is related to the person at the centre |
| `python3 -I records/records.py next` | The next free numbers |
