---
name: aldogor-share
description: >-
  Prepares a project repository for collaborators and checks it before anyone is invited: what git ignores or does not track (what will not be shared), secrets, personal data and local paths in the tree and in the whole history, and the project layer collaborators need (CLAUDE.md with the project's conventions, .claude/settings.json installing the shared plugins); publishes a repository's public version from its private one through an include-list. Use when the user asks to share a repository ("aldogor-share", "prepara il repo per la condivisione", "condividi il repo", "share this repo with collaborators"), before collaborators are invited, before a repository gets a public version, and when that version is published ("pubblica la versione pubblica", "publish the public repo").
---

# Aldogor-share

The work runs in rounds with the user, one section at a time. Nothing is committed without the user's word, and inviting collaborators on GitHub stays the user's step.

## 1. What stays on this machine

List what git will not send: `git status --ignored --porcelain` for ignored paths and `git ls-files --others --exclude-standard` for untracked ones, grouped by folder with sizes. Add the local Claude files (`.claude/settings.local.json`, `CLAUDE.local.md`, and the auto-memory of this project under `~/.claude/projects/`). For each group, name the `.gitignore` line that keeps it out and what the group is (raw data, outputs, environments, credentials). The user confirms each group, or moves it into the repository or into `.gitignore`.

## 2. What the history holds

A clone carries every commit, so the check covers the whole history as well as the current tree:

- secrets: `gitleaks git --redact` when gitleaks is installed (`winget install Gitleaks.Gitleaks` on Windows, `brew install gitleaks` on macOS, the release binary from its GitHub page on Linux), otherwise a search of every commit for keys, tokens, passwords and private keys, and every `.env` file ever added (`git log --all --diff-filter=A --name-only`);
- personal data: files under `data/` with identifiers, and email addresses, phone numbers or health data in documents;
- claude.ai chat exports ever committed;
- absolute local paths (`C:\Users\...`, `/Users/...`) in tracked files;
- large binaries.

For each finding the user chooses: accept it for these collaborators, remove it from the current tree only, rewrite the history before anyone clones (`git filter-repo`, which changes every commit id and needs a force push), or start a fresh repository from the current tree and keep this one private.

## 3. The project layer

Collaborators receive the repository's files and never the user's global instructions (`~/.claude`). The project layer gives them what the shared work depends on, and nothing that is only the user's way of working: the user's writing rules (no dashes, the user's voice) govern what the user signs, in the user's own passes, and stay in the user's own setup. With the user, write or update:

- `CLAUDE.md`, from what it already holds:
  - What the shared work needs, written by default: what the project is and where authority lives; the git practice line set to shared (a branch per piece of work, reaching `main` through a pull request); raw data read-only, and no value inferred where its source lacks it; secrets only in an ignored `.env`; in a literature folder, git tracks only `bibliography.json`. Where the repository enables the user's plugins, also the state convention their checks rely on: CLAUDE.md as the project's state, ending with the open list, which collaborators read and which therefore holds only shared work; commit messages as the history.
  - The project's own choices: what CLAUDE.md already states stays as the project chose it. Where it is silent, the user is asked, and the answer is written as the project's choice, which the group may change: the language of documents, commit messages and folder names; the citation format (a manuscript follows its venue); how commits are cut; the marker for a missing value; who merges pull requests.
  - CLAUDE.md travels with every copy of the repository, a public repository or a public cut included, so it holds conventions and pointers and never private context: names of people, study details and anything else not meant for publication stay in documents that remain internal.
- `.claude/settings.json`: the repository's whole Claude configuration, in one committed file: `extraKnownMarketplaces` with the public marketplace `aldogor-claude-plugins` (GitHub source `aldogor/aldogor-claude-plugins`, `"autoUpdate": true`) and `enabledPlugins` for the plugins the project's workflow needs, which the user chooses knowing that a plugin brings all its skills into collaborators' sessions, those carrying the user's own style included; collaborators install them by accepting the trust prompt. Claude Code leaves a third-party marketplace un-updated unless `autoUpdate` is on, so without it a collaborator keeps the version first installed; with it, new versions arrive in the background during a session, which then asks for `/reload-plugins`. No second, personal layer sits next to it. A `.gitignore` that excludes `.claude/` gets `!.claude/settings.json`.
- `.gitignore`: `.claude/settings.local.json`, `CLAUDE.local.md`, `.env` and the data that stays local.
- `README.md`: how to work in the repository, which for every collaborator means git and a branch per piece of work reaching `main` through a pull request; GitHub Free does not enforce reviews on a private repository, so the rule rests on the README and CLAUDE.md. For collaborators who work with Claude, a short section: install the GitHub CLI and sign in (`gh auth login`), accept the trust prompt, which installs the plugins, and find the conventions in CLAUDE.md; in a project with a literature folder, the clone holds only its `bibliography.json`, and Claude restores the texts with the literature script of aldogor-research: `fetch` for the open-access copies and the abstracts, `md` for the works without a DOI, then `collect` for the copies the collaborator downloads in the browser.

## 4. Publishing a public version

A repository with a public version is two repositories, as aldogor-project-setup sets them up: `<project>-lab` holds the work and its history, and the public `<project>-<kind>` receives only what `.publishlist`, at the lab's root, lists. `scripts/publish.py` in this skill's folder builds the public tree from the last commit, holds back the files that never go public (the list itself, JOURNAL.md, CLAUDE.local.md, a CLAUDE.md that holds the open list, `.env` files, personal settings, chat exports, raw data, literature texts), stops on a stale rule, a credential or a value from an ignored `.env` or `local.properties` (a variable that may be public gets a `public-value:` line in the list), writes into the sibling clone of the public repository and commits there; `--check` shows what would go and writes nothing.

With the user, write `.publishlist`: `target:` the sibling clone (`../<project>-<kind>`, since each folder carries its GitHub name), `check:` and `validate:` commands where the project has them, then one line per published folder or file, explicit paths before broad globs. A repository published another way (an exclude-list, a public branch or remote in the working clone) moves to this one: the paths it published become the include-list, its publishing tools stay private, and the public repository's next commit drops them. Each publication's message (`-m`) is as informative as any commit's: its subject names the change, with the version where there is one, and its body says what changed and why, since the public history is the only account its readers get; the script refuses a missing message, a commit hash, a merge line and a subject that is only names and versions. Pushing the public clone stays the user's step.

A public copy takes no pull requests, because the next publication would undo a merge made there. Two things say so, and the publish script stops when either is missing. On GitHub, pull requests are turned off on the public repository, on the user's word (`gh api -X PATCH repos/<owner>/<repo> -F has_pull_requests=false`). In the README, the contact table carries this row right after the Bug reports row, with the repository's own Issues link:

```
| Contributions | Welcome as [GitHub Issues](<issues link>), including proposed fixes. This repository is published from the project's private working repository, where changes are made, so it does not take pull requests; an accepted fix appears here with the next update. |
```

## 5. Close

Give the user a checklist: what is shared, what stays local, the history decisions, the files written. Commit on the user's word. Then the user invites the collaborators on GitHub; on a personal account's private repository, collaborators get write access.
