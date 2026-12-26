# Changelog

Updated: 2026-12-25 2217 CST

All notable changes to this project will be documented in this file.

## [0.7.3] - 2026-12-25

### Changed
- **Project names come from the origin repo**: column 1 now shows the repo name from the `origin` URL instead of the local folder name, so a repo has the same name on every computer. Repos with no `origin` still show the folder name. Several clones of one repo are shown as `repo (parent/folder)`. Hover a name to see its local path. Sync history entries recorded earlier keep the old names.

## [0.7.2] - 2026-12-25

### Changed
- **Version column falls back to the last commit date**: projects with no git tag now show the date and time of their last commit (`YYYY-MM-DD-HHMM`, local time) instead of `—`. Hover the value to see whether it is a tag or a commit date.

## [0.7.1] - 2026-12-16

### Added
- **View → Recent active GitHub repos…**: lists your 30 most recently pushed GitHub repos (public and private), newest first, with last push time, visibility and local folder. Repos with no clone on this computer are highlighted and marked *Not on this computer*. Double-click a row, or select it and click *Open on GitHub*, to open it in the browser. Local clones are looked for in the Preferences scan folders plus any projects added to GSC. Requires the GitHub CLI (`gh`), logged in.

### Fixed
- **GitHub remotes with stray slashes**: remote URLs such as `owner/repo/` or `owner//repo` are now recognised, so those repos get credit for GitHub push activity and are no longer reported as missing by the GitHub scan.

## [0.7.0a] - 2026-12-15

### Added
- **Windows EXE version metadata**: the Properties › Details tab of `git-sync-checker.exe` now shows the product name, file description, file/product version, company and copyright. `git-sync-checker.spec` runs the new `generate_version_info.py` on every build, which reads `__version__` from `git_sync_checker.py` and writes `version_info.txt`.

## [0.7.0] - 2026-12-09

### Added
- **Most-recently-active project list (new default)**: instead of a hand-maintained list, GSC now scans `~/Projects` (up to 4 levels deep, nested repos included) for git repos that have a remote and shows the **15 most recently active**, newest first. Activity is the newest commit date across local branches and remote-tracking refs, plus the repo's last GitHub push time via `gh` (so work pushed from another machine moves a project up before it is fetched here). When several local clones share one GitHub remote, only the most active clone gets the push credit, so stale archive or temp clones don't crowd the list. The list is rebuilt on launch and on every refresh (skipped while a sync is running). Hover a project name to see its path and last-activity time.
- **Preferences → Project list**: choose *Most recently active* or *Manual list*, the number of projects to show (default 15), the scan folders (`;`-separated), whether to include GitHub push activity, and a button to unhide removed projects.

### Changed
- **Add Project / Remove in recent mode**: *Add Project* pins a repo (📌): it is always shown, taking one of the slots, and the rest are filled by the most recently active repos; *Remove* hides it from the recent list until unhidden in Preferences. Pins and hides are stored as `pinned_projects` and `hidden_projects` in `config.json`. Manual mode behaves as before and keeps using the `projects` list.
- **Duplicate folder names**: repos with the same folder name are shown as `parent/name` so each row is distinct.

## [0.6.4] - 2026-03-29

### Added
- **Remember sync dialog size and position**: the "Files to Sync" preview dialog now restores its last size and position on open and saves them on close (stored under `sync_preview` in `config.json`).

## [0.6.3a] - 2026-03-27

### Fixed
- **Open local repo — Linux crash**: the "Open local repo" button in the Git Info dialog crashed on Linux with `AttributeError: module 'subprocess' has no attribute 'CREATE_NEW_CONSOLE'`. The Windows-specific terminal launch path is now gated behind a `sys.platform == "win32"` check; on Linux/macOS the button tries common terminal emulators in order: `gnome-terminal`, `x-terminal-emulator`, `xterm`, `konsole`, `tilix`, `xfce4-terminal`.

## [0.6.3] - 2026-03-26

