# How to research and check

For any agent working here. [AGENTS.md](AGENTS.md) says how to record things and what is private or off limits, and it wins where the two differ. This page covers how to look, how to read a record, and how to test a conclusion. It needs no installed tools.

A family story is often true at heart, while its year and details have shifted. Test each part by itself: what fits, what does not, what is open.

## 1. Choose what to work on
1. **Weakest link first.** In `records/parent links.csv`, take the lowest confidence that has the most ancestors behind it.
2. **Go sideways.** When a person's own records do not name the parents, look at brothers and sisters. The best ones are the one who died last and the one with no children. Do not assume two siblings had the same mother.
3. **Write down what would settle it** before you search: which record, and what it would have to say.

## 2. Search
1. **Test the search first** with a name you know is there. If it does not find it, the outcome is `not searched`.
2. **Try every form of the name:** first names before and after immigration, older surnames alone, maiden name, with and without a title, first name and surname swapped, every script. `python3 -I sources/famsearch.py names NAME` lists the forms we know. Ages in old lists can be 7 to 9 years off.
3. **Say how far you got.** "Nothing found" needs the pages, years and spellings that were really covered. An index that is silent does not prove that the record does not exist.
4. **Match on two details besides the name,** such as the father's name and an age, place or certificate number. A name alone is a lead.

How to use each site is in `sources/catalogue.csv`. A burial card is typed by a clerk: read the stone, or say that you did not.

## 3. Read a record
1. **Read the image,** not only the index or the machine text. Enlarge it until single letters are clear.
2. **Copy first, interpret second.** Write the words as they stand, including errors. Mark a doubtful word `[?]` and a lost one `[unreadable]`. Never fill a gap from what the tree says.
3. **Keep apart what the record states and what you conclude.** A child listed under a couple is in their household. Unless the record says "daughter of", the mother is a conclusion. Check whether the wife could be a later wife.
4. **Watch the columns.** Clerks put the first name in the surname column, skip a name, or shift a row. Compare with the rows above and below.
5. **Uncertain letter:** compare it with the same letter on the same page, and the name with the list of surnames of the community.
6. **Hebrew stones:** copy line by line. Work out the year letter by letter, convert the whole date with a calendar tool, and check the weekday if the stone gives one. A title such as Levi or Cohen on a stone is what the family wrote, not proof of descent.

## 4. Before a new person or parent link goes in
All four are needed. If one is missing, it is a lead.
1. The exact words of the record, in `Exact words` of the finding.
2. Two details besides the name that tie the record to our person.
3. Possible ages: the parents' ages at the birth, and the gaps between children.
4. **A second reader who tries to break it.** Give a fresh agent the claim and the record, but not your reasoning, and ask it to prove the claim wrong. Do not say what we hope to find. Write the result in `Second reader`. If it can prove it wrong, lower the confidence and write why.

Use the same second reader for "we searched all of it".

**If two records may be two people with one name,** put every record of that name in one table and look for something one person could not have done. Leave some undecided if they are.

## 5. Blind check
This tests whether a record says what we believe it says. Run it on a new key record, after about the first 50 links, and after every large batch of changes.

1. **Choose without favouring easy cases.** Take every link that rests on a saved image, or draw by lot and note how.
2. **Prepare copies** outside this folder, with neutral names such as `1.png`. Crop out captions. On lists, keep several neighbouring rows so that the target is not given away.
3. **Use fresh readers,** at least two for each image. A different model is better than the same one twice. Each reader sees only the images and the question. Spread records of one family across readers.
4. **Ask a neutral question.** Never include a name, a date or a yes-or-no question. Use this text:

   > Copy every row or line exactly as written, in the original letters. Mark doubtful words [?] and lost ones [unreadable]. Do not guess. Then list (a) each family relationship that the record states outright, with the words that state it, and (b) each one you would only conclude from the layout or order, with how sure you are. Say what in the record is odd or inconsistent.

5. **Do not change a reading after comparing.** Compare each one with the tables and give one result per link:
   - `confirmed`: the record states it, and every reader read it so
   - `supported`: the record fits, but the link is a conclusion
   - `unreadable`: the readers could not read the part that matters
   - `disagrees`: a reader read something else. Enlarge the word, look at it again, and keep both readings
6. **Then record it.** Lower a confidence that the record does not carry. Save the result and the raw answers of the readers in `written reports/blind checks/`, with the numbers for each result and what was not tested. Keep only our own family's rows.

A round that corrects nothing in a large sample is suspicious: check that the question did not give the answer away. A blind check tests reading. It does not prove that the clerk was right, or that the person in the record is ours.

## Where these came from
Ideas only; nothing was installed. [autoresearch-genealogy](https://github.com/mattprusak/autoresearch-genealogy) (blind check, weakest link, siblings, same name), [family-genealogy-skill](https://github.com/lioryasur/family-genealogy-skill) (neutral packets, Israeli burial societies), [family-research-kit](https://github.com/gadyma/family-research-kit) (IGRA, Gravez), [jewish-genealogy-kit](https://github.com/Lipskerov/jewish-genealogy-kit) (critic round), [genealogy-evidence-pipeline](https://github.com/ryanwisth/genealogy-evidence-pipeline) (quotes, two details), [Open-Genealogy](https://github.com/DigitalArchivst/Open-Genealogy) (Hebrew stones).
