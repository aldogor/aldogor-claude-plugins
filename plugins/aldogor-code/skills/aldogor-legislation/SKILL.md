---
name: aldogor-legislation
description: >-
  Reads Italian state law (Normattiva) and EU law (EUR-Lex) at their official sources through the OpenLex connector, in Claude Code and on claude.ai, as in force on a given date, with the link to cite. Use when the user asks what a law, decree or regulation says, whether an article is in force or was amended or repealed, which version applied on a date, how a directive was transposed into Italian law, or to check the legal references of a document ("aldogor-legislation", "cosa dice la legge", "è ancora in vigore", "testo vigente", "verifica i riferimenti normativi", "cita il decreto", "D.Lgs.", "DPR", "legge regionale", "DGR", "BUR Piemonte", "recepimento della direttiva", "Normattiva", "EUR-Lex").
---

# Aldogor-legislation

Legal text is read at its source and at the date that matters, and quoted from what was read: the article as in force on the document's date, or today for current advice, with the link that opens the same version. The reader is the OpenLex connector, the same on both surfaces: `OpenLex:it_search`, `OpenLex:it_article`, `OpenLex:eu_lookup`, `OpenLex:eu_text`, `OpenLex:eu_transpositions`, `OpenLex:eu_search`, and `OpenLex:smoke`, which makes one live request to each source when one of them seems to fail. Where the connector is not at hand, or a source fails, the act is named with where it is published and reported as not read, never quoted from memory.

## What the sources cover

| Source | Acts | Version by date |
|---|---|---|
| Normattiva | State acts published in the Gazzetta Ufficiale: laws, legislative decrees, decree-laws, DPR, DPCM, ministerial decrees | any article as in force on a date |
| EUR-Lex | Regulations, directives, decisions; the national measures that transpose a directive | the consolidated version that applies on a date |

Regional laws (Piedmont's included, on Arianna) and bulletin acts (DGR and DD on the BURP), ministerial circulars and notes, the agreements of the Conferenza Stato-Regioni, a health authority's own deliberations and case law are in neither. For such an act, name where it is published (Arianna, the region's bulletin, the ministry's site, statoregioni.it) and say that it was not read.

## Checking the legal references of a document

1. List each reference with the date it must hold on: the document's date, a deadline, or today.
2. Read each article at that date with `OpenLex:it_article` or `OpenLex:eu_text`. Check that it says what the document makes it say, that the version shown covers the date, and whether it was amended or repealed: Normattiva marks inserted or replaced text with `(( ))` and writes ARTICOLO ABROGATO.
3. For a directive, `OpenLex:eu_transpositions` names the Italian measures, and `OpenLex:it_search` finds them on Normattiva.
4. Report each reference with what it says, the source and the date it was read at, and any mismatch, then cite it in the form of [references/citing.md](references/citing.md).

## Pitfalls

- Normattiva's resolver ignores the region in a regional URN and returns the state act with the same number, so a regional act is never read or linked through Normattiva.
- EUR-Lex title search matches words of the title in Italian, and broad words time out: search by number when it is known, or narrow by type and dates.
- An in-force flag that CELLAR does not record means unknown, not repealed: read the end of validity and the consolidated versions.
- A structured code may return no article at the default group: the next groups reach it.
