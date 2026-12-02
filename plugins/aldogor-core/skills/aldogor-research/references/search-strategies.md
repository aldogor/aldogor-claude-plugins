# Search strategies for systematic and scoping reviews

A method for building a new search strategy, or reviewing an existing one, the way an information specialist does, with every term decided on data and every number from an execution. It follows the Cochrane Handbook, chapter 4 and its technical supplement ([Lefebvre et al., 2024](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04)), the objective approach ([Hausner et al., 2012](https://doi.org/10.1186/2046-4053-1-19); [2016](https://doi.org/10.1016/j.jclinepi.2016.05.002)), the optimisation by Boolean differences of [Bramer et al. (2018)](https://doi.org/10.5195/jmla.2018.283), PRESS ([McGowan et al., 2016](https://doi.org/10.1016/j.jclinepi.2016.01.021)) and PRISMA-S ([Rethlefsen et al., 2021](https://doi.org/10.1186/s13643-020-01542-z)). Selection and deduplication are outside it.

## Who does what

Claude runs PubMed through the script, writes the lines for every other database, reads records and keeps the log. The user runs the lines on the subscription platforms and saves each platform's search history and export in `exports/`, from which Claude takes the counts and the registered queries. Claude runs the platforms itself in the user's browser, following `platforms.md`, only where the library has confirmed that the institution's licence allows an AI agent to search the platform: Scopus's terms bar automated tools that search or extract and admit AI tools only under conditions ([Elsevier, Scopus terms](https://www.elsevier.com/legal/elsevier-website-terms-and-conditions/elsevier-scopus-terms-and-conditions), sections 1.1 and 1.2), and the other vendors' terms bind the institution in the same way.

The user decides the eligibility of the records Claude marks as doubtful, reads the records a narrowing would drop (see "Deciding a term"), and has the strategy peer reviewed by a librarian. The reviewers stay responsible for every judgement Claude makes or suggests, and the review reports Claude's part in the slot "AI use" of `search-templates.md`, as the joint position statement of Cochrane, Campbell, JBI and the Collaboration for Environmental Evidence asks ([Flemyng et al., 2025](https://doi.org/10.11124/JBIES-25-00480)).

## Choosing the databases

Every review searches a core set: MEDLINE through PubMed, Embase, and one multidisciplinary index, Scopus or Web of Science. No single database finds all the included studies of a review, and in [Bramer et al. (2017)](https://doi.org/10.1186/s13643-017-0644-y) Embase, MEDLINE and Web of Science with Google Scholar reached the best recall across 58 reviews, while subject databases added included studies only when the topic was theirs. Google Scholar cannot be rerun reproducibly or exported in full, so it is searched among the supplementary sources, with its first 200 to 300 results screened ([Haddaway et al., 2015](https://doi.org/10.1371/journal.pone.0138237)).

A subject database joins the core set when the review's field is its own (CINAHL for nursing and allied health, APA PsycInfo for behaviour, attitudes and psychometric instruments, IEEE Xplore or the ACM Digital Library for computing, CENTRAL for trials) and the known records show what it adds: its known-records line tells which known records it holds, and a database that holds known records the core set lacks enters. The second multidisciplinary index enters on the same test. With few known records absence proves little, so the reason written for each database gives both the count and the field. The protocol lists the databases with their reasons before the search.

Four rules hold throughout, because each answers a failure seen in strategies built by reasoning or by language models ([Wang et al., 2023](https://doi.org/10.1145/3539618.3591703) found that 55-66% of the MeSH terms ChatGPT generated do not exist):

- a heading enters a strategy only after its lookup in the thesaurus;
- a strategy is reported as it was run, with its date and count;
- a number in the log comes from an execution of the same session;
- a term proposed by reasoning, by a model or by another review enters only after its count has been run and its heading looked up; its records are read when it brings more than 200 of its own (Path 1, step 8).

## Materials

Everything lives in one folder for the review (in Claude Code, the project's own; intermediate files in the scratchpad):

- `strategy.txt`: one named line per concept block and a final line that combines them, in the format of `scripts/search_strategy.py` (its docstring). Each version that is tested is kept with its date.
- `known.csv`: the known eligible records, with the columns id (PMID or DOI), set, route (how the record was found) and label, and optionally doi and title, which spare the lookups of `known-lines` and `exports`.
- `log.jsonl`: every query the script sent, written by `--log`.
- `exports/`: each platform's export of the final result and its search history, named by database.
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

8. **Noise.** This step runs when the final line brings more records than the team will screen, a limit the user sets in the protocol; otherwise the strategy goes to step 9 as it stands. Run `unique --each` on every block: it gives the records each element alone brings into the final line. An element that brings 200 or fewer stays, because reading what a narrowing would drop costs as much as screening them. For an element that brings more, Claude reads a random sample of 20 of its unique records (`unique --term ... --read 0 --sample 20`, whose printed Wilson bound does not apply to this count) and counts those in which the element's word has a sense other than the block's concept (an ambiguous acronym, a word with another meaning in another field). At 15 or more of 20, more than half of all its unique records are in another sense (Wilson lower bound 53%), and the element is narrowed by the rule of "Deciding a term", which takes one line of the decision log. Elements are changed one at a time, with `unique --each` run again after each change, because two redundant elements each bring nothing alone and changed together lose records. Between two tested versions, `joint --old --new` lists the records the old one retrieves and the new one loses that no single change explains; they are read like the records a narrowing drops.

9. **Control queries.** Two kinds:
   - `control --query` with clearly relevant title words, limited to records entered in the last 6 to 12 months (`[crdt]`), where indexing has not arrived yet: it lists the records the strategy misses, each with the block that loses it.
   - `recall --known` on the development records, and the same with `--no-headings`, which shows how the free text alone treats records that will never be indexed (journals outside MEDLINE, records in process).

   Every eligible record found becomes a known record, and steps 6 to 9 repeat. The search stops when a round finds no new eligible record, or after three rounds. The number of rounds is reported, and a third round that still found eligible records is reported as a limitation.

10. **Freeze and gate.** Freeze the strategy (text, date, count). Run `recall` on the gate or validation records, with and without headings, and report:
    - retrieved over present in PubMed, with the Wilson interval, by set, by route and by indexing status;
    - each missed record with the block that loses it;
    - the records absent from PubMed, kept apart from those present and not retrieved.

    Then estimate the workload: Claude reads a random sample of 200 records of the final result, and the number needed to read is the reciprocal of the eligible share ([Bachmann et al., 2002](https://doi.org/10.1197/jamia.m1124)). It is reported as Claude's estimate. When the eligible share is low and no element reached the trigger of step 8, the records of the sample whose words carry another sense show the elements that bring noise together, which are narrowed together and tested with `joint`. Once the sealed records have been opened, a strategy changed to retrieve them reports its recall as "after revision", never as validation.

11. **Translation.** Translate the strategy for each database with the syntax of its platform (next section) and the heading table. Peer review comes before translation, as PRESS recommends. Claude first fills the PRESS form from its own reading (it is a pre-check, not a peer review), and the librarian then reviews the MEDLINE strategy. The pre-check runs in an agent that did not build the strategy, and both it and the librarian receive the decision log beside the strategy: a reviewer who does not see it asks again for the terms narrowed or left out on evidence.

12. **Supplementary searching.** Run the sources of the next section that the protocol lists.

13. **Report.** Report each strategy as run, with database, platform, date and count per line, the known records each database retrieved and the records only one database holds (`exports`), and fill the PRISMA-S table and the slot "AI use". `exports` matches records to compare the databases; the records counted in the PRISMA flow diagram come from the deduplication done in the review's reference manager or screening tool, which the review names with its method (in EndNote, [Bramer et al., 2016](https://doi.org/10.3163/1536-5050.104.3.014); in R, [CiteSource](https://github.com/ESHackathon/CiteSource) with ASySD, which also records which database each record came from), as PRISMA-S item 16 asks.

## Supplementary searching

Database searches miss records that other routes find, and Cochrane makes the reference lists of included studies mandatory (MECIR C30). The protocol lists the sources the review searches beyond the databases, and each is reported with its PRISMA-S item:

- **Citation searching.** Backward (reference lists) and forward (citing records) from the included records and the relevant reviews, reported as TARCiS asks: the seed records, the citation index used, the direction, the date and the number of records found ([Hirt et al., 2024](https://doi.org/10.1136/bmj-2023-078384)). OpenAlex gives the references and citing works of each seed (`OpenAlex:list_citations`), and [citationchaser](https://github.com/nealhaddaway/citationchaser) runs both directions on a list of seeds through Lens.org. PRISMA-S item 5.
- **Trials registers.** ClinicalTrials.gov and the WHO ICTRP when the review admits trials (MECIR C27). PRISMA-S item 3.
- **Grey literature.** Reports, theses and the websites of the organisations in the field, each with what was searched and how (MECIR C28). PRISMA-S item 4.
- **Preprints and proceedings.** For digital health and AI topics, medRxiv, arXiv and the proceedings of the field's conferences (ACM, IEEE), where much of the literature appears first. PRISMA-S item 4 or 7.
- **Google Scholar.** The search as run and the first 200 to 300 results screened, as stated in the protocol. PRISMA-S item 4.
- **Contacts.** Authors and experts asked for studies, with whom and when. PRISMA-S item 6.

The eligible records these routes find that the database searches missed are the ones that give the reported recall (Path 1, step 3).

## Updating the search

When the last search is more than 12 months (preferably six) from the intended publication, every source is searched again and the new records are screened (Cochrane 4.4.10; MECIR C37). Each strategy is rerun whole, without a date limit, and the new results are deduplicated against the first set, because records indexed late carry old dates ([Bramer and Bain, 2017](https://doi.org/10.5195/jmla.2017.183)). PRISMA-S item 12 reports how, and the log takes the dates of both runs.

## Scoping reviews

The JBI three-step search ([Aromataris et al., 2024](https://doi.org/10.46658/JBIMES-24-01), section 2.4.2) maps onto the method:

1. An exploratory search, usually in two databases, finds seed records, and their title and abstract words and index terms are harvested. These are Path 1, steps 2 to 6. Besides PubMed's harvest, the index terms and keywords of the seed records in the second database (Emtree, CINAHL Headings) are read from its export of the known-records line and enter the conceptual table.
2. The full strategy is built in the key database, checked against the seed records, and translated to the other databases. These are Path 1, steps 7 to 11.
3. Supplementary searching: grey literature, citation searching and handsearching (step 12 and the section above).

Grey literature carries more weight in scoping reviews, especially in emerging fields, and the protocol names the sites and the number of Google or Google Scholar results to screen.

## Path 2: reviewing an existing strategy

The output is what a librarian can check: numbered lines with counts, a filled PRESS form, and proposals with their measured effect. It is not a verdict.

1. Write the strategy into `strategy.txt` as it was run, one line per block. Run `run --strategy` and record each count and translation problem.
2. Look up every heading (`mesh` for MeSH, the platform's own thesaurus for the others).
3. Start from the doubts written by the reviewers or the librarians, one per PRESS element.
4. Build known records by independent routes (Path 1, step 2) if the review has none; this is usually most of the work.
5. Run `recall` with and without headings, the control queries, and `split` on each block. Run `unique` on the terms in doubt and read the records they bring.
6. For each proposed change, write the counts before and after, the records it gains or loses, and the eligible records among them.

## Deciding a term

Searches for reviews aim at sensitivity, with reasonable precision (Cochrane 4.4.3; MECIR C32), so elements are added on evidence and kept by default, and an element is changed only for the screening workload it adds.

- **Add** an element when a missed known record, a control query or `split` shows records the strategy misses that the element would find.
- **Keep** every element that brings 200 unique records or fewer, and every element with fewer than 15 of its 20 sampled records in another sense.
- **Narrow** an element with 15 or more: a narrower variant (a phrase, proximity, title only, another block's qualifier) is written into the block beside the element, in its own parentheses when it contains AND, and `unique --term` on the element then lists the records the narrowing would drop, all of them up to 200, or a random sample of 100 above that. Claude reads them first and the user after. The variant is adopted when neither reading finds an eligible or possible record and `recall --known` loses no known record; when a reading finds one, the variant is widened until it keeps that record, or the element stays. The decision log takes both readings and the records on which they disagree, so the review can report how far Claude's reading agreed with the user's. When a sample was read, `unique` prints the Wilson upper bound of the eligible records lost, as a share and as a number of records, and both go into the decision log. Records without an abstract (conference abstracts, letters, short reports) are often among the possible ones, and they carry the term only in their title: when the eligible and possible records lack an abstract, the title-only variant is the one that keeps them.
- **Remove** an element only as the furthest narrowing: when no variant separates its eligible records from the noise and the same reading of its unique records finds none eligible or possible.

A narrowing decided in PubMed applies in another database only after the same test there: the final line with the element, NOT the final line with the variant, gives the records it drops on that platform. The user exports them, and Claude and the user read them all up to 200, or a random sample of 100 drawn from the export with its seed recorded. In Embase and the citation indexes the same term brings conference abstracts and journals outside MEDLINE, so a narrowing that loses nothing in PubMed can lose records there.

## Translation to other databases

`translate --strategy` writes the free text of every line in the syntax of each platform below, numbered as the lines to run, and lists apart the headings to look up, the limits to set on the platform, and any group that needs a heading to keep its meaning, to be written by hand. The heading table carries each PubMed heading with its proposed Emtree, CINAHL or APA Thesaurus equivalent marked "to look up". Translation tools convert syntax but not headings: Polyglot attempts it, and MeSH to Emtree still has to be done by hand ([Clark et al., 2020](https://doi.org/10.5195/jmla.2020.834)). The Polyglot Search Translator ([sra-polyglot](https://github.com/IEBH/sra-polyglot)) gives a second translation of the free text to compare with that of `translate` when a line's syntax is in doubt. Syntax by platform:

| Platform | Heading | Free text | Proximity | Limits | Known records |
| --- | --- | --- | --- | --- | --- |
| Embase (embase.com) | `'term'/exp` exploded, `'term'/de` not | `('phrase' OR term*):ti,ab,kw` (kw: author keywords) | `NEAR/n` any order, `NEXT/n` in order | `[2020-2027]/py`, `[english]/lim` | `'10.xxxx/yyyy':do` |
| CINAHL (EBSCOhost) | `(MH "Term+")` exploded, `(MH "Term")` not, `MM` major | `XB ( ... )` title and abstract as one field (single-database searches), or `TI ( ... ) OR AB ( ... )` written in full | `Nn` any order, `Wn` in order | limiters on the page | by title phrase |
| APA PsycInfo (EBSCOhost) | thesaurus field `DE`; the explode form is read in the database's help | as CINAHL | as CINAHL | limiters on the page | by title phrase |
| Web of Science Core Collection | none (no thesaurus) | `TS=( ... )` (title, abstract, author keywords, Keywords Plus) | `NEAR/n` (no AND inside) | `PY=(2020-2027)` joined by AND to another field; language from the refine panel | `DO=( ... OR ... )` |
| Scopus | none | `TITLE-ABS-KEY( ... )`; `{exact phrase}` or `"loose phrase"` | `W/n` any order, `PRE/n` in order (no AND inside) | `PUBYEAR > 2019`, `LANGUAGE(english)` | `DOI( ... )` |

The table follows the vendors' help pages (Elsevier support for Embase and Scopus, EBSCO Connect, Clarivate's Web of Science help). Truncation needs at least three letters before `*` in Embase, EBSCO and Scopus. In EBSCO `#` marks one optional letter (`colo#r`), and a wildcard inside quotes is expanded. Wildcards and truncation differ between platforms and inside proximity (Cochrane technical supplement, section 3.8). Each translation checks the platform's own help on any point the table leaves open, and a line that the platform's search history shows rewritten is reported.

The limits in the table are examples of syntax. A limit enters a strategy only when the eligibility criteria set it, with the reason written in the protocol (Cochrane 4.4.5; MECIR C35; PRISMA-S item 9). A language criterion is applied at screening rather than as a limit, because a limit also drops the records whose language field is missing or wrong.

Each database is run in four steps:

1. The numbered lines, in order, each read back as the platform registered it before its count is taken: search boxes cut long queries without warning, and a cut query returns a plausible count.
2. The known-records line alone, by DOI where the table gives a field and by title phrase elsewhere, written by `known-lines --known` (DOIs in batches, and the title phrases of a random sample for EBSCOhost). A count lower than the number of known records means that some are absent from the database, or that a title phrase failed; the records the line does not find are listed.
3. The final line AND the known-records line, which gives the known records present and not retrieved.
4. The export of the final line (RIS, CSV, or the platform's text format), and the platform's search history as the platform saves or prints it, both in `exports/`. The search history is the record a librarian checks the log against.

The log takes the count of every line, the date, the platform and its version of any line it rewrote, and what the platform covered: the Web of Science editions and the years the subscription holds, whether the Embase search included MEDLINE records, and which EBSCOhost databases were searched together (PRISMA-S items 1 and 2). `exports NAME=FILE... --known known.csv` then compares the exports: the distinct records across databases, the records only one database holds, those each pair shares, and the known records each export holds. The known-records lines of step 2 keep apart the records absent from a database and those it holds but the strategy missed.

## The script

In Claude Code, `scripts/search_strategy.py` in this skill's folder runs every step above that has a public source (PubMed through E-utilities and MeSH), writes what is run on the subscription platforms (`translate`, `known-lines`), and compares their exports (`exports`). Its docstring and `--help` describe the commands. It needs `python -m pip install requests`. With `--log` every query goes into the log with its date and count. A free NCBI API key in the environment variable `NCBI_API_KEY` raises the rate limit. The tests run offline: `python -m pytest scripts/test_search_strategy.py`.

In claude.ai chat the script does not run. `PubMed:search_articles` gives counts, and `PubMed:get_article_metadata` gives records. The steps that need the MeSH lookup, the query translation or `unique` and `recall` are left for Claude Code, and the chat says which ones were not done.