### Added
- **Open local repo button in Git Info dialog**: an "Open local repo" button appears in the overview strip above the "Copy URL" button; clicking it opens a new terminal window at the root of the local repository (uses Windows Terminal if available, otherwise PowerShell).

### Changed
- **Version column wider**: increased the version column width in the main window from 100 px to 125 px (25% wider) to better accommodate longer version strings.

## [0.6.2] - 2026-03-25

### Added
- **Copy URL button in Git Info dialog**: a "Copy URL" button appears next to the remote URL in the overview strip; clicking it copies the URL to the clipboard and briefly shows "Copied!" as confirmation.

### Changed
- **Version column wider**: increased the version column width in the main window from 62 px to 100 px to prevent truncation of non-date version strings (e.g. `v1.23.0-beta`).

## [0.6.1] - 2026-03-16

### Changed
- **GitHub Scan — latest release version**: each repo row in the GitHub Scan dialog now shows the latest release tag (e.g. `v1.2.3`) between the repo name and the last-push date.

## [0.6.0] - 2026-03-15

### Added
- **GitHub Scan** (`Edit › Scan GitHub for New Projects…`): queries your GitHub account via the `gh` CLI for repositories that have received commits within the last 7 days and are not currently tracked in GSC. Results are shown in a dialog listing each repo's name, last-push date, and an **Open** button to launch it in the browser. Runs in a background thread so the UI stays responsive.

## [0.5.9] - 2026-03-05

### Changed
- **UI restructure — buttons relocated to menus**: the three bottom buttons have been removed in favour of menu-driven access. **Refresh** is now a centered button above the project list and is also accessible via **View › Refresh** or **F5**. **Add Project** has moved to **Edit › Add Project**. **History** has moved to **View › History**.

## [0.5.8] - 2026-03-04

### Changed
- **Git Info dialog — Courier font**: all dynamic data panels in the Git Info dialog (and other data-display areas) now use `Courier New` instead of the generic monospace font, improving column alignment and overall readability.
- **Project name styling**: project names in the main window are now bold instead of underlined, improving readability while retaining the pointer cursor to indicate they are clickable.

## [0.5.7] - 2026-03-01

### Added
- **Window geometry persistence**: the main window, Git Info dialog, and Sync History dialog now remember their last position and size across sessions, stored in `config.json`. Saved positions are validated against available screens to avoid off-screen placement.

## [0.5.6a] - 2026-02-26

### Added
- **Uncommitted Changes dialog**: clicking Sync on a project with local uncommitted changes now opens a rich per-file dialog instead of the previous read-only list. Each file row shows a colour-coded status badge and three action buttons — **Diff** (opens a monospace diff viewer), **Stage** (`git add`), and **Discard** (`git restore` for tracked files; `git clean -f` with confirmation for untracked). A commit-message field and **Commit Staged** / **Push** buttons allow committing and pushing without leaving the dialog. The existing **Stash → Pull → Restore** flow remains available. After a commit or push the main window automatically rechecks status.

### Fixed
- **Sync button enabled for dirty repos**: the Sync button is now enabled whenever a project has uncommitted local changes (regardless of ahead/behind state), so the new Uncommitted Changes dialog is always reachable.
- **Diff viewer empty for staged files**: the diff viewer now runs both `git diff -- file` (unstaged changes) and `git diff --cached HEAD -- file` (staged changes) and combines the output, fixing cases where `git diff HEAD -- file` returned nothing.
- **File path off-by-one in status parser**: `_parse_status` now uses `line[2:].lstrip()` instead of `line[3:]` to extract the filename from `git status --porcelain` output, correctly handling the single-space separator git emits on this platform.

## [0.5.6] - 2026-02-26

