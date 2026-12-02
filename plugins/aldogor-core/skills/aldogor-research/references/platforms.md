# Running the subscription platforms in the user's browser

Claude runs Embase, Scopus, Web of Science and EBSCOhost in the user's own Chrome (Claude in Chrome, `mcp__claude-in-chrome__*`), where the institution's sign-in lives. The start address of each platform through the institution's proxy is written in the project's CLAUDE.md. Each platform opens in a new tab; pages are read with `mcp__claude-in-chrome__get_page_text`, `mcp__claude-in-chrome__read_page` and `mcp__claude-in-chrome__javascript_tool`, and several runs go into one `mcp__claude-in-chrome__browser_batch`.

## Rules for every run

- **Sign-in.** Claude never types credentials. When a sign-in page appears (the institution's identity provider, Elsevier's or Clarivate's login), Claude stops, asks the user to sign in in that tab, and resumes after. The proxy session expires during long sessions, so the same happens again whenever a page falls back to the sign-in.
- **Lines as written.** Each line is entered exactly as the strategy file or the translation gives it. A line that needs changing is changed in the strategy file first, then run.
- **Read the query back.** Before reading a count, Claude reads the query as the platform registered it (Scopus repeats it under "Advanced query", Web of Science in the query preview, Embase and EBSCOhost in the search history) and compares it with the line sent. Search boxes cut long queries without warning, and a cut query returns a plausible count. A line the platform cannot take in full is run through another of its search forms, and the log says which.
- **Limits.** Only the limits the protocol sets; a limit a form presets is switched off.
- **Log.** Every run goes into the log with database, platform, date, the line as registered, the limits and the count, as PRISMA-S asks.
- **Observations.** Counts far from what was expected, or first titles that are noise, are reported in the chat; whether to change a line is the user's decision.
- **Exports.** The export of the final line is downloaded by the user, or by Claude after the user's yes for that download, and saved in the review's `exports/` folder.

## Platform by platform

**Scopus** (advanced search). The query box is an editable `div` that `mcp__claude-in-chrome__form_input` does not fill: `mcp__claude-in-chrome__javascript_tool` sets its `textContent`, sends an `input` event and clicks the search button, which also takes long combined queries. A quicker route is the results address with the URL-encoded query after `s=`. The count is in "N documents found", subject areas, document types and languages in the filter panel. `TITLE-ABS-KEY` also searches the index keywords, so counts run higher than PubMed's for the same terms.

**Web of Science** (Core Collection, all editions, advanced search). After the `TS=(...)` line is pasted, the box needs a real keyboard event (a space and a backspace), or the search does not start; the search button answers the second click. Alternatively `mcp__claude-in-chrome__javascript_tool` sets the textarea through the native value setter with an `input` event, then two clicks on Search. Count and registered query are in "N results from Web of Science Core Collection for:".

**Embase** (embase.com). On the quick search page the publication-year limit is preset and is switched off first. The first line goes into the quick search box, the next ones into the query box of the results page, sent with the search icon rather than Enter. The count is in "N results for search #k" and grows while the page loads, so it is read once "Loading results" has gone, or from the search history. When the tab is in the background screenshots fail and `mcp__claude-in-chrome__javascript_tool` still works. The "Source" filter (Embase, MEDLINE, both) shows Embase's own contribution.

**EBSCOhost** (CINAHL, APA PsycInfo). Advanced search, one database at a time unless the review states otherwise. Each line is entered whole in the first box and run; the search history lists every line as EBSCOhost registered it, with its count, and lines are combined there by their S numbers.

## What to read at each run

- The count.
- In Scopus and Web of Science, the first three or four subject areas with their counts.
- The first ten titles, with a short judgement of how many look relevant and what the noise is.
