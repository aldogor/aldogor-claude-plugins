---
name: aldogor-project-setup
description: >-
  Scaffolds a new project the user's way: required files, research tree, a CLAUDE.md that holds the project's state, development-or-research choice, private GitHub repo. Use when the user asks to create or set up a project or repository ("new project", "nuovo progetto", "scaffold", "aldogor-project-setup", "git init"). Putting an existing project in order is aldogor-tidy's.
---

# Aldogor-project-setup

Every new project starts the same way; this skill carries the checklist so no session reinvents it. The two questions it must ask before scaffolding, in this order: is this a development project or a research project; may the repository ever become public. Never skip to the scaffold without the answers.

## Required files, any project

- `.gitignore` including at least: `.env`, `__pycache__/`, `.DS_Store`, `*.log`
- `.gitattributes` holding `* text=auto`, so that a file rewritten with other line endings does not show as changed and "git status clean" means what it says
- in a project whose code reads secrets or keys, `.env` holds them and is never committed, and `.env.example`, committed, lists the same names with placeholders; a project that reads none has neither
- `README.md`: first paragraph must be able to stand alone as the repo description; then one line per top-level entry, saying what it holds
- `git init`, first commit after the skeleton exists; rename the branch to `main` before any push

## Research-project structure

For research projects (protocols, papers, reviews, data work), the base tree:

```
project/
├── docs/         # working documents: protocol, note, drafts, deliverables
├── literature/   # sources: bibliography.json tracked, their PDFs and texts local
├── archive/      # frozen copies sent to others, superseded versions, imported chat history
├── CLAUDE.md     # the project's state, ending with what is open
└── README.md
```

When the project has data (analyses, extractions, datasets), add the data subtree; do not create it empty for a writing-only project:

```
├── data/
│   ├── raw/          # original data, never modified
│   └── processed/    # cleaned/transformed data, tidy
├── scripts/          # analysis code
└── outputs/          # results, figures, tables
```

Processed data is tidy: one table per file, one observation per row, one variable per column, one value per cell, plain CSV with a codebook next to it (variable, type, unit, allowed values, source); the scripts that produce it are the transformation log.

Literature: one flat folder, `literature/` (`docs/literature/` in a development repository whose research side lives in `docs/`), managed with the literature script of aldogor-research (`scripts/literature.py`, described in its references/literature.md). `bibliography.json`, a CSL JSON array that Pandoc reads as it is, is the record and the only file of the folder git tracks; each source's `<key>.pdf` and `<key>.md` stay local (`.gitignore`: `literature/*` and `!literature/bibliography.json`), because publishers' PDFs and their text cannot be passed on and a committed file stays in the history. Keys are `Surname_Year`, with b and c for a second and third work of the same author and year. The first source added creates the folder and its `.gitignore` lines.

Frozen copies: working documents live in `docs/` without a date in the name; the moment a document is sent to others, a dated copy goes to `archive/` (`nota-progetto_v1_2026-07-14.md`) and is never edited; it is the base for the diff at the next send. A document whose home is Google Drive gets its dated copy in `archive/` at each milestone, as aldogor-drive describes. Superseded documents and the imported claude.ai history also live in `archive/`.

Development projects take their stack's layout (`src/`, `tests/`, `scripts/`, `docs/`, and the folders the stack itself brings: `public/` and `assets/` on the web, `app/` and `gradle/` on Android), with the research tree, where there is one, under `docs/`.

The names mean the same in every repository, and no repository needs them all. Units of work made of documents (an event, an application, a deliverable) are subfolders of `docs/`; when each unit carries its own code and outputs, they share one plural container in the root (`works/`, `services/`). Code sits at the level of what it serves: `scripts/` with `tests/` for the whole project, inside the unit for a unit, beside the document's assets for one document. A document is born in `docs/`; the root holds the files about the repository and those a tool reads there. Any other top-level folder or document gets one line, in README or CLAUDE.md, saying what it holds: what the project needs is described there, and what nobody can describe is drift. The conventions check of aldogor-handoff reports the folders and root documents that neither file describes.

## Development or research?

Ask explicitly: "Is this a development project or a research project?" A research project that also builds software (analysis pipelines, generators, an app attached to the study) takes the development toolkit; research is the default when the answer is unclear. The answer sets the plugins, described next, and the git practice written into CLAUDE.md (below), which becomes the shared one as soon as collaborators push to the repository.

Research projects load no development plugins.

Development projects get the toolkit at project scope, installed from the project directory and recorded in its `.claude/settings.json` (commit it):

```
claude plugin install security-guidance@claude-plugins-official --scope project
```