### Added
- **Sync preview dialog**: clicking the Sync button now shows a "Files to Sync" confirmation dialog before any sync operation begins. The dialog lists every file that will be updated from the remote (`git diff HEAD..@{u} --name-status`), colour-coded by change type (green=added, orange=modified, red=deleted, blue=renamed/copied), with a colour legend. The user can confirm with **Sync** or abort with **Cancel**. The existing dirty-file / stash flow is unchanged and follows after confirmation.

## [0.5.5a] - 2026-02-26

### Changed
- **Doc viewer source label**: the Changelog and User Guide dialogs now display a small, de-emphasized label ("Source: Local file" or "Source: GitHub (local file not found)") in the bottom-right corner, outside the document body, so the origin of the displayed content is always visible.

## [0.5.5] - 2026-02-26

### Added
- **In-app Changelog and User Guide viewer**: Help › Changelog and Help › User Guide now open a themed, scrollable dialog that renders the markdown document directly inside the app. When running as a compiled exe, the bundled copies of `CHANGELOG.md` and `README.md` are used; if they are not present (e.g. the exe was moved), GSC automatically fetches the documents from the GitHub repository as a fallback. A plain-text fallback is used if the `markdown` rendering library is unavailable.

## [0.5.4] - 2026-02-26

### Added
- **Last refreshed timestamp in main UI**: the upper-right of the main window now shows "Last refreshed: YYYY-MM-DD HH:MM:SS", updated after every status check (manual or auto-refresh). Starts as "—" until the first check completes.

## [0.5.3] - 2026-02-25

### Fixed
- **Version label resets to dash on zoom**: rebuilding the project grid on zoom change now replays the last known git results (`_last_results` cache) so version text, status, commit counts, and sync button state are all restored after the UI is reconstructed.
- **Version label font on Windows**: explicitly re-apply `app.font()` after `setStyleSheet()` on the version label; on Windows, applying any stylesheet resets the widget font to the system default instead of inheriting from `QApplication.setFont()`.

## [0.5.2] - 2026-02-25

### Fixed
- **Latest version column font**: removed hardcoded `font-size` from the version label stylesheet so it inherits the application font and scales correctly with ZoomManager.
- **"Project Sync Status" header font**: replaced the hardcoded `QFont("Segoe UI", 14, Bold)` with a font derived from the widget's inherited app font, retaining bold weight while allowing ZoomManager to control the size.

## [0.5.1] - 2026-02-24

### Added
- **Latest version column in main UI**: each project row now shows its latest git tag (e.g. `v1.2.3`) in a muted label between the project name and sync status. Fetched in the background check thread alongside existing status; projects with no tags show `—`.

## [0.5.0] - 2026-02-24

### Added
- **Zoom support in Git Info dialog**: zoom in/out/reset controls in the button row (− / 100% / +), `Ctrl++`/`Ctrl+-`/`Ctrl+0` keyboard shortcuts, and `Ctrl+scroll` wheel — all mirroring the main window zoom behaviour.
- **Tab content font scaling**: all monospace text areas in the Git Info dialog tabs scale with the zoom level (base 12 px, clamped to 8 px minimum), driven directly from the ZoomManager factor rather than the app-wide font so the hardcoded stylesheet sizes are respected.
- **Single-instance enforcement**: launching a second copy of GSC signals the running instance to raise and focus its window (via `QLocalServer`/`QLocalSocket`), then exits immediately.

## [0.4.5] - 2026-02-23

### Added
- **Git Shortlog tab** in Git Info dialog: commit counts per author across all branches, sorted descending with email addresses (`git shortlog -sne --all`).

## [0.4.4] - 2026-02-23

### Added
- **Orphaned stash warning**: after each status check, repos with leftover stashes (e.g. from a failed stash-sync) show a 📦 indicator appended to the status label, with a tooltip explaining how many stashes were found and directing the user to the Git Info > Stash tab to review them.

## [0.4.3] - 2026-02-23

### Added
- **Git Grep tab** in Git Info dialog: interactive search across the repo with a pattern input, an optional file glob to narrow results (e.g. `*.py`), and a Search button; runs `git grep -n --heading` and displays filename headers with matching line numbers and content. Enter key also triggers the search.

