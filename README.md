# Git Sync Checker (GSC)

Updated: 2026-12-25 2220 CST

A PyQt6 desktop application that monitors whether your local git repositories are in sync with their remotes. Add any number of projects, see at a glance which ones need attention, and sync them with a single click.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![PyQt6](https://img.shields.io/badge/GUI-PyQt6-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Features

- **Multi-repo monitoring** — track any number of local git repositories from a single window
- **Most-recently-active list** — by default the list builds itself from the 15 most recently active repos under `~/Projects` (count and folders configurable)
- **Recent active GitHub repos** — View menu list of your 30 most recently pushed GitHub repos, highlighting those not cloned on this computer (needs the [GitHub CLI](https://cli.github.com/), logged in)
- **Color-coded status** — instantly see which repos are synced, ahead, behind, or diverged
- **One-click sync** — pull behind repos with a single button press (`git pull --ff-only`)
- **Dirty tree handling** — detects uncommitted changes and offers Stash → Pull → Restore workflow
- **Orphaned stash warning** — after each status check, repos with leftover stashes show a 📦 indicator with a tooltip directing you to the Git Info > Stash tab to review them
- **Git Info drill-down** — click any project name to open a dialog with 13 tabs covering every angle of a repo: overview strip, latest commit stat, full diff patch, unstaged changes, working-tree status, stash list, remotes, branches, tags, repo config, ASCII branch graph, interactive blame viewer, repo-wide grep search, and contributor shortlog
- **Get Help (Claude Code)** — ask Claude Code for diagnosis and fix suggestions on problematic repos
- **Sync history log** — persistent event log (sync attempts, dirty detections, user actions) viewable via History dialog
- **Zoom in/out** — scale the UI via View menu (`Ctrl++` / `Ctrl+-` / `Ctrl+0`) or `Ctrl+Mouse Wheel`; zoom level persists across sessions
- **Theme support** — five built-in themes (Dark, Light, Solarized Light, Dracula, GitHub) selectable via Edit > Preferences
- **Auto-refresh** — optional timed re-check interval, configurable in Preferences
- **Desktop integration** — `.desktop` file and XDG icon installation for Linux system menus

## Status Indicators

| Symbol | Meaning | Color |
|--------|---------|-------|
| ✓ In Sync | Local and remote are identical | Green |
| ↑ Ahead | Local has unpushed commits | Blue |
| ↓ Behind | Remote has new commits (Sync enabled) | Orange |
| ⇅ Diverged | Both sides have different commits | Red |
| ⚠ | Uncommitted local changes detected | Yellow |
| 📦 | Leftover stash(es) detected — may be from a failed sync | Tooltip |
| ❌ Error | Could not check repo (missing, no remote, etc.) | Grey |

## Installation

### Run from source

```bash
git clone https://github.com/juren53/git-sync-checker.git
cd git-sync-checker
./run.sh
```

`run.sh` will create a virtual environment, install dependencies, and launch the app.

### Build a standalone binary

Requires [PyInstaller](https://pyinstaller.org/):

```bash
pip install pyinstaller
pyinstaller git-sync-checker.spec
```

The compiled binary is written to `dist/git-sync-checker`. To install it:

```bash
cp dist/git-sync-checker ~/.local/bin/
```

### Build a Windows EXE

Some [GitHub releases](https://github.com/juren53/git-sync-checker/releases) include a prebuilt `git-sync-checker.exe`; check the release's assets, as the latest may not have one. To build it yourself, in PowerShell from the project folder:

```powershell
.\run.ps1                                   # first run creates venv\ and installs dependencies (close the app afterwards)
venv\Scripts\pip.exe install pyinstaller
venv\Scripts\pyinstaller.exe git-sync-checker.spec
```

This produces a single windowed executable, `dist\git-sync-checker.exe`, with the app icon and the CHANGELOG/README bundled in. The spec runs `generate_version_info.py` on every build, so the version shown under the EXE's **Properties > Details** always matches `__version__` in `git_sync_checker.py`.

The EXE keeps `config.json` and `sync_history.json` in the folder it runs from, so put it in a folder you can write to, and copy your existing `config.json` next to it to keep your settings.

### Desktop menu entry (Linux)

Copy the `.desktop` file and install the icon:

```bash
cp git-sync-checker.desktop ~/.local/share/applications/
```

Icons are installed to the XDG hicolor theme at standard sizes (16–256px) from `resources/icons/`.

## Usage

Launch the app from the system menu or from the terminal:

```bash
python git_sync_checker.py        # from source
git-sync-checker                  # compiled binary
```

### Which projects are shown

*New in v0.7.0.*

By default (**Most recently active** mode) GSC scans `~/Projects` for git repos that have a remote and shows the 15 most recently active, newest first. A repo's activity is the newest commit across its local branches and remote-tracking refs, and, when the GitHub CLI (`gh`) is available, its last GitHub push, so work pushed from another machine surfaces here too. The list is rebuilt on launch and on every refresh. Projects are named after their `origin` repo, not the local folder, so names match across computers; several clones of one repo are shown as `repo (parent/folder)`. Hover a project name to see its path and last-activity time.

Change the number of projects, the scan folders, or switch to a hand-maintained **Manual list** in **Edit > Preferences**.

### Adding and removing projects

- **Most recently active mode:** **Add Project** pins a repo (shown with 📌) so it always appears. **Remove** hides a repo from the list even when it is active; unhide removed repos in Preferences.
- **Manual list mode:** **Add Project** adds a repo to the list and **Remove** takes it off.
- Projects, pins and hidden repos are stored in `config.json` alongside the application.

### Syncing a behind repo

When a repo is behind its remote, the **Sync** button activates. Clicking it runs `git pull --ff-only`.

If the repo has uncommitted changes (⚠), a dialog offers:
- **Stash → Pull → Restore** — stashes changes, pulls, then pops the stash
- **Cancel** — abort the sync

### Viewing git details for a project

Click the **project name** (underlined) in any row to open the Git Info dialog for that repo. It shows:

- **Overview** — current branch, upstream tracking branch, HEAD short SHA, and remote origin URL
- **Latest Commit tab** — `git show --stat HEAD`: commit hash, author, date, message, and per-file change summary
- **Log (last 20) tab** — recent history in a columnar format: short hash, relative date, author, and subject
- **Git Show tab** — full `git show HEAD` patch output with file headers, `@@` hunks, and added/removed lines
- **Git Diff tab** — unstaged working-tree changes (`git diff`); shows `(no unstaged changes)` when the tree is clean
- **Git Status tab** — full `git status` output: branch tracking info, staged changes, unstaged changes, and untracked files
- **Git Stash tab** — stash entries (`git stash list`); shows `(no stashes)` when the stash is empty
- **Git Remote tab** — all configured remotes with fetch and push URLs (`git remote -v`)
- **Git Branches tab** — all local and remote-tracking branches with short SHA, tracking relationship, and latest commit subject (`git branch -a -vv`)
- **Git Tags tab** — all tags with their one-line annotation or commit message (`git tag -n`); shows `(no tags)` when none exist
- **Git Config tab** — repo-level configuration settings from `.git/config` (`git config --local --list`)
- **Git Log tab** — ASCII branch graph of the full repo history across all branches (`git log --oneline --graph --decorate --all`)
- **Git Blame tab** — interactive: enter any file path (pre-filled with the first file from HEAD), or click **Browse…** to pick a file from the repo; click Show to see the full `git blame` annotation — commit hash, author, date, and content per line
- **Git Grep tab** — interactive: enter a search pattern and an optional file glob (e.g. `*.py`) then click Search to run `git grep -n --heading` across the repo; results show filename headers with matching line numbers and content
- **Git Shortlog tab** — commit counts per author across all branches, sorted descending with email addresses (`git shortlog -sne --all`)

Use **Refresh** inside the dialog to re-query git without closing it.

### Finding a repo's remote URL from the command line

The **Overview** and **Git Remote tab** show a repo's remote URL. To get it from a terminal instead, run one of these inside the repo:

| Command | Output |
|---------|--------|
| `git remote -v` | All remotes with their fetch and push URLs |
| `git remote get-url origin` | Only the `origin` URL (handy in scripts) |
| `git config --get remote.origin.url` | Only the `origin` URL, read from the repo's config |
| `git remote show origin` | The URL plus branch tracking details (contacts the remote, so it needs a network connection) |
| `gh repo view --web` | Opens the GitHub repo page in your browser (needs the GitHub CLI) |

### Trouble-shooting examples

The [`trouble-shooting/`](trouble-shooting/) folder holds worked examples: Claude Code's analyses of real conditions GSC flagged, each with a diagnosis and the commands that fix it. If a repo shows ⚠ or ❌ and you're not sure why, look for a matching case here.

| Analysis | GSC condition |
|----------|---------------|
| [Git divergence](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-2026-12-11.md) | Local and remote each have commits the other lacks |
| [Git divergence, with prevention](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-With-Prevention-2026-12-11.md) | The same divergence, plus how to avoid it |
| [Git divergence, Sync button limits](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-Sync-Button-Limits-2026-12-27.md) | Diverged, and why GSC's Sync button (`--ff-only`) can't fix it |
| [Git divergence, several machines](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-Multi-Machine-2026-12-29.md) | One local commit, many remote; how to spot likely conflicts before rebasing |
| [Git divergence, review before push](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-Review-Before-Push-2026-12-19.md) | Diverged, with a local commit that may hold files you don't want to publish |
| [Git divergence, shown as Behind](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-Shown-As-Behind-2026-12-30.md) | GSC says "Behind", but the branch is both ahead and behind |
| [Git divergence, after a PR merge](trouble-shooting/REPORT-ANALYSIS_GSC-Git-Divergence-After-PR-Merge-2026-12-30.md) | A PR was merged on GitHub, then a local commit was made without pulling first |
| [Unrelated histories after a rewrite](trouble-shooting/REPORT-ANALYSIS_GSC-Unrelated-Histories-After-Rewrite-2026-12-13.md) | Diverged with no shared commits because the remote history was rewritten |
| [Unrelated histories, verify before reset](trouble-shooting/REPORT-ANALYSIS_GSC-Unrelated-Histories-Verify-Before-Reset-2026-12-13.md) | The same problem, plus how to check for and rescue local-only commits |
| [Dirty and behind, overlapping draft](trouble-shooting/REPORT-ANALYSIS_GSC-Dirty-Behind-Overlapping-Draft-2026-12-11.md) | Uncommitted changes plus incoming commits that contain the same work |
| [Behind, plus uncommitted deletions](trouble-shooting/REPORT-ANALYSIS_GSC-Behind-Plus-Uncommitted-Deletions-2026-12-29.md) | Incoming commits, plus tracked files deleted from disk |
| [Behind, plus untracked `.env`](trouble-shooting/REPORT-ANALYSIS_GSC-Behind-Plus-Untracked-Env-2026-12-13.md) | Incoming commits, plus a secrets file missing from `.gitignore` |
| [Behind, plus untracked files](trouble-shooting/REPORT-ANALYSIS_GSC-Behind-Plus-Untracked-Files-2026-12-30.md) | Incoming commits, plus unrelated untracked files |
| [Behind, but local looks in sync](trouble-shooting/REPORT-ANALYSIS_GSC-Behind-But-Local-Looks-In-Sync-2026-12-30.md) | GSC says "Behind", but local git looks up to date because it hasn't fetched |
| [Uncommitted file edit](trouble-shooting/REPORT-ANALYSIS_GSC-Uncommitted-File-Edit-2026-12-11.md) | A tracked file edited but not committed |
| [In sync, plus uncommitted notes](trouble-shooting/REPORT-ANALYSIS_GSC-In-Sync-Plus-Uncommitted-Notes-2026-12-19.md) | ⚠ caused by a new file and a related edit that belong in one commit |
| [In sync, plus uncommitted deletion](trouble-shooting/REPORT-ANALYSIS_GSC-In-Sync-Plus-Uncommitted-Deletion-2026-12-30.md) | ⚠ caused by a tracked file deleted but not committed |
| [Untracked temp folder: screenshot](trouble-shooting/REPORT-ANALYSIS_GSC-Untracked-Temp-Screenshot-2026-12-11.md) | ⚠ caused by an untracked `temp/` holding a scratch screenshot |
| [Untracked temp folder: duplicate file](trouble-shooting/REPORT-ANALYSIS_GSC-Untracked-Temp-Duplicate-File-2026-12-11.md) | ⚠ caused by an untracked `temp/` holding a copy of a committed file |
| [Untracked stale output file](trouble-shooting/REPORT-ANALYSIS_GSC-Untracked-Stale-Output-File-2026-12-11.md) | ⚠ caused by an old, untracked copy of terminal output |
| [Untracked working files in `tmp/`](trouble-shooting/REPORT-ANALYSIS_GSC-Untracked-Working-Files-In-Tmp-2026-12-29.md) | ⚠ caused by a mix of files to delete, ignore or commit |
| [Stash pop failure, untracked folder](trouble-shooting/REPORT-ANALYSIS_GSC-Stash-Pop-Untracked-Folder-2026-12-13.md) | Sync error because the only change was an untracked folder, so nothing was stashed |
| [Branch with no upstream](trouble-shooting/REPORT-ANALYSIS_GSC-Branch-No-Upstream-2026-12-11.md) | Error because the current branch has never been pushed |

Files are named by the structured convention `REPORT-ANALYSIS_GSC-<Condition>-<YYYY-MM-DD>.md`.

### Keyboard shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl++` or `Ctrl+=` | Zoom in |
| `Ctrl+-` | Zoom out |
| `Ctrl+0` | Reset zoom to 100% |
| `Ctrl+Mouse Wheel` | Zoom in/out |

### Menu bar

- **File** — Exit
- **Edit** — Add Project, Scan GitHub for New Projects, Preferences (auto-refresh interval, auto-check on launch, theme, project list mode, number of recent projects, scan folders, GitHub activity, unhide removed projects)
- **View** — Refresh, Zoom In, Zoom Out, Reset Zoom, History, Recent active GitHub repos
- **Help** — Changelog, User Guide, About

## Configuration

All settings are stored in `config.json` in the application directory:

- **projects** — tracked repository paths for Manual list mode
- **pinned_projects** — repos always shown in Most recently active mode
- **hidden_projects** — repos removed from the Most recently active list
- **preferences** — auto-refresh interval (minutes, 0 = off), auto-check on launch, theme name, `project_list_mode` (`recent` or `manual`), `recent_project_count` (default 15), `scan_roots` (default `["~/Projects"]`), `use_github_activity`

Zoom level is stored separately via Qt's `QSettings`.

## Windows compatibility

All git subprocess output is decoded as UTF-8 with `errors="replace"`, preventing `UnicodeDecodeError` crashes when commit messages, author names, or file content contain characters outside the Windows cp1252 codepage.

## Requirements

- Python 3.8+
- PyQt6 >= 6.5.0
- Git (accessible on `PATH`)
- [pyqt-app-info](https://github.com/juren53/pyqt-app-info) — About dialog support
- [zoom-manager](https://github.com/juren53/zoom-manager) — UI zoom/font scaling
- Optional: [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) (`claude`) for the Get Help feature

## License

MIT