plus the language server that matches the stack, read from the files present: `package.json` or `tsconfig.json` means `typescript-lsp`, Python (`pyproject.toml`, `requirements.txt`, `*.py`) means `pyright-lsp`, both when both are there; a web front end also gets `frontend-design`. When the stack cannot be read, as in a new empty codebase, ask which languages the project will use. A language server needs its program on the PATH: check with `typescript-language-server --version` or `pyright-langserver --version`, and when it is missing give the user the one install command (`npm install -g typescript-language-server typescript`, `npm install -g pyright`). The committed settings file enables the plugins and installs nothing: each machine installs them for the folder (these commands, or the trust prompt for a collaborator), and a plugin enabled there with no install for the folder does not load, which the conventions check of aldogor-handoff reports.

## Project conventions to seed

State these in the project's CLAUDE.md so later sessions and tidy passes find them there:

- A repository kept local on purpose states that it has no remote and is never pushed.
- The git practice, one line that starts with `Git practice:` and names the project's kind, which aldogor-handoff applies at every close:
  - research: all work on `main`, committed as it consolidates;
  - development: `main` always passes its tests; each feature or fix gets its own branch (or the worktree the desktop app creates), merged into `main` when its tests pass and then deleted, locally and on the remote; a plan of several tasks runs one task at a time, each committed and reported before the next starts;
  - shared (collaborators may edit the repository): the development practice, with every branch reaching `main` through a pull request that the owner merges.
- In a project with a user interface, a change to a screen starts from a list of what the screen does today and ends with the user's walk through the running application against that list. Where screens have their own web addresses and the project has CI, the accessibility checks (axe and pa11y, at 320 px too) run there.
- Working files carry no date or version number in the name; a dated copy goes to `archive/` when a document is sent to others and is never edited afterwards.
- For projects with data: `data/raw/` is immutable; processed data is tidy CSV with a codebook; every transformation is a script.

## Project CLAUDE.md

Offer a starter CLAUDE.md with an opening paragraph (what the project is, in two or three sentences) and three sections: where authority lives (which document owns what, one line per authoritative document saying what it holds and when to update it, and one line for each document kept in Google Drive: its link, whether it is a Google file or a Word or Excel file, who edits it, and its home), the 3-5 rules easiest to break by accident, and the conventions above. A development project adds its own sections after these (data invariants, code patterns). The file ends with `## Open`: one line per open item with its state (open, in progress, or waits on what unblocks it), the next priority first, and the detail of a long item in a named document. It carries the decisions a session would otherwise act against, each with its reason in one line, and no inventory of the tree, which is the README's; the user's global rules are not restated, and a repository that collaborators join gets from aldogor-share only what the shared work needs. Keep it lean, since it loads into every session: facts and invariants, not tutorials.

A document lives where its next version is made. A text that colleagues co-write in Google Drive has its home there, and the repository keeps of it only the dated frozen copies in `archive/`; a document built by a script, from the bibliography or by the user's own rewriting keeps its home in the repository and sends Drive a compiled copy of each version. The aldogor-drive skill covers the work inside Drive.

## History from a claude.ai project (optional)

When the project continues work started in a claude.ai Project, its chats and memory block can be distilled into CLAUDE.md and the project's documents, and its knowledge documents kept in `archive/`, with a chat-export skill run where the claude.ai data export is kept, when the user has one. Offer it once, as a pointer.

## Visibility, decided once

Before the first commit, ask whether the repository may ever become public. Private forever (research, institutional, personal): CLAUDE.md is versioned with its open list. Public, or possibly public later: two repositories in sibling folders, each folder carrying its GitHub name as the desktop app's sidebar does. The product is `<project>-<kind>` (`-app`, `-map`, `-mcp`) and its private side is `<project>-lab`. One of the two is the source of truth, so ask which. Publication, for a project whose private part is large, mixed with the public one or holds personal data: the lab holds all the work and its whole history, and its CLAUDE.md holds the open list, and the public repository receives only what `.publishlist` at the lab's root lists, through the publish script of aldogor-share, which sets up the rest; it takes no pull requests, since the next publication would undo a merge made there. Open development, for a project that wants outside contributors and whose private part is the open list and notes: the public repository is the place of work, with its own history and pull requests, and the lab holds the notes and the archive. Nothing is copied between the two: a file created in the public folder is public, what must stay private is created in the lab, and an untracked `CLAUDE.local.md` in the public clone holds the open list and names the lab, while the tracked CLAUDE.md, which collaborators read, holds no open list. A repository kept local on purpose (identity data, credentials) has no off-machine copy: remind the user that it needs an offline backup, and write that in its README.

## GitHub

Once the first commit exists, ask whether to create the remote, unless the repository is local on purpose: a repository with no remote has no off-machine copy. Private repo with a one-sentence description, three to six topics (ecosystem, artifact type, domain) and the wiki disabled unless used, named `<project>-lab` when the project has a public side:

```
gh repo create <name> --private --source . --push --description "<one sentence: what it is, who it is for>" --disable-wiki
```

```
gh repo edit --add-topic <ecosystem> --add-topic <artifact-type> --add-topic <domain>
```