## [0.4.2] - 2026-02-23

### Fixed
- **UnicodeDecodeError on Windows**: `run_git_command` now forces `encoding="utf-8"` with `errors="replace"` in all subprocess calls, preventing crashes when git output contains characters outside the Windows cp1252 codepage (e.g. in commit messages, author names, or file content).

## [0.4.1] - 2026-02-23

### Added
- **File browser for Git Blame tab**: a Browse… button opens a file dialog rooted at the repo directory; selecting a file converts the path to relative, populates the input, and immediately runs `git blame`.

## [0.4.0] - 2026-02-23

### Added
- **Git Blame tab** in Git Info dialog: interactive tab with a file path input (pre-filled with the first file from the latest commit) and a Show button; runs `git blame <file>` and displays the full annotated output — commit hash, author, date, and content for every line. Enter key also triggers the lookup.

## [0.3.9] - 2026-02-23

### Added
- **Git Log tab** in Git Info dialog: ASCII branch graph showing all branches and their relationships, decorated with ref names (`git log --oneline --graph --decorate --all`).

## [0.3.8] - 2026-02-23

### Added
- **Git Config tab** in Git Info dialog: shows all repo-level configuration settings from `.git/config` (`git config --local --list`).

## [0.3.7] - 2026-02-23

### Added
- **Git Tags tab** in Git Info dialog: lists all tags with their one-line annotation or commit message (`git tag -n`); displays `(no tags)` when none exist.

## [0.3.6] - 2026-02-23

### Added
- **Git Branches tab** in Git Info dialog: lists all local and remote-tracking branches with short SHA, tracking relationship, and latest commit subject (`git branch -a -vv`).

## [0.3.5] - 2026-02-23

### Added
- **Git Remote tab** in Git Info dialog: lists all configured remotes with their fetch and push URLs (`git remote -v`).

## [0.3.4] - 2026-02-23

### Added
- **Git Stash tab** in Git Info dialog: lists all stash entries (`git stash list`); displays `(no stashes)` when the stash is empty.

## [0.3.3] - 2026-02-23

### Added
- **Git Status tab** in Git Info dialog: full `git status` output showing branch tracking info, staged changes, unstaged changes, and untracked files.

## [0.3.2] - 2026-02-23

### Added
- **Git Diff tab** in Git Info dialog: shows unstaged working-tree changes (`git diff`); displays `(no unstaged changes)` when the tree is clean.

## [0.3.1] - 2026-02-23

### Added
- **Git Show tab** in Git Info dialog: full `git show HEAD` output including the complete diff patch (file headers, hunks, added/removed lines) for the latest commit.

## [0.3.0] - 2026-02-23

### Added
- **Git Info dialog**: click any project name in the main window to open a drill-down dialog showing:
  - **Overview strip**: current branch, tracking branch (upstream ref), HEAD short SHA, and remote origin URL.
  - **"Latest Commit" tab**: full `git show --stat HEAD` output — commit hash, author, date, message, and per-file change stat.
  - **"Log (last 20)" tab**: `git log` in a clean columnar format — short hash, relative date, author, and subject.
  - **Refresh** button to re-run all git queries in place without reopening the dialog.
- Project name in each row is now a clickable underlined button with a pointer cursor and tooltip.
- Added `QTabWidget` to PyQt6 imports.

## [0.2.7] - 2026-02-22

### Changed
- **Help > User Guide** and **Help > Changelog** now open the `.md` files in the system's default markdown viewer/editor instead of an in-app plaintext dialog.
- **Help > About** dialog font scaled up 15% for readability.
- **About dialog system info** made more human-readable: friendlier labels ("Running as", "App location", "Operating System"), compact single-line tool entries, removed hardcoded 9pt font override.
- **README.md** rewritten to reflect all current features, installation methods, usage guide, keyboard shortcuts, and up-to-date requirements.

