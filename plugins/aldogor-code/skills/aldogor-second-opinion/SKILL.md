---
name: aldogor-second-opinion
description: >-
  Gets a second opinion from another model on a text, a design, a method, code or a deck, and sets it next to Claude's own view: Fable through the aldogor-second-opinion-fable agent by default, and Gemini through the Antigravity CLI, signed in with the user's own Google AI plan, when the user names it. Each reviewer returns a review, an alternative draft of signed prose in the text's register, or a language pass that rewrites only the wording of an agreed text; Claude gives its own view before reading theirs and applies nothing until the user chooses. For Gemini it replaces the manual loop of a context file and a prompt pasted into another chat. Use when the user asks for a second opinion, another model's view or draft, or an external review ("aldogor-second-opinion", "secondo parere", "second opinion", "chiedi a Fable", "what would Fable say", "senti Gemini", "consiglio esterno", "external review", "ask Gemini", "counsel"), or when Claude would otherwise prepare files and a prompt for the user to paste into another chat. Gemini receives copies of the files on Google's servers, so it runs only when the user names it, after the user approves the list of files.
argument-hint: "[gemini] [all] [what to look at]"
---

# Aldogor-second-opinion

| Reviewer | Runs through | What leaves the machine | When |
|---|---|---|---|
| fable | the aldogor-second-opinion-fable agent, inside this session | nothing beyond this session's own provider | by default, and on Claude's initiative where the user's instructions call for it |
| gemini | Antigravity CLI (`agy`, headless), on the user's Google AI plan, with the model the script sets as its default | the packet, to Google | when the user names it |

A request that names no model goes to Fable by the quick path. A request that names Gemini, or asks for all of them, goes by the packet path, and Fable joins it when named or with "all". The words the user typed after the command name the reviewers and what to look at; without them, the subject is what the conversation is working on. Where Antigravity cannot be installed, as in a claude.ai chat, Gemini is reached through its web app: step 1 is skipped, and the approved packet goes out by `export` and its reply comes back by `import` (end of step 5).

## The mode

**Review** for designs, plans, methods and protocols, code, analyses and decks, and any text the user wants critiqued. Each reviewer returns findings ranked by consequence, each tied to a place in the material, with the change it proposes.

**Alternative draft** for signed prose longer than a paragraph (a letter, an email, an abstract, a post, a note), in Italian or English, unless the user asks for a review. Each reviewer writes its own version from the idea the reader must take away, in the register of the genre, and states that idea in one line. A draft gives the user something to choose, which a list of corrections to Claude's text does not.

**Language pass** for an agreed text whose wording the user wants another model to write, when the user asks for it ("fallo rivedere a Gemini per la lingua"). The reviewer rewrites the wording only, in the register of the genre, and keeps every fact, request and commitment, the order of the points and the length; it adds nothing. The user gets one text, not a set to choose from.

## Fable: the quick path

1. Claude's own view comes first, in the chat, in the shape of the mode: findings ranked by consequence, or Claude's own draft with its idea in one line; a language pass has none, since the agreed text is already Claude's or the user's. The user has it at once, and it cannot borrow from Fable's.
2. Launch the aldogor-second-opinion-fable agent with a brief that stands alone, since the agent sees none of the conversation: the question and the mode; the files that matter, by absolute path (the agent reads them itself and edits nothing, so no copies are needed); the options already weighed; the constraints and the user's stated preferences; for prose, the reader and the genre, and that a draft or a language pass carries only the facts, requests and commitments of the source. Claude's own view stays out of the brief.
3. When the answer arrives, set it next to Claude's view as described under "What the user sees", and wait for the user's choice.

## Gemini: the packet path

The helper is `scripts/second_opinion.py` in this skill's folder; it holds no key, since the tool keeps its own sign-in.

### 1. The tool

Run `python scripts/second_opinion.py check`. A tool that is missing or signed out is reported with its install line. Installing and signing in are the user's steps, once, in their own terminal: `agy`, which opens the browser. A tool installed while the desktop app was open is found by Claude's sessions after the app restarts. When Gemini is unavailable, the user chooses between Fable in its place and Gemini's web app through `export`.

### 2. The packet

`python scripts/second_opinion.py new <scratchpad> <slug>` creates the run folder in the session's scratchpad and prints its path. The run folder holds `packet/`, which is what the reviewers see and their working folder, and `out/`, which they never see. Into `packet/`:

