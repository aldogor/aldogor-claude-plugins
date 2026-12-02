# Templates for the search log, PRESS and PRISMA-S

Copied into the review's search folder and filled as the work proceeds (method in `search-strategies.md`).

## Known records

| id | set | route | label | eligibility (eligible, possible, decided by) | in PubMed | indexing status |
| --- | --- | --- | --- | --- | --- | --- |

Route names say how the record was found: `citation-forward:<seed>`, `citation-backward:<seed>`, `expert:<who>`, `grey:<site>`, `journal-read:<journal>:<period>`, `review-included:<review>`, `similar-articles:<seed>`.

## Decision log

One row per term or heading tested, in the order of the decisions. Counts come from `search_strategy.py` or from the platform, with the date of the run; a count the user ran is marked as theirs.

| date | database | block | element | source (objective, conceptual, thesaurus, prior review, agent, control query) | thesaurus lookup | unique records | sampled 20, in another sense | variant tested | records the variant drops | read (all or sample n) | eligible or possible (Claude) | eligible or possible (user) | records the two readings disagree on | upper bound lost (share and records) | known records lost | decision (add, keep, narrow, remove) | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Headings by database

The PubMed heading is the one looked up with `mesh`. The other columns hold a proposed equivalent marked "to look up" until the platform's thesaurus has been read: the heading as it exists, explode or not, scope.

| concept | MeSH (looked up) | Emtree | CINAHL Headings | APA Thesaurus |
| --- | --- | --- | --- | --- |

## Results by database

| database (platform) | coverage (editions, years, sources searched together) | date | final line count | known records present | known records retrieved | absent from the database | records only this database holds | run by | search history file |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## AI use

One row per task in which Claude made or suggested a judgement or ran a search, reported in the review's methods and under PRISMA-S item 7 (or item 8 for the strategies Claude ran), as the joint position statement on AI in evidence synthesis asks ([Flemyng et al., 2025](https://doi.org/10.11124/JBIES-25-00480)).

| task (terms proposed, eligibility of records read, platforms run, PRESS pre-check, translation) | model and version | dates | what it produced | checked by | how it was checked |
| --- | --- | --- | --- | --- | --- |

## PRESS 2015 pre-check

The six elements of the PRESS Evidence-Based Checklist ([McGowan et al., 2016](https://doi.org/10.1016/j.jclinepi.2016.01.021)), with the questions under each paraphrased. Claude's pre-check fills the third column; the librarian's peer review fills the fourth with "no revision", "revision suggested" or "revision required" and a comment.

| element | questions | pre-check (Claude) | peer review (librarian) |
| --- | --- | --- | --- |
| 1. Translation of the research question | Do the concepts match the question and its criteria? Are there too many or too few elements? Is the strategy too broad or too narrow, and is the number of records plausible? Are unusual choices explained? | | |
| 2. Boolean and proximity operators | Are AND, OR and NOT used correctly, and the parentheses nested correctly? Could NOT exclude relevant records? Would proximity or a phrase be better than AND, and is the distance right? | | |
| 3. Subject headings | Are the headings relevant? Are any missing, including earlier headings for older records? Are they too broad or too narrow, exploded where they should be, and is major focus justified? Are subheadings appropriate? Does every concept have both headings and free text? | | |
| 4. Text word searching | Are spelling variants, synonyms, acronyms and their full forms included? Is truncation placed and sized well? Are the terms specific enough, in the right fields? | | |
| 5. Spelling, syntax and line numbers | Are there spelling or syntax errors, or symbols from another interface? Do the lines combine correctly, with no orphan lines? | | |
| 6. Limits and filters | Are the limits and filters appropriate to the question and the database? Is a useful one missing, or one too broad or too narrow? Is each filter's source cited? | | |

## PRISMA-S

The 16 items of PRISMA-S ([Rethlefsen et al., 2021](https://doi.org/10.1186/s13643-020-01542-z)), paraphrased, with where the review reports each.

| item | what is reported | where |
| --- | --- | --- |
| 1. Database name | each database and its platform | |
| 2. Multi-database searching | the platform and every database, when several were searched together | |
| 3. Study registries | each registry searched | |
| 4. Online resources and browsing | websites and resources searched or browsed, and how | |
| 5. Citation searching | the references and citations examined, and how | |
| 6. Contacts | the authors, experts or manufacturers contacted | |
| 7. Other methods | any other method used | |
| 8. Full search strategies | every strategy exactly as run | |
| 9. Limits and restrictions | the limits used and why, or that none was used | |
| 10. Search filters | the published filters used, as published or modified, cited | |
| 11. Prior work | strategies adapted or reused from other reviews, cited | |
| 12. Updates | how the searches were updated | |
| 13. Dates of searches | the date of the last search of each strategy | |
| 14. Peer review | how the strategy was peer reviewed | |
| 15. Total records | the records found in each database and source | |
| 16. Deduplication | how duplicates were removed, and with which software | |