## [0.2.6] - 2026-02-22

### Added
- **Zoom in/out** via View menu (Ctrl++, Ctrl+-, Ctrl+0) and Ctrl+Mouse Wheel, powered by the zoom-manager module.
- Zoom level persists across sessions via QSettings.
- Status bar shows current zoom percentage on change.

### Changed
- Renamed **"Delete"** button to **"Remove"** (button label and all related dialogs).
- **Improved column alignment**: project rows now use a `QGridLayout` instead of independent `QHBoxLayout` rows; name column width is computed dynamically from the longest project name; count column tightened from 80px to 60px.

## [0.2.5] - 2026-02-22

### Added
- **Theme support** via the ThemeManager module: five built-in themes available — Dark, Light, Solarized Light, Dracula, and GitHub.
- **Theme selector** in Preferences dialog (`Edit > Preferences`); selected theme is persisted in `config.json` and applied immediately on save.
- Theme is applied on startup using Qt Fusion style with a fully customized `QPalette`.

## [0.2.4] - 2026-02-22

### Changed
- Version number restored to the window title bar.

## [0.2.3] - 2026-02-22

### Added
- **Menu bar** (File | Edit | Help) at the top of the main window.
- **File > Exit**: closes the application.
- **Edit > Preferences**: placeholder item (not yet implemented).
- **Help > Changelog**: opens `CHANGELOG.md` in a scrollable dialog.
- **Help > User Guide**: opens `README.md` in a scrollable dialog.
- **Help > About**: full About dialog powered by the `pyqt-app-info` module (`AppIdentity`, `gather_info`, `AboutDialog`), showing app version, description, feature list, and runtime environment details.

### Changed
- Renamed per-project **"Ask Claude"** button to **"Get Help"**.

## [0.2.2] - 2026-02-21

### Added
- **Ask Claude button** per project row: gathers context (current status, last sync error, uncommitted files, `git status`, recent commits) and calls `claude --print` in a background thread (`ClaudeResponseThread`).
- **Claude response dialog** (`ClaudeResponseDialog`): scrollable, read-only monospace text area showing Claude's suggestion, with Copy and Close buttons.
- Button shows `⏳ Asking...` while the request is in flight and re-enables on completion.
- Graceful error handling for missing CLI (`claude` not on PATH), timeouts (60 s), and non-zero exit codes.

## [0.2.1] - 2026-02-21

### Fixed
- Sync failure status label now reads "❌ Sync failed — ask Claude Code?" to guide users toward help.
- Error message persists as a hover tooltip on the status label after the dialog is dismissed.
- Warning dialog appends "Tip: ask Claude Code to help fix this."
- Tooltip is cleared automatically on the next successful status refresh.
- Updated `.desktop` `Exec` to point to installed binary (`~/.local/bin/git-sync-checker`) instead of `run.sh`.

## [0.2.0] - 2026-02-21

### Added
- **Dirty tree detection**: `check_git_sync` now runs `git status --porcelain` and returns a `dirty` flag; repos with uncommitted changes show a `⚠` indicator next to their status (orange-yellow for synced+dirty repos).
- **Stash-sync dialog** (`DirtyConflictDialog`): when Sync is clicked on a dirty+behind repo, a modal dialog lists the uncommitted files and offers "Stash → Pull → Restore" or "Cancel".
- **`GitStashSyncThread`**: background thread that runs `git stash` → `git pull --ff-only` → `git stash pop`, handling all four outcome combinations (both ok, pull ok/pop failed, pull failed/stash restored, both failed).
- **Persistent logging** (`SyncLogger`): sync events (dirty detections, user decisions, sync results) are appended to `sync_history.json`, capped at 200 entries.
- **History dialog** (`SyncHistoryDialog`): scrollable read-only log viewer, newest-first, with colour-coded event entries; opened via a new "History" button.
- After a successful sync the app triggers a full re-check so dirty state and commit counts reflect the true post-sync state.