- `files/`: copies of the material, never the project's files themselves, and only what the review needs (the text, and what it cites or depends on). The script sends Gemini the whole packet as one message, with the text of every file in it, because Antigravity, run unattended, may use web search and nothing else: it can check a claim online but cannot read files, open pages or run commands; a Word, PowerPoint or PDF file therefore goes in as a Markdown extract, and an original that is not text stays out of the message and is reported as not sent. Personal data the review does not need (names of patients, colleagues, private addresses) is replaced in the copies by a role.
- The size, for a packet that goes through Antigravity: it passes Gemini about 190 KB of a message and silently drops the rest, so the whole packet, prompt and context included, stays under that, and `run` refuses a larger one and names the files that would not arrive whole. A long document goes in as the sections the question touches, a log as its entries that bear on it, and supporting documents as extracts; when the material itself is larger, each section goes out as a run of its own with the same prompt and context. `--dry-run` gives the size before the approval.
- `context.md`: who the material is for and what it must achieve; the genre and the register; what is settled and not to be reopened; and the user's writing rules that bear on the material, copied in full, since the reviewers read none of Claude's instructions.
- `prompt.md`: the template of the mode from [references/prompts.md](references/prompts.md), filled in for this material and written in the language of the text.

### 3. The user approves

Before anything runs, show the user the reviewers, the mode and every file in `packet/` with its size, and say that Gemini's copy goes to Google under the data settings of the user's own account. One approval covers this packet; a packet that changes is approved again. A confidential document (institutional correspondence, internal reports, anything with patient or staff data) goes out only when the user has named it for outside review in this session.

### 4. Claude's own view

Before any reviewer runs, write `out/own-view.md`: in review mode, Claude's findings in the shape the prompt asks of the reviewers; in draft mode, Claude's own draft with its idea in one line; a language pass needs none. Written now, it cannot borrow from the others, and `out/` sits outside the packet, so no reviewer sees it.

### 5. The run

Start `python scripts/second_opinion.py run <run>` in the background, since a long text takes minutes. The answer lands in `out/gemini.md` with its log next to it, and `out/run.json` records the status, the files left out of the message, and any packet file that changed during the run (Antigravity may write inside its working folder). An answer that quotes Antigravity's truncation marker is recorded as failed; any other answer that says the reviewer could not see the material counts as failed too, whatever its status. `--model gemini=<slug>` picks another Gemini model, whose slug carries its thinking level (`agy models` lists them; a higher thinking level for a long protocol), and `--dry-run` prints the command without running it.

When Fable joins, launch the aldogor-second-opinion-fable agent at the same time with a brief that points to `packet/` (prompt.md, context.md, files/) and not to `out/`, and save its answer as `out/fable.md`.

A reviewer that fails or times out is reported with its log, and the others go ahead.

**A reviewer on a web app.** When the user names a model that only its web app offers, `python scripts/second_opinion.py export <run>` writes the approved packet as one file, `out/packet-to-paste.md`, for the user to paste there, and `python scripts/second_opinion.py import <run> <reviewer> <file>` saves the reply the user brings back as `out/<reviewer>.md`, refusing one too short to be a review. The approval of step 3 covers the export as it covers a run.

## What the user sees

**Review.** One table of the points raised: the point, where in the material, who raised it (Claude, Gemini, Fable), and Claude's assessment of it (agree, or disagree with the reason). Points on which the reviewers contradict each other or Claude come first. A reviewer's claim of fact (a citation, a figure, a regulation) that the material does not confirm is marked as a fact to check. A packet file changed during the run is reported here.

**Alternative draft.** The drafts one after another, Claude's included, each headed by its reviewer and its idea in one line, then one line on what sets each apart, the sentences of each draft that read worse inside their paragraph than in the source, and what each draft adds that the source lacks (a fact, a request, a commitment), listed for the user to approve or strike.

**Language pass.** The reviewer's text, then each place where its wording changes what the source says, against the source, for the user to keep or revert.

On the packet path the answers stay in `out/` for the user to open. The user then chooses: which points to take, which draft, or a combination they describe. When the user asks for one merged version, Claude writes it and lists what it took from each reviewer and what it left out. Only then does Claude change the project's files. When the user remarks on a passage of a version taken as it is, Claude gives its reading and asks whether to rewrite the passage or send it back to the same reviewer, in the same chat of its web app or as a new run the user chooses.

## Quota

Each packet run counts against the user's plan (Antigravity requests on Google AI). One run per packet; a follow-up question goes to Claude in the session rather than to a new run, and a long deck can go out a section at a time.
