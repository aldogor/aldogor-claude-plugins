# Search strategies for systematic and scoping reviews

A method for building a new search strategy, or reviewing an existing one, the way an information specialist does, with every term decided on data and every number from an execution. It follows the Cochrane Handbook, chapter 4 and its technical supplement ([Lefebvre et al., 2024](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04)), the objective approach ([Hausner et al., 2012](https://doi.org/10.1186/2046-4053-1-19); [2016](https://doi.org/10.1016/j.jclinepi.2016.05.002)), the optimisation by Boolean differences of [Bramer et al. (2018)](https://doi.org/10.5195/jmla.2018.283), PRESS ([McGowan et al., 2016](https://doi.org/10.1016/j.jclinepi.2016.01.021)) and PRISMA-S ([Rethlefsen et al., 2021](https://doi.org/10.1186/s13643-020-01542-z)). Selection and deduplication are outside it.

## Who does what

Claude runs PubMed through the script and the databases behind a subscription in the user's own browser, through the institution's proxy, once the user has signed in, following `platforms.md`: it enters the lines, reads the counts, and looks headings up in each platform's thesaurus. It reads records and keeps the log. The user signs in, downloads or approves the download of each export, decides the eligibility of the records Claude marks as doubtful, and has the strategy peer reviewed by a librarian. Where Claude cannot reach the user's browser, the user runs the same steps from the lines Claude writes, and Claude enters the user's numbers in the log as theirs.

## Choosing the databases

Every review searches a core set: MEDLINE through PubMed, Embase, and one multidisciplinary index, Scopus or Web of Science. No single database finds all the included studies of a review, and in [Bramer et al. (2017)](https://doi.org/10.1186/s13643-017-0644-y) Embase, MEDLINE and Web of Science with Google Scholar reached the best recall across 58 reviews, while subject databases added included studies only when the topic was theirs.

A subject database joins the core set when the review's field is its own (CINAHL for nursing and allied health, APA PsycInfo for behaviour, attitudes and psychometric instruments, IEEE Xplore or the ACM Digital Library for computing, CENTRAL for trials) and the known records show what it adds: its known-records line tells which known records it holds, and a database that holds known records the core set lacks enters. The second multidisciplinary index enters on the same test. With few known records absence proves little, so the reason written for each database gives both the count and the field. The protocol lists the databases with their reasons before the search.

Four rules hold throughout, because each answers a failure seen in strategies built by reasoning or by language models ([Wang et al., 2023](https://doi.org/10.1145/3539618.3591703) found that 55-66% of the MeSH terms ChatGPT generated do not exist):

- a heading enters a strategy only after its lookup in the thesaurus;
- a strategy is reported as it was run, with its date and count;
- a number in the log comes from an execution of the same session;
- a term proposed by reasoning, by a model or by another review enters only after its records have been read.

## Materials

Everything lives in one folder for the review (in Claude Code, the project's own; intermediate files in the scratchpad):

- `strategy.txt`: one named line per concept block and a final line that combines them, in the format of `scripts/search_strategy.py` (its docstring). Each version that is tested is kept with its date.
- `known.csv`: the known eligible records, with the columns id (PMID or DOI), set, route (how the record was found) and label, and optionally doi and title, which spare the lookups of `known-lines` and `exports`.
- `log.jsonl`: every query the script sent, written by `--log`.
- `exports/`: each platform's export of the final result, named by database.
- The decision log and the PRESS and PRISMA-S forms, from `search-templates.md`.

## Path 1: building a new strategy

1. **Concepts.** Two or three blocks from the review question and the eligibility criteria. Outcomes and comparators stay out, because abstracts describe them poorly (Cochrane 4.4.2). Each block joins controlled vocabulary and free text with OR (Cochrane 4.4.4).

2. **Known records.** Gather the eligible records already known, each with the route that found it. There are two kinds of route:
   - *Independent of the vocabulary under test:* forward and backward citations of seed records, records named by experts, grey literature, and journals or tables of contents read in full for a fixed period. A search that uses only blocks other than the one under test counts as independent of that block: the AI block alone, limited to medical education journals and read in full, tests the competence and population blocks.
   - *Dependent:* the included studies of other reviews found with Boolean strings, and similar-articles links. These go to development, or are reported as a stratum of their own.

   Claude proposes the eligibility of each candidate on the protocol's criteria (eligible, possible, not eligible); the user decides the possible ones. A record judged "possible" counts as eligible in every later decision, because a framework or an instrument is often recognisable only in the full text.

3. **Development and validation.** With 40 or more eligible records from independent routes, a random split (seed recorded) keeps about a third sealed for validation, as in Hausner et al. (2012). With fewer, the split gives intervals too wide to read: even a strategy that retrieves all 15 of 15 has a Wilson lower bound of 80%. Then every independent record serves as a **gate**. The strategy must retrieve each of them, or the miss is explained, before the search runs. The recall that is reported comes later, from the review itself: the share of the included records found by citation searching, experts and grey literature that the database searches had retrieved.

4. **Objective harvest.** Run `fetch` on the development records and `background` twice: once for a random sample of PubMed of the same years, and once for a sample of the records that match the AI and population blocks without the third one, which is the noise the strategy must avoid. Then run `freq` against each sample. Following Hausner et al. (2012), terms in at least 20% of development records and at most 2% of the background are candidates. With fewer than 30 development records the table proposes terms and decides none.

5. **Conceptual harvest.** Collect, in a table beside the objective one:
   - the entry terms of each heading (`mesh`);
   - the free text of the strategies of related reviews, cited as prior work (PRISMA-S item 11);
   - spelling variants, British and American spellings, hyphenation and acronyms;
   - one list from a fresh agent given the criteria and two development records different from those the main session started from. Queries generated from different seed records retrieve more together than any one does alone ([Wang et al., 2025](https://arxiv.org/abs/2505.07155)).

   Every candidate keeps its source.

6. **Thesaurus.** Run `mesh` on every MeSH candidate: descriptor or entry term of which descriptor, year introduced, tree numbers, narrower descriptors, previous indexing. Then decide whether to explode it, comparing the exploded and unexploded counts. A heading introduced recently needs its previous indexing in the block too, because older records keep the old heading. For Emtree, CINAHL Headings and the APA Thesaurus, Claude fills the table of `search-templates.md` with the PubMed heading and a proposed equivalent, then looks each one up in the platform's own thesaurus and writes what it says (the heading as it exists, explode or not, scope).

7. **First strategy and checks.** Write `strategy.txt` and run it with `run --strategy`, which numbers each line with its count and reports what PubMed did not do as written:
   - a quoted phrase or heading not found;
   - a proximity search turned into a phrase search, which PubMed does silently when the phrase is truncated.

   Then test each block alone and each pair. Run `split` on every block with headings: the records retrieved only by headings show free text that is missing, and the records retrieved only by free text show headings that are missing (Bramer et al., 2018, step 11).

8. **Term by term.** For each element whose worth is in doubt, run `unique --term` to get the records only that element brings. Claude reads them on the eligibility criteria, all of them up to 200 records, or a random sample of 100 above that. The decision follows the rule of the next section and takes one line of the decision log. Elements are removed one at a time, with `unique --each` run again after each removal, because two redundant terms each have a unique contribution of zero and removed together lose records. Between two tested versions, `joint --old --new` lists the records the old one retrieves and the new one loses that no single removed or narrowed element explains; they are read like unique records.

9. **Control queries.** Two kinds:
   - `control --query` with clearly relevant title words, limited to records entered in the last 6 to 12 months (`[crdt]`), where indexing has not arrived yet: it lists the records the strategy misses, each with the block that loses it.
   - `recall --known` on the development records, and the same with `--no-headings`, which shows how the free text alone treats records that will never be indexed (journals outside MEDLINE, records in process).

   Every eligible record found becomes a known record, and steps 6 to 9 repeat. The search stops when a round finds no new eligible record, at most three rounds, and the number of rounds is reported.

10. **Freeze and gate.** Freeze the strategy (text, date, count). Run `recall` on the gate or validation records, with and without headings, and report:
    - retrieved over present in PubMed, with the Wilson interval, by set, by route and by indexing status;
    - each missed record with the block that loses it;
    - the records absent from PubMed, kept apart from those present and not retrieved.

    Then estimate the workload: Claude reads a random sample of 200 records of the final result, and the number needed to read is the reciprocal of the eligible share ([Bachmann et al., 2002](https://doi.org/10.1197/jamia.m1124)). It is reported as Claude's estimate. Once the sealed records have been opened, a strategy changed to retrieve them reports its recall as "after revision", never as validation.

11. **Translation.** Translate the strategy for each database with the syntax of its platform (next section) and the heading table. Peer review comes before translation, as PRESS recommends. Claude first fills the PRESS form from its own reading (it is a pre-check, not a peer review), and the librarian then reviews the MEDLINE strategy. The pre-check runs in an agent that did not build the strategy, and both it and the librarian receive the decision log beside the strategy: a reviewer who does not see it asks again for the terms removed on evidence.

12. **Report.** Report each strategy as run, with database, platform, date and count per line, the known records each database retrieved and the records only one database holds (`exports`), and fill the PRISMA-S table.

## Path 2: reviewing an existing strategy

The output is what a librarian can check: numbered lines with counts, a filled PRESS form, and proposals with their measured effect. It is not a verdict.

1. Write the strategy into `strategy.txt` as it was run, one line per block. Run `run --strategy` and record each count and translation problem.
2. Look up every heading (`mesh` for MeSH, the platform's own thesaurus for the others).
3. Start from the doubts written by the reviewers or the librarians, one per PRESS element.
4. Build known records by independent routes (Path 1, step 2) if the review has none; this is usually most of the work.
5. Run `recall` with and without headings, the control queries, and `split` on each block. Run `unique` on the terms in doubt and read the records they bring.
6. For each proposed change, write the counts before and after, the records it gains or loses, and the eligible records among them.

## Deciding a term

Each element's records are read on the eligibility criteria, and the element is then kept, narrowed or removed:

- **Keep** it when its unique records include an eligible or possible one.
- **Narrow** it when they include an eligible record among much noise: a narrower variant (title only, a phrase, proximity, another block's qualifier) is tested with `unique` and kept if it preserves the eligible records. Records without an abstract (conference abstracts, letters, short reports) are often among the possible ones, and they carry the term only in their title: when the eligible and possible records lack an abstract, the title-only variant is the one that keeps them.
- **Remove** it when a full reading of its unique records finds none eligible.
- **Remove it and write the limit** when a sample of 100 finds none: `unique` prints the Wilson upper bound of the eligible records lost (up to about 4% of the unique records), which goes in the decision log.

## Translation to other databases

`translate --strategy` writes the free text of every line in the syntax of each platform below, numbered as the lines to run, and lists apart the headings to look up, the limits to set on the platform, and any group that needs a heading to keep its meaning, to be written by hand. The heading table carries each PubMed heading with its proposed Emtree, CINAHL or APA Thesaurus equivalent marked "to look up". Translation tools convert syntax but not headings: Polyglot attempts it, and MeSH to Emtree still has to be done by hand ([Clark et al., 2020](https://doi.org/10.5195/jmla.2020.834)). Syntax by platform:

| Platform | Heading | Free text | Proximity | Limits | Known records |
| --- | --- | --- | --- | --- | --- |
| Embase (embase.com) | `'term'/exp` exploded, `'term'/de` not | `('phrase' OR term*):ti,ab,kw` (kw: author keywords) | `NEAR/n` any order, `NEXT/n` in order | `[2020-2027]/py`, `[english]/lim` | `'10.xxxx/yyyy':do` |
| CINAHL (EBSCOhost) | `(MH "Term+")` exploded, `(MH "Term")` not, `MM` major | `XB ( ... )` title and abstract as one field (single-database searches), or `TI ( ... ) OR AB ( ... )` written in full | `Nn` any order, `Wn` in order | limiters on the page | by title phrase |
| APA PsycInfo (EBSCOhost) | thesaurus field `DE`; the explode form is read in the database's help | as CINAHL | as CINAHL | limiters on the page | by title phrase |
| Web of Science Core Collection | none (no thesaurus) | `TS=( ... )` (title, abstract, author keywords, Keywords Plus) | `NEAR/n` (no AND inside) | `PY=(2020-2027)` joined by AND to another field; language from the refine panel | `DO=( ... OR ... )` |
| Scopus | none | `TITLE-ABS-KEY( ... )`; `{exact phrase}` or `"loose phrase"` | `W/n` any order, `PRE/n` in order (no AND inside) | `PUBYEAR > 2019`, `LANGUAGE(english)` | `DOI( ... )` |

The table follows the vendors' help pages (Elsevier support for Embase and Scopus, EBSCO Connect, Clarivate's Web of Science help). Truncation needs at least three letters before `*` in Embase, EBSCO and Scopus. In EBSCO `#` marks one optional letter (`colo#r`), and a wildcard inside quotes is expanded. Wildcards and truncation differ between platforms and inside proximity (Cochrane technical supplement, section 3.8). Each translation checks the platform's own help on any point the table leaves open, and a line that the platform's search history shows rewritten is reported.

Each database is run in four steps:

1. The numbered lines, in order, each read back as the platform registered it before its count is taken: search boxes cut long queries without warning, and a cut query returns a plausible count.
2. The known-records line alone, by DOI where the table gives a field and by title phrase elsewhere, written by `known-lines --known` (DOIs in batches, and the title phrases of a random sample for EBSCOhost). A count lower than the number of known records means that some are absent from the database, or that a title phrase failed; the records the line does not find are listed.
3. The final line AND the known-records line, which gives the known records present and not retrieved.
4. The export of the final line (RIS, CSV, or the platform's text format), saved in `exports/`.

The log takes the count of every line, the date, the platform and its version of any line it rewrote. `exports NAME=FILE... --known known.csv` then compares the exports: the distinct records across databases, the records only one database holds, those each pair shares, and the known records each export holds. The known-records lines of step 2 keep apart the records absent from a database and those it holds but the strategy missed.

## The script

In Claude Code, `scripts/search_strategy.py` in this skill's folder runs every step above that has a public source (PubMed through E-utilities and MeSH), writes what is run on the subscription platforms (`translate`, `known-lines`), and compares their exports (`exports`). Its docstring and `--help` describe the commands. It needs `python -m pip install requests`. With `--log` every query goes into the log with its date and count. A free NCBI API key in the environment variable `NCBI_API_KEY` raises the rate limit. The tests run offline: `python -m pytest scripts/test_search_strategy.py`.

In claude.ai chat the script does not run. `PubMed:search_articles` gives counts, and `PubMed:get_article_metadata` gives records. The steps that need the MeSH lookup, the query translation or `unique` and `recall` are left for Claude Code, and the chat says which ones were not done.
