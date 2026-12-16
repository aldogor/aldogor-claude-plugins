---
name: aldogor-handoff
description: >-
  Guides the user through the close of a working session and leaves the project in order: closes the threads the session left open and asks what the next session should put first, brings the project's state (its CLAUDE.md and open list) up to date, reviews the documents a later session reads first so that they agree with the work as it is, settles git (leftovers, commit, branch or worktree, sync with the remote, the push), and ends with a minimal continuation prompt. Use when the user says "aldogor-handoff", "handoff", "prompt per la prossima chat", "prepara il passaggio", "chiudi la sessione", "gimme next prompt", or is ending a long session that continues elsewhere.
---

# Aldogor-handoff

The close is a short sequence that the user walks through with you, in this order. Each step reports in a line or two what it did, gathers the questions it needs the user to answer, asks them together, and ends before the next begins. The continuation prompt comes last, once everything else is settled: the prompt is not the store, the documents are.

## 1. Open threads and the next priority

Before anything is written, list what the session leaves open: questions put to the user and never answered, decisions still pending, work started and not finished, requests the user made in this session that nobody started, things promised in the chat ("I'll check X"), and background tasks or agents still running. Each thread closes now if it can (answer it, finish it, or stop a task that is no longer needed); one that cannot close in this session becomes an open item, with what unblocks it. Running background work is waited for or stopped on the user's word, never left behind in silence.

When the user has not named the next priority in this session, ask in the same round what the next session should put first, with your recommendation drawn from the open items. The answer orders the open list and becomes the prompt's next task. A closed project has no next priority.

## 2. The state is current

In a repository, the project's CLAUDE.md is its state. Bring it current in final-state prose, with no session narrative:

- the decisions a later session would otherwise act against, each with its reason in one line; a decision that governs a document (a protocol, a plan) is written in that document, and CLAUDE.md points to it;
- `## Open`, the file's last section, edited in place: one line per open item with its state (open, in progress, or waits on what unblocks it), what closed removed, the threads of step 1 that stayed open added, and the user's priority first. An item that needs more than a line keeps its detail in a named document.

The evidence a report will need (counts, yields, search results, sources, options rejected after a check) goes in the project's own document that the report draws on: the protocol, the methods notes, the search log. The history and its reasons go in the commit messages of step 5.

In a claude.ai project, where the project keeps its state in Drive documents, update them through the connector; otherwise update the context file it already uses, with the reasons behind its decisions, since there is no git. A new state document is proposed to the user, not created.

What stays out: the conversation's history, preferences and standing rules, anything the documents already say, lists of files touched.

## 3. The documents agree with the work

The next session reads a few documents first and trusts them, so they have to describe the project as it now is. The pass covers the files the session created or changed, the project's CLAUDE.md and README, the state document, and the documents CLAUDE.md names as authoritative (its key files or its table of which document owns what). Each is read against the current state, looking for a path or a file that no longer exists, a line describing a decision since changed, two documents that say different things about the same fact, and a document that only repeats another.

The project also has to follow the conventions of the setup, which change over time. In Claude Code, `python <this skill's folder>/scripts/check_project.py`, run in the project, lists what the project breaks among them; the git state it reports is settled in step 4. It changes nothing; its other findings join the ones below.

- Safe fixes are applied directly: dead references, stale lines, contradictions where the session makes the current state clear, and small convention fixes (a `.gitignore` line, the practice line in CLAUDE.md).
- Renames, moves, merges, deletions, contradictions where it is unclear which side is current, and conversions that reshape the project (a literature folder to convert) go to the user as a short list, one line each with the reason, and wait for approval; what the user defers becomes an item of the open list.

**What the session added.** Files are born inside sessions, so the close reviews them: list the files new since the session began (committed during it or untracked), each with its proposed fate. The default is that its content joins the document that already owns it and the file is deleted; a file stays where no document owns its content and its folder is described in CLAUDE.md. The list joins the proposals above and waits for the same approval.

Dated frozen copies (in `archive/`), `data/raw/` and anything CLAUDE.md marks as historical are read, never edited. The review of a whole folder (naming, grouping, staleness across the tree) is aldogor-tidy's, in Claude Code: when this pass finds disorder that runs beyond what the session touched, offer it among the proposals, and on the user's yes run it before the git step.

## 4. Git

When the project is a git repository and the session can run commands, settle it in this order. The repository's CLAUDE.md names its git practice, and the steps apply it:

- research: all work on the main branch;
- development: each feature or fix on its own branch, merged into the main branch when its tests pass and then deleted;
- shared: as development, with every branch reaching the main branch through a pull request that the owner merges.

The closing edits to CLAUDE.md and the documents join the session's last commit when it is not yet pushed, and otherwise make one commit of their own, on the branch of the work they describe. Where work reaches the main branch through a pull request, they join its branch before the merge; when the merge has already happened, they go in a small pull request of their own.

Other rules the repository sets (no remote, who merges) hold too. Where no practice is named, propose the one that fits the project and write it into CLAUDE.md on the user's word.

1. **Leftovers.** From `git status`, `git stash list` and `git branch --merged`, list what is changed, untracked or stashed but is not the session's finished work, and the local branches already merged but not deleted, each with what it is. The user decides for each: commit it, keep it for later, or discard it; discarding waits for an explicit word, because it cannot be undone.
2. **Commit** the session's finished work, the updated documents included: one commit per completed task, its message in English, saying what changed and why, nothing secret and no `.env` staged.
3. **Branch or worktree.** If the session worked outside the main branch, the work lands as the practice says: merged once its tests pass, or through a pull request; work not ready stays on its branch, and the open list says so. After a merge, delete the branch with `git branch -d` (it refuses an unmerged one) and the worktree, and offer to delete the remote branch. In a worktree that the desktop app manages, its own sync with the base branch comes before any manual merge.
4. **Sync.** Fetch. If the remote has commits the local branch lacks, integrate them before pushing (a rebase in a repository only the user commits to, a merge or a pull request where the repository's rules say so) and report any conflict to the user instead of resolving it by guesswork.
5. **Push.** In a private repository of research practice, push what is not yet on the remote and say so. In a private repository where work reaches the main branch through a pull request, push the work branch, open its pull request and leave the merge to the user. In every other repository (development practice without pull requests, a public repository), say what is not yet on the remote and ask whether to push; the push waits for the answer.

## 5. The continuation prompt

Three to five lines in one fenced block, ready to paste, written once the steps above are done. The prompt names any rename or move the session made, and leaves the push out when the user pushes by hand:

1. What to read first, by name or path: CLAUDE.md, whose `## Open` ends it, and, if needed, one or two authoritative files.
2. Where the work stands, in one sentence.
3. The next task with its reason, taken from the priority the user gave in step 1: "I'm working on [larger goal]. The next step is [task] because [what it enables]." Then the rest of the open list, which the next session works through until each item is closed or waits on something outside it.

If the prompt needs more than five lines, the missing content belongs in the state documents.

The block closes the final reply, after every tool call of the turn: a client may fold away text written before a tool call, and the prompt would not reach the user. When work goes on after the prompt, the final reply of that work ends with the prompt again, brought up to date.
