# Search strategies for systematic and scoping reviews

How to build the search strategy of a review, or review an existing one, as the Cochrane Handbook describes it in chapter 4 ([Lefebvre et al., 2024](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04)), checked with PRESS ([McGowan et al., 2016](https://doi.org/10.1016/j.jclinepi.2016.01.021)) and reported with PRISMA-S ([Rethlefsen et al., 2021](https://doi.org/10.1186/s13643-020-01542-z)). Selection and deduplication are outside it.

## Who does what

Claude builds the PubMed strategy and runs it through the script, writes the lines for the other databases and keeps the search log. The user decides which records are eligible, runs the lines on the subscription platforms, saves each platform's export and search history in `exports/`, and has the strategy peer reviewed by a librarian. Claude runs the platforms itself in the user's browser, following `platforms.md`, only where the library has confirmed that the institution's licence allows an AI agent to search the platform: Scopus's terms bar automated tools that search or extract and admit AI tools only under conditions ([Elsevier, Scopus terms](https://www.elsevier.com/legal/elsevier-website-terms-and-conditions/elsevier-scopus-terms-and-conditions), sections 1.1 and 1.2), and the other vendors' terms bind the institution in the same way. The review reports Claude's part in the slot "AI use" of `search-templates.md`, as the joint position statement of Cochrane, Campbell, JBI and the Collaboration for Environmental Evidence asks ([Flemyng et al., 2025](https://doi.org/10.11124/JBIES-25-00480)).

Three rules hold throughout, because language models invent headings ([Wang et al., 2023](https://doi.org/10.1145/3539618.3591703) found that 55-66% of the MeSH terms ChatGPT generated do not exist):

- a heading enters a strategy only after its lookup in the thesaurus;
- every line is run, and reported as run with its date and count;
- a number in the log comes from an execution of the same session.

## Choosing the databases

Every review searches MEDLINE through PubMed, Embase, and one multidisciplinary index, Scopus or Web of Science, because no single database finds all the included studies of a review ([Bramer et al., 2017](https://doi.org/10.1186/s13643-017-0644-y)). A subject database joins them when the review's field is its own: CINAHL for nursing and allied health, APA PsycInfo for behaviour, attitudes and psychometric instruments, IEEE Xplore or the ACM Digital Library for computing, CENTRAL for trials. The protocol lists the databases with their reasons.

## Materials

Everything lives in one folder for the review (in Claude Code, the project's own; intermediate files in the scratchpad):

- `strategy.txt`: one named line per concept block and a final line that combines them, in the format of `scripts/search_strategy.py` (its docstring). Each version that is run is kept with its date.
- `known.csv`: the relevant records already known, with the columns id (PMID or DOI) and label, and doi and title where they are at hand.
- `log.jsonl`: every query the script sent, written by `--log`.
- `exports/`: each platform's export of the final result and its search history, named by database.
- The search log and the PRESS and PRISMA-S forms, from `search-templates.md`.

## Building a strategy

1. **Concepts.** Two or three blocks from the review question (PICO, or PCC for a scoping review). Outcomes and comparators stay out, because abstracts describe them poorly (Cochrane 4.4.2). Each block joins headings and free text with OR (Cochrane 4.4.4), and the final line joins the blocks with AND.

2. **Known records.** A test set of relevant records already known, from the protocol, the team, key reviews and a first exploratory search. The user confirms that each is eligible.

3. **Terms.** For each block:
   - the headings, each looked up with `mesh` (descriptor or entry term, year introduced, tree numbers, narrower descriptors, previous indexing) and exploded when its narrower headings belong to the concept; a heading introduced recently needs its previous indexing beside it, because older records keep the old heading;
   - the free text: synonyms, the headings' entry terms, spelling variants, acronyms and their full forms, with truncation;
   - the words and headings of the known records, read with `fetch`;
   - the free text of the strategies of related reviews, cited as prior work (PRISMA-S item 11).

4. **Run and test.** Write `strategy.txt` and run it with `run --strategy`, which numbers each line with its count and reports what PubMed did not do as written: a quoted phrase or heading not found, or a proximity search turned into a phrase search, which PubMed does silently when the phrase is truncated. Then run `recall --known`, which lists each known record in PubMed that the strategy misses, with the block that loses it. Each missed record is read with `fetch`, and the term that would find it is added to its block, or the log says why no term can. When the final line brings more records than the team can screen, Claude reads its first results, tightens the terms that bring records of another sense (a phrase, proximity, title only) and runs `recall` again; a change that loses a known record is undone. The strategy is ready when every known record in PubMed is retrieved or its miss is explained.

5. **Peer review.** Peer review comes before translation, as PRESS recommends. Claude first fills the PRESS form as a pre-check, in an agent that did not build the strategy and that receives the search log beside it; the librarian then reviews the MEDLINE strategy.

6. **Translation.** Translate the strategy for each database (next section).

7. **Supplementary searching.** Search the sources the protocol lists (section below).

8. **Report.** Report each strategy as run, with database, platform, date and count per line, and fill the PRISMA-S table and the slot "AI use". The records counted in the PRISMA flow diagram come from the deduplication done in the review's reference manager or screening tool, which the review names with its method (PRISMA-S item 16).

## Translation to other databases

`translate --strategy` writes the free text of every line in the syntax of each platform below, numbered as the lines to run, and lists apart the headings to look up, the limits to set on the platform, and any group that needs a heading to keep its meaning, to be written by hand. Headings do not translate: each PubMed heading goes into the heading table of `search-templates.md` with its Emtree, CINAHL or APA Thesaurus equivalent, which Claude looks up in the platform's own thesaurus ([Clark et al., 2020](https://doi.org/10.5195/jmla.2020.834)). Syntax by platform:

| Platform | Heading | Free text | Proximity | Limits | Known records |
| --- | --- | --- | --- | --- | --- |
| Embase (embase.com) | `'term'/exp` exploded, `'term'/de` not | `('phrase' OR term*):ti,ab,kw` (kw: author keywords) | `NEAR/n` any order, `NEXT/n` in order | `[2020-2027]/py`, `[english]/lim` | `'10.xxxx/yyyy':do` |
| CINAHL (EBSCOhost) | `(MH "Term+")` exploded, `(MH "Term")` not, `MM` major | `XB ( ... )` title and abstract as one field (single-database searches), or `TI ( ... ) OR AB ( ... )` written in full | `Nn` any order, `Wn` in order | limiters on the page | by title phrase |
| APA PsycInfo (EBSCOhost) | thesaurus field `DE`; the explode form is read in the database's help | as CINAHL | as CINAHL | limiters on the page | by title phrase |
| Web of Science Core Collection | none (no thesaurus) | `TS=( ... )` (title, abstract, author keywords, Keywords Plus) | `NEAR/n` (no AND inside) | `PY=(2020-2027)` joined by AND to another field; language from the refine panel | `DO=( ... OR ... )` |
| Scopus | none | `TITLE-ABS-KEY( ... )`; `{exact phrase}` or `"loose phrase"` | `W/n` any order, `PRE/n` in order (no AND inside) | `PUBYEAR > 2019`, `LANGUAGE(english)` | `DOI( ... )` |

The table follows the vendors' help pages (Elsevier support for Embase and Scopus, EBSCO Connect, Clarivate's Web of Science help). Truncation needs at least three letters before `*` in Embase, EBSCO and Scopus. In EBSCO `#` marks one optional letter (`colo#r`), and a wildcard inside quotes is expanded. Each translation checks the platform's own help on any point the table leaves open.

The limits in the table are examples of syntax. A limit enters a strategy only when the eligibility criteria set it, with the reason written in the protocol (Cochrane 4.4.5; PRISMA-S item 9). A language criterion is applied at screening rather than as a limit, because a limit also drops the records whose language field is missing or wrong.

Each database is run in three steps:

1. The numbered lines, in order, each read back as the platform registered it before its count is taken: search boxes cut long queries without warning, and a cut query returns a plausible count.
2. The known-records line written by `known-lines --known` (DOIs where the table gives a field, title phrases for EBSCOhost), alone and then joined by AND to the final line: the first gives the known records the database holds, the second those it holds and the strategy misses.
3. The export of the final line and the platform's search history, both in `exports/`.

The log takes the count of every line, the date, the platform's version of any line it rewrote, and what the platform covered: the Web of Science editions and the years the subscription holds, whether the Embase search included MEDLINE records, and which EBSCOhost databases were searched together (PRISMA-S items 1 and 2).

## Supplementary searching

Database searches miss records that other routes find, and Cochrane makes the reference lists of included studies mandatory (MECIR C30). The protocol lists the sources the review searches beyond the databases, and each is reported with its PRISMA-S item:

- **Citation searching.** Backward and forward from the included records and the relevant reviews, reported with the seed records, the citation index, the direction and the date ([Hirt et al., 2024](https://doi.org/10.1136/bmj-2023-078384)). `OpenAlex:list_citations` gives the references and citing works of each seed. PRISMA-S item 5.
- **Trials registers.** ClinicalTrials.gov and the WHO ICTRP when the review admits trials. PRISMA-S item 3.
- **Grey literature.** Reports, theses and the websites of the organisations in the field, each with what was searched and how. PRISMA-S item 4.
- **Preprints and proceedings.** For digital health and AI topics, medRxiv, arXiv and the proceedings of the field's conferences. PRISMA-S item 4 or 7.
- **Google Scholar.** The search as run and the first 200 to 300 results screened ([Haddaway et al., 2015](https://doi.org/10.1371/journal.pone.0138237)). PRISMA-S item 4.
- **Contacts.** Authors and experts asked for studies, with whom and when. PRISMA-S item 6.

## Updating the search

When the last search is more than 12 months from the intended publication, every source is searched again and the new records are screened (Cochrane 4.4.10). Each strategy is rerun whole, without a date limit, and the new results are deduplicated against the first set, because records indexed late carry old dates ([Bramer and Bain, 2017](https://doi.org/10.5195/jmla.2017.183)). PRISMA-S item 12 reports how, and the log takes the dates of both runs.

## Scoping reviews

The JBI three-step search ([Aromataris et al., 2024](https://doi.org/10.46658/JBIMES-24-01), section 2.4.2) follows the same steps:

1. An exploratory search in two databases finds the first relevant records, whose words and index terms feed the terms (steps 2 and 3).
2. The full strategy is built in the key database, tested, peer reviewed and translated (steps 4 to 6).
3. Supplementary searching, where grey literature carries more weight than in a systematic review, with the sites and the number of search engine results to screen named in the protocol (step 7).

## Reviewing an existing strategy

1. Write the strategy into `strategy.txt` as it was run and run it with `run --strategy`, recording each count and problem.
2. Look up every heading (`mesh` for MeSH, the platform's own thesaurus for the others).
3. Gather known records if the review has none, and run `recall --known`.
4. Fill the PRESS form, and write each proposed change with the counts before and after and the known records it gains or loses.

## The script

In Claude Code, `scripts/search_strategy.py` in this skill's folder runs PubMed through E-utilities and MeSH (`run`, `mesh`, `fetch`, `recall`) and writes what is run on the subscription platforms (`translate`, `known-lines`). Its docstring and `--help` describe the commands. It needs `python -m pip install requests`. With `--log` every query goes into the log with its date and count. A free NCBI API key in the environment variable `NCBI_API_KEY` raises the rate limit. The tests run offline: `python -m pytest scripts/test_search_strategy.py`.

In claude.ai chat the script does not run. `PubMed:search_articles` gives counts, and `PubMed:get_article_metadata` gives records. The MeSH lookup, the recall check and the translation are left for Claude Code, and the chat says which steps were not done.
