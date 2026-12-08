# Screening: Claude as the second independent screener

Screening follows the practice of two independent screeners. The user, or the review team, screens every record; Claude screens the same records independently, with a rubric calibrated on the user's pilot and without seeing the human decisions; every disagreement goes to the user, whose decision is final. Claude never excludes a record on its own. The records arrive deduplicated from the review's reference manager or screening tool, with their count (`search-strategies.md`, step 8).

## Build the rubric test-first

1. Draft explicit scoring components from the eligibility criteria, each with a point range and anchors, e.g.: topic match 0-3, population 0-3, design eligibility 0-2, setting/scope 0-2; include threshold (e.g. ≥7 = include, 5-6 = borderline).
2. The user screens a pilot of 5-10 abstracts first (a mix of clear includes, clear excludes and borderlines), the ground-truth set.
3. Score the rubric against the set. For every disagreement show the per-component breakdown so the user sees why the rubric misjudged.
4. Iterate components/weights until the rubric excludes none of the user's includes and borderlines and agrees with at least 80% of the labels overall (a borderline score does not count as an error); report the agreement as counts, not only as a percentage.
5. Freeze the rubric with a version label. Cache all fetched abstracts locally (one JSON per corpus): a later rubric revision re-screens the cache for free, and the report lists exactly which papers changed status and why.
6. Known eligible studies (seeds, from the protocol or the user) are located in the deduplicated set: a seed missing from it is a search gap, a seed the rubric excludes is a rubric problem, and either stops the screening until it is fixed.

## Parallel batches (corpora over ~50 papers)

- Split identifiers into batches of 15-25; dispatch up to 5 parallel screening subagents in a single message.
- Each subagent prompt contains: the frozen rubric verbatim, its batch of IDs, the rate-limit spacing to apply (delay per request = number of parallel agents / endpoint rate limit, plus margin: e.g. 5 agents on a 2 req/s endpoint = 2.5 s + margin), and the instruction to return a JSON array of {id, per-component scores, one-line reason} and nothing else.
- Subagents never write tracking files; the main session owns all files, merges results into one table and computes each record's total and verdict from the frozen threshold with a few lines of code.
- After merging: reconcile counts (dispatched = returned; expected corpus = screened corpus) and re-dispatch gaps before reporting; a record whose call failed stays pending and is retried, never excluded by default.

## Reconciling the two screenings

Claude's verdicts are compared with the user's record by record. Each disagreement goes to the user with Claude's per-component scores and reason, a borderline of Claude's counts as a disagreement, and the user's decision is recorded with it.

## Reporting (PRISMA-ready)

The screening report states: counts at each stage (deduplicated → screened → included, with one exclusion reason per record, the first criterion it fails in the protocol's order, so that the tallies add up to the excluded count); the agreement between the two screenings as counts, and how many disagreements the user resolved each way; the rubric version and threshold; the pilot agreement reached before screening; and any papers whose status changed across rubric revisions. The queries and dates of the searches come from the search log. Claude's screening goes into the slot "AI use" of `search-templates.md`.