## [0.1.0] - 2026-02-21

### Added
- Added per-project **Sync** button that runs `git pull --ff-only` in a background thread.
- Sync button is enabled only when a repo is in "Behind" state; disabled otherwise.
- On success the row updates to "✓ In Sync". On failure the button re-enables and a warning dialog shows the error output.

## [0.0.9] - 2026-02-21

### Fixed
- Resolved `PermissionError` on `config.json` when launching from the system menu by resolving the config path relative to the executable/script location instead of the current working directory.

## [0.0.8] - 2026-02-21

### Fixed
- Suppressed console window flashes on Windows during git subprocess calls by adding `CREATE_NO_WINDOW` flag to `subprocess.run`.

### Added
- Added `git-sync-checker.spec` for reproducible PyInstaller builds.
- Added `build/` and `dist/` to `.gitignore`.

## [0.0.7] - 2026-02-21

### Added
- Integrated `icon_loader.py` from Icon_Manager_Module for cross-platform icon management.
- Added `resources/icons/` containing `app.ico`, `app.png`, and individual resolution PNGs (16–256px), generated from `app.png` via Pillow.
- Added `icons.set_taskbar_icon()` call after `window.show()` to fix Windows 11 taskbar showing default Python icon.
- Added `app.setWindowIcon(icons.app_icon())` at application level in `main()`.

### Changed
- Replaced manual `QIcon(icon_path)` / `os.path.exists()` icon setup in `MainWindow.__init__` with `icons.app_icon()`.
- Bump version to 0.0.7.

## [0.0.6] - 2026-02-21

### Added
- Added `git-sync-checker.desktop` file for system menu integration.
- Installed app icon to XDG hicolor theme at all standard sizes (16, 24, 32, 48, 64, 128, 256px).
- Added `app.setDesktopFileName()` and `app.setApplicationName()` for proper desktop environment integration.

### Changed
- Renamed `icon.png` to `app.png` per Icon_Manager_Module naming convention.
- Updated `.desktop` file to use XDG theme icon name instead of absolute path.

## [0.0.5] - 2026-02-21

### Added
- Added `Icon_Manager_Module` to the default project list.
- Added application window icon (`icon.png`) sourced from `Icon_Manager_Module/workshop/ICON_check-2.png`.

## [0.0.4] - 2026-02-21

### Fixed
- Expand tilde in project path when adding a new project via the dialog, fixing false 'error' status on first check after adding a project (before app restart).

## [0.0.3] - 2026-02-21

### Fixed
- Use `@{u}` instead of `origin/HEAD` when comparing against the upstream branch, fixing false 'error' status for repos where `origin/HEAD` is not set.

## [0.0.2] - 2026-02-20

### Added
- Introduced `config.json` for persistent project storage.
- Implemented UI for adding new projects via `QFileDialog`.
- Introduced `run.sh` script to automate application setup (virtual environment creation, dependency installation) and execution, improving portability and ease of use.

### Changed
- Refactored `git_sync_checker.py` to use cross-platform path handling for project directories, replacing hardcoded Windows paths with `os.path.expanduser` and `os.path.join`.
- Bump version to 0.0.2
- Implemented UI for deleting existing projects.
- Refactored project loading and UI rendering to be dynamic, supporting additions and removals.

## [0.0.1] - 2026-02-20

### Added
- Initial release
- Display sync status for 5 projects: HST-Metadata, MDviewer, JAUs-Systems, tag-writer, system-monitor
- Shows ahead/behind commit counts
- Color-coded status indicators (synced, ahead, behind, diverged)
- Refresh button to manually check all repos
- Background thread for non-blocking git operations

### Changed
- Refactored `git_sync_checker.py` to use cross-platform path handling for project directories, replacing hardcoded Windows paths with `os.path.expanduser` and `os.path.join`.

### Added
- Introduced `run.sh` script to automate application setup (virtual environment creation, dependency installation) and execution, improving portability and ease of use.
