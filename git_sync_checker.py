import sys
import os
import subprocess
import json
import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QFrame, QMessageBox, QFileDialog,
                             QDialog, QDialogButtonBox, QScrollArea, QTextEdit,
                             QSpinBox, QCheckBox, QFormLayout, QComboBox, QGridLayout, QTabWidget,
                             QLineEdit, QTextBrowser, QPlainTextEdit, QTableWidget,
                             QTableWidgetItem, QAbstractItemView)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QUrl, QEvent
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtGui import QDesktopServices
from typing import Any, Optional
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QIcon, QAction
from icon_loader import icons
from zoom_manager import ZoomManager
from pyqt_app_info import AppIdentity, gather_info
from pyqt_app_info.qt import AboutDialog
from theme_manager import get_theme_registry, get_fusion_palette

__version__ = "0.7.3"


if getattr(sys, 'frozen', False):
    _base_dir = os.path.dirname(sys.executable)
else:
    _base_dir = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(_base_dir, "config.json")
LOG_FILE = os.path.join(_base_dir, "sync_history.json")
MAX_LOG_ENTRIES = 200
# Repos listed by View > Recent active GitHub repos (GitHub's own page shows 30).
RECENT_GITHUB_REPO_COUNT = 30


def _get_bundled_path(filename):
    """Return path to a data file bundled in the exe (_MEIPASS) or in the source directory."""
    if getattr(sys, 'frozen', False):
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            p = os.path.join(meipass, filename)
            if os.path.exists(p):
                return p
    return os.path.join(_base_dir, filename)


def _load_doc_with_fallback(local_path, github_url, doc_name):
    """Load a markdown document from local path; fall back to GitHub raw URL."""
    local_err = None
    try:
        with open(local_path, encoding="utf-8", errors="replace") as f:
            return f.read(), "Local file"
    except OSError as e:
        local_err = str(e)

    github_err = None
    try:
        from urllib.request import urlopen
        from urllib.error import URLError
        with urlopen(github_url, timeout=10) as resp:
            content = resp.read().decode("utf-8")
            return content, "GitHub (local file not found)"
    except Exception as e:
        github_err = str(e)

    return (
        f"# {doc_name}\n\nUnable to load documentation.\n\n"
        f"**Local:** {local_err}\n\n**GitHub:** {github_err}\n",
        None,
    )


def run_git_command(repo_path, *args):
    try:
        kwargs = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run(
            ["git", *args],
            cwd=repo_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            **kwargs
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except Exception as e:
        return -1, "", str(e)


def load_projects():
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w") as f:
            json.dump({"projects": []}, f)
        return [], []

    with open(CONFIG_FILE, "r") as f:
        data = json.load(f)
        paths = [os.path.expanduser(p) for p in data.get("projects", [])]
        return paths, _unique_names(paths)

def save_projects(paths):
    data = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
    home_dir = os.path.expanduser("~")
    data["projects"] = [p.replace(home_dir, "~") for p in paths]
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


_DEFAULT_PREFS = {
    "auto_refresh_interval": 0,
    "auto_check_on_launch": True,
    "theme": "dark",
    # "recent": build the list from the most recently active repos under scan_roots.
    # "manual": use the hand-maintained "projects" list in config.json.
    "project_list_mode": "recent",
    "recent_project_count": 15,
    "scan_roots": ["~/Projects"],
    "use_github_activity": True,
}


def load_preferences():
    if not os.path.exists(CONFIG_FILE):
        return dict(_DEFAULT_PREFS)
    with open(CONFIG_FILE, "r") as f:
        data = json.load(f)
    prefs = dict(_DEFAULT_PREFS)
    prefs.update(data.get("preferences", {}))
    return prefs


def save_preferences(prefs):
    data = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
    data["preferences"] = prefs
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


def load_window_geometry(key):
    """Return saved {x, y, width, height} dict for *key*, or None."""
    if not os.path.exists(CONFIG_FILE):
        return None
    with open(CONFIG_FILE, "r") as f:
        data = json.load(f)
    geom = data.get("window_geometry", {}).get(key)
    if not geom:
        return None
    # Validate that the saved position is on a visible screen
    from PyQt6.QtGui import QGuiApplication
    target = QGuiApplication.primaryScreen()
    for screen in QGuiApplication.screens():
        sg = screen.availableGeometry()
        if sg.contains(geom["x"], geom["y"]):
            target = screen
            break
    else:
        # Saved position is off-screen; discard it
        return None
    return geom


def save_window_geometry(key, geom):
    """Persist {x, y, width, height} under config.window_geometry[key]."""
    data = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
    data.setdefault("window_geometry", {})[key] = geom
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


def _load_path_list(key):
    """Return the expanded paths stored under config[key] (e.g. pinned/hidden projects)."""
    if not os.path.exists(CONFIG_FILE):
        return []
    with open(CONFIG_FILE, "r") as f:
        data = json.load(f)
    return [os.path.expanduser(p) for p in data.get(key, [])]


def _save_path_list(key, paths):
    data = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
    home_dir = os.path.expanduser("~")
    seen, out = set(), []
    for p in paths:
        p = p.replace(home_dir, "~")
        if p not in seen:
            seen.add(p)
            out.append(p)
    data[key] = out
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


def _norm_path(p):
    return os.path.normcase(os.path.realpath(os.path.expanduser(p)))


# Directories never worth descending into while looking for repos.
_SCAN_SKIP_DIRS = {"node_modules", "__pycache__", "venv", "env", "build", "dist", "site-packages"}
_SCAN_MAX_DEPTH = 4


def discover_git_repos(roots, max_depth=_SCAN_MAX_DEPTH):
    """Return absolute paths of git repos (with at least one remote) found under *roots*.

    Descends into repos too, so nested repos such as Projects/HST-Metadata/Audio are found.
    """
    found, seen = [], set()
    for root in roots:
        root = os.path.expanduser(root)
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip(os.sep).count(os.sep)
        for dirpath, dirnames, _ in os.walk(root):
            if os.path.exists(os.path.join(dirpath, ".git")):
                key = _norm_path(dirpath)
                if key not in seen:
                    seen.add(key)
                    found.append(dirpath)
            if dirpath.rstrip(os.sep).count(os.sep) - base_depth >= max_depth:
                dirnames[:] = []
            else:
                dirnames[:] = [d for d in dirnames
                               if not d.startswith(".") and d not in _SCAN_SKIP_DIRS]
    # Only repos with a remote can be synced.
    return [p for p in found if run_git_command(p, "remote")[1].strip()]


def _local_activity_ts(repo_path):
    """Newest committer date (unix ts) across local branches and remote-tracking refs."""
    rc, out, _ = run_git_command(
        repo_path, "for-each-ref", "--sort=-committerdate", "--count=1",
        "--format=%(committerdate:unix)", "refs/heads", "refs/remotes",
    )
    try:
        return int(out) if rc == 0 and out else 0
    except ValueError:
        return 0


def _github_push_times():
    """Map lowercase 'owner/repo' -> last push (unix ts) via the gh CLI; {} if unavailable.

    Catches activity pushed from other machines that this machine has not fetched yet.
    """
    try:
        kwargs: dict = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run(
            ["gh", "repo", "list", "--json", "nameWithOwner,pushedAt", "--limit", "500"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=30, **kwargs,
        )
        if result.returncode != 0:
            return {}
        times = {}
        for repo in json.loads(result.stdout):
            pushed = repo.get("pushedAt")
            if pushed:
                ts = datetime.datetime.fromisoformat(pushed.replace("Z", "+00:00")).timestamp()
                times[repo.get("nameWithOwner", "").lower()] = int(ts)
        return times
    except Exception:
        return {}


def _repo_name(path):
    """Repo name from the origin URL (same on every machine), else the folder name."""
    folder = os.path.basename(path.rstrip("/" + os.sep))
    rc, url, _ = run_git_command(path, "remote", "get-url", "origin")
    if rc != 0:
        return folder
    # Covers https, ssh (host:owner/repo) and local-path remotes on any host.
    tail = url.strip().replace("\\", "/").rstrip("/")
    tail = tail.removesuffix(".git").rstrip("/")
    return tail.replace(":", "/").rsplit("/", 1)[-1] or folder


def _unique_names(paths):
    """Display names: the origin repo name, plus the local folder where names collide.

    Names key the project rows, so they must be distinct: "repo (parent/folder)",
    or "repo (full path)" if even that is shared.
    """
    repos = [_repo_name(p) for p in paths]
    names = []
    for p, r in zip(paths, repos):
        if repos.count(r) > 1:
            parent, folder = os.path.split(p.rstrip("/" + os.sep))
            names.append(f"{r} ({os.path.basename(parent)}/{folder})")
        else:
            names.append(r)
    return [f"{r} ({p})" if names.count(n) > 1 else n
            for p, r, n in zip(paths, repos, names)]


def build_recent_project_list(prefs):
    """Return [(path, activity_ts, pinned)] for the most recently active repos, newest first.

    Pinned projects are always included; the remaining slots up to recent_project_count
    are filled with the most recently active repos that are not hidden.
    """
    count = max(1, int(prefs.get("recent_project_count", 15)))
    roots = prefs.get("scan_roots") or ["~/Projects"]
    pinned = _load_path_list("pinned_projects")
    hidden = {_norm_path(p) for p in _load_path_list("hidden_projects")}
    pinned_keys = {_norm_path(p) for p in pinned}

    candidates = discover_git_repos(roots)
    known = {_norm_path(p) for p in candidates}
    candidates += [p for p in pinned if os.path.isdir(p) and _norm_path(p) not in known]

    gh_times = _github_push_times() if prefs.get("use_github_activity", True) else {}

    scored = []      # [path, ts, pinned]
    by_slug = {}     # GitHub 'owner/repo' -> scored entries sharing that remote
    for path in candidates:
        key = _norm_path(path)
        if key in hidden and key not in pinned_keys:
            continue
        entry = [path, _local_activity_ts(path), key in pinned_keys]
        scored.append(entry)
        if gh_times:
            rc, url, _ = run_git_command(path, "remote", "get-url", "origin")
            slug = GitHubScanThread._normalize_remote(url.strip()).lower() if rc == 0 else ""
            if slug in gh_times:
                by_slug.setdefault(slug, []).append(entry)
    # Credit the GitHub push only to the most locally active clone of each remote,
    # so stale extra clones (archives, temp copies) don't ride along.
    for slug, entries in by_slug.items():
        best = max(entries, key=lambda e: e[1])
        best[1] = max(best[1], gh_times[slug])
    scored = [tuple(e) for e in scored]

    scored.sort(key=lambda t: t[1], reverse=True)
    pinned_rows = [s for s in scored if s[2]]
    others = [s for s in scored if not s[2]][:max(0, count - len(pinned_rows))]
    return sorted(pinned_rows + others, key=lambda t: t[1], reverse=True)


PROJECT_PATHS, PROJECT_NAMES = load_projects()
# Last-activity timestamps and pinned flags for the current list (recent mode only).
PROJECT_ACTIVITY: dict[str, int] = {}
PROJECT_PINNED: set[str] = set()


class SyncLogger:
    @staticmethod
    def _load() -> list:
        if not os.path.exists(LOG_FILE):
            return []
        try:
            with open(LOG_FILE) as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    @staticmethod
    def _save(entries: list) -> None:
        try:
            with open(LOG_FILE, "w") as f:
                json.dump(entries, f, indent=2)
        except Exception:
            pass  # must never crash the app

    @staticmethod
    def log(entry: dict) -> None:
        entries = SyncLogger._load()
        entry["timestamp"] = datetime.datetime.now().isoformat(timespec="seconds")
        entries.append(entry)
        if len(entries) > MAX_LOG_ENTRIES:
            entries = entries[-MAX_LOG_ENTRIES:]
        SyncLogger._save(entries)

    @staticmethod
    def load_all() -> list:
        return list(reversed(SyncLogger._load()))  # newest-first


class GitCheckThread(QThread):
    result_ready = pyqtSignal(str, str, int, int, bool, int, str, str)  # name, status, ahead, behind, dirty, stash_count, version, version_tip

    def __init__(self, paths, names):
        super().__init__()
        # Snapshot, so a project-list rebuild can't change the lists mid-run.
        self._projects = list(zip(paths, names))

    def run(self):
        for path, name in self._projects:
            status, ahead, behind, dirty = check_git_sync(path)
            rc_st, stash_out, _ = run_git_command(path, "stash", "list")
            stash_count = len([l for l in stash_out.splitlines() if l.strip()]) if rc_st == 0 else 0
            version, version_tip = get_version_label(path)
            self.result_ready.emit(name, status, ahead, behind, dirty, stash_count, version, version_tip)


class ProjectDiscoveryThread(QThread):
    discovered = pyqtSignal(list)  # [(path, activity_ts, pinned)], newest first

    def __init__(self, prefs):
        super().__init__()
        self._prefs = dict(prefs)

    def run(self):
        try:
            self.discovered.emit(build_recent_project_list(self._prefs))
        except Exception:
            self.discovered.emit([])


class GitSyncThread(QThread):
    sync_done = pyqtSignal(str, bool, str)  # name, success, message

    def __init__(self, name, path):
        super().__init__()
        self.name = name
        self.path = path

    def run(self):
        rc, out, err = run_git_command(self.path, "pull", "--ff-only")
        success = rc == 0
        self.sync_done.emit(self.name, success, out if success else err)


class GitStashSyncThread(QThread):
    sync_done = pyqtSignal(str, bool, str)  # name, success, message

    def __init__(self, name, path):
        super().__init__()
        self.name = name
        self.path = path

    def run(self):
        rc_s, _, err_s = run_git_command(self.path, "stash")
        if rc_s != 0:
            self.sync_done.emit(self.name, False, f"Stash failed:\n{err_s}")
            return

        rc_p, out_p, err_p = run_git_command(self.path, "pull", "--ff-only")
        pull_ok = (rc_p == 0)

        rc_o, _, err_o = run_git_command(self.path, "stash", "pop")
        pop_ok = (rc_o == 0)

        if pull_ok and pop_ok:
            msg, ok = f"Stash \u2192 Pull \u2192 Pop succeeded.\n{out_p}", True
        elif pull_ok and not pop_ok:
            msg, ok = f"Pull succeeded but stash pop failed.\n{err_o}", False
        elif not pull_ok and pop_ok:
            msg, ok = f"Pull failed (stash restored):\n{err_p}", False
        else:
            msg, ok = f"Pull failed AND stash pop failed.\n{err_p}\n{err_o}", False

        self.sync_done.emit(self.name, ok, msg)


class GitPushThread(QThread):
    push_done = pyqtSignal(bool, str)   # success, message

    def __init__(self, repo_path):
        super().__init__()
        self.path = repo_path

    def run(self):
        rc, out, err = run_git_command(self.path, "push")
        self.push_done.emit(rc == 0, out if rc == 0 else err)


class ClaudeResponseThread(QThread):
    response_ready = pyqtSignal(str, bool, str)  # name, success, response

    def __init__(self, name, path, prompt):
        super().__init__()
        self.name = name
        self.path = path
        self.prompt = prompt

    def run(self):
        try:
            kwargs = {}
            if sys.platform.startswith("win"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(
                ["claude", "--print", self.prompt],
                cwd=self.path,
                capture_output=True,
                text=True,
                timeout=60,
                **kwargs
            )
            if result.returncode == 0:
                self.response_ready.emit(self.name, True, result.stdout.strip())
            else:
                self.response_ready.emit(self.name, False,
                    result.stderr.strip() or "Claude returned a non-zero exit code.")
        except FileNotFoundError:
            self.response_ready.emit(self.name, False,
                "Claude Code CLI not found. Is `claude` installed and on your PATH?")
        except subprocess.TimeoutExpired:
            self.response_ready.emit(self.name, False,
                "Request timed out after 60 seconds.")
        except Exception as e:
            self.response_ready.emit(self.name, False, str(e))


class GitHubScanThread(QThread):
    scan_done = pyqtSignal(list, str)  # list of (nameWithOwner, url, pushed_at, version), error_msg

    def run(self):
        import re

        # Collect normalized GitHub remote identifiers for all known projects
        known_remotes: set[str] = set()
        for path in PROJECT_PATHS:
            rc, url, _ = run_git_command(path, "remote", "get-url", "origin")
            if rc == 0 and url.strip():
                norm = self._normalize_remote(url.strip())
                if norm:
                    known_remotes.add(norm.lower())

        # Query GitHub via gh CLI
        try:
            kwargs: dict = {}
            if sys.platform.startswith("win"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(
                ["gh", "repo", "list", "--json", "nameWithOwner,pushedAt,url,latestRelease", "--limit", "200"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                **kwargs,
            )
        except FileNotFoundError:
            self.scan_done.emit(
                [], "GitHub CLI (`gh`) not found. Please install it from https://cli.github.com/"
            )
            return
        except subprocess.TimeoutExpired:
            self.scan_done.emit([], "GitHub CLI timed out.")
            return
        except Exception as e:
            self.scan_done.emit([], str(e))
            return

        if result.returncode != 0:
            self.scan_done.emit([], result.stderr.strip() or "gh command failed.")
            return

        try:
            repos = json.loads(result.stdout)
        except json.JSONDecodeError as e:
            self.scan_done.emit([], f"Failed to parse gh output: {e}")
            return

        cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)
        missing = []
        for repo in repos:
            pushed_str = repo.get("pushedAt", "")
            if not pushed_str:
                continue
            try:
                pushed = datetime.datetime.fromisoformat(pushed_str.replace("Z", "+00:00"))
            except ValueError:
                continue
            if pushed < cutoff:
                continue
            name_with_owner = repo.get("nameWithOwner", "")
            url = repo.get("url", "")
            latest_release = repo.get("latestRelease") or {}
            version = latest_release.get("tagName", "")
            if name_with_owner.lower() not in known_remotes:
                missing.append((name_with_owner, url, pushed_str, version))

        self.scan_done.emit(missing, "")

    @staticmethod
    def _normalize_remote(url: str) -> str:
        """Extract 'owner/repo' from a git remote URL (https or ssh)."""
        import re
        # Tolerate stray slashes ("owner//repo", "owner/repo/"), which git accepts.
        m = re.search(r'github\.com[:/]+([^/]+)/+([^/]+?)(?:\.git)?/*$', url)
        return f"{m.group(1)}/{m.group(2)}" if m else ""


class RecentGitHubReposThread(QThread):
    """Fetch the most recently pushed GitHub repos and find their local clones."""
    repos_ready = pyqtSignal(list, str)  # list of repo dicts (newest first), error_msg

    def __init__(self, scan_roots, count=RECENT_GITHUB_REPO_COUNT):
        super().__init__()
        self._roots = list(scan_roots)
        self._count = count
        # Repos GSC knows about that may live outside the scan folders.
        self._extra_paths = (list(PROJECT_PATHS) + load_projects()[0]
                             + _load_path_list("pinned_projects")
                             + _load_path_list("hidden_projects"))

    def run(self):
        try:
            repos, error = self._fetch()
            if not error:
                clones = self._local_clones()
                for repo in repos:
                    repo["local_paths"] = clones.get(repo["nameWithOwner"].lower(), [])
        except Exception as e:
            repos, error = [], str(e)
        self.repos_ready.emit(repos, error)

    def _fetch(self):
        kwargs: dict = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            result = subprocess.run(
                ["gh", "repo", "list", "--json",
                 "nameWithOwner,pushedAt,url,description,isPrivate,isArchived", "--limit", "500"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=30, **kwargs,
            )
        except FileNotFoundError:
            return [], "GitHub CLI (`gh`) not found. Please install it from https://cli.github.com/"
        except subprocess.TimeoutExpired:
            return [], "GitHub CLI timed out."
        if result.returncode != 0:
            return [], result.stderr.strip() or "gh command failed."
        # Empty repos have no pushedAt.
        repos = [r for r in json.loads(result.stdout) if r.get("pushedAt")]
        repos.sort(key=lambda r: r["pushedAt"], reverse=True)
        return repos[:self._count], ""

    def _local_clones(self):
        """Map lowercase 'owner/repo' -> local paths, looking at every remote of each repo."""
        paths = {_norm_path(p): p for p in discover_git_repos(self._roots)}
        for p in self._extra_paths:
            if os.path.isdir(p):
                paths.setdefault(_norm_path(p), p)
        clones: dict[str, list[str]] = {}
        for path in paths.values():
            rc, out, _ = run_git_command(path, "config", "--get-regexp", r"^remote\..*\.url$")
            if rc != 0:
                continue
            slugs = {GitHubScanThread._normalize_remote(line.split(None, 1)[-1]).lower()
                     for line in out.splitlines()}
            for slug in slugs - {""}:
                clones.setdefault(slug, []).append(os.path.normpath(path))
        return clones


def get_version_label(repo_path):
    """Return (text, tooltip) for the version column: latest tag, else last commit time."""
    rc, out, _ = run_git_command(repo_path, "describe", "--tags", "--abbrev=0")
    if rc == 0 and out.strip():
        return out.strip(), "Latest git tag"
    rc, out, _ = run_git_command(
        repo_path, "log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%d-%H%M"
    )
    if rc == 0 and out.strip():
        return out.strip(), "Last commit date (no git tags)"
    return "—", "No git tags or commits found"


def check_git_sync(repo_path):
    if not os.path.isdir(repo_path):
        return "error", 0, 0, False

    run_git_command(repo_path, "fetch", "--all")

    rc_local, local_head, _ = run_git_command(repo_path, "rev-parse", "HEAD")
    rc_remote, remote_head, _ = run_git_command(repo_path, "rev-parse", "@{u}")
    rc_ahead, ahead_out, _ = run_git_command(repo_path, "rev-list", "--count", "@{u}..HEAD")
    rc_behind, behind_out, _ = run_git_command(repo_path, "rev-list", "--count", "HEAD..@{u}")

    if rc_local != 0 or rc_remote != 0:
        return "error", 0, 0, False

    rc_dirty, dirty_out, _ = run_git_command(repo_path, "status", "--porcelain")
    dirty = (rc_dirty == 0) and bool(dirty_out.strip())

    if local_head == remote_head:
        return "synced", 0, 0, dirty

    try:
        ahead = int(ahead_out) if rc_ahead == 0 else 0
        behind = int(behind_out) if rc_behind == 0 else 0
    except (ValueError, TypeError):
        ahead, behind = 0, 0

    if ahead > 0 and behind > 0:
        return "diverged", ahead, behind, dirty
    elif ahead > 0:
        return "ahead", ahead, behind, dirty
    elif behind > 0:
        return "behind", ahead, behind, dirty
    else:
        return "unknown", 0, 0, dirty


class UncommittedChangesDialog(QDialog):
    CLOSE_ACTION     = 0   # user closed, do not sync
    STASH_ACTION     = 1   # proceed with stash→pull→restore
    COMMITTED_ACTION = 2   # user committed/pushed inside dialog

    def __init__(self, project_name, repo_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Uncommitted Changes \u2014 {project_name}")
        self.setMinimumWidth(560)
        self._project_name = project_name
        self._repo_path = repo_path
        self._action = self.CLOSE_ACTION
        self._push_thread = None

        layout = QVBoxLayout(self)

        self._info_label = QLabel()
        self._info_label.setWordWrap(True)
        layout.addWidget(self._info_label)

        # Scrollable per-file action rows
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setMinimumHeight(120)
        self._scroll.setMaximumHeight(240)
        layout.addWidget(self._scroll)

        # Commit area
        commit_row = QHBoxLayout()
        commit_lbl = QLabel("Commit message:")
        self._commit_msg = QLineEdit()
        self._commit_msg.setPlaceholderText("Enter commit message…")
        commit_row.addWidget(commit_lbl)
        commit_row.addWidget(self._commit_msg, 1)
        layout.addLayout(commit_row)

        action_row = QHBoxLayout()
        self._commit_btn = QPushButton("Commit Staged")
        self._commit_btn.clicked.connect(self._on_commit)
        self._push_btn = QPushButton("Push")
        self._push_btn.clicked.connect(self._on_push)
        action_row.addWidget(self._commit_btn)
        action_row.addWidget(self._push_btn)
        action_row.addStretch()
        layout.addLayout(action_row)

        self._status_lbl = QLabel("")
        self._status_lbl.setWordWrap(True)
        layout.addWidget(self._status_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(sep)

        bottom_row = QHBoxLayout()
        self._stash_btn = QPushButton("Stash \u2192 Pull \u2192 Restore")
        self._stash_btn.clicked.connect(self._on_stash)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self._on_close)
        bottom_row.addWidget(self._stash_btn)
        bottom_row.addStretch()
        bottom_row.addWidget(close_btn)
        layout.addLayout(bottom_row)

        self._refresh()

    # ------------------------------------------------------------------
    def _parse_status(self):
        rc, out, _ = run_git_command(self._repo_path, "status", "--porcelain")
        if rc != 0:
            return []
        lines = [l for l in out.splitlines() if l.strip()]
        result = []
        for line in lines:
            if len(line) >= 2:
                xy = line[:2]
                fp = line[2:].lstrip()
                result.append((xy, fp))
        return result

    def _status_label_for(self, xy):
        x, y = xy[0], xy[1]
        if xy == "??":
            return "New file", "#adb5bd"
        elif x == "A":
            return "Added", "#28a745"
        elif x == "D" or y == "D":
            return "Deleted", "#dc3545"
        elif x == "M" or y == "M":
            return "Modified", "#fd7e14"
        else:
            return xy, "#adb5bd"

    def _refresh(self):
        files = self._parse_status()
        n = len(files)
        self._info_label.setText(
            f"<b>{self._project_name}</b> has {n} uncommitted change(s)."
        )
        self._stash_btn.setEnabled(n > 0)

        fw = QWidget()
        fl = QVBoxLayout(fw)
        fl.setSpacing(4)
        fl.setContentsMargins(4, 4, 4, 4)

        for xy, fp in files:
            row = QHBoxLayout()
            row.setSpacing(6)

            status_text, color = self._status_label_for(xy)
            badge = QLabel(f"[{xy.strip() or xy}]")
            badge.setStyleSheet(f'font-family: "Courier New", Courier, monospace; color: {color}; min-width: 28px;')
            badge.setToolTip(status_text)

            name_lbl = QLabel(fp)
            name_lbl.setStyleSheet("font-family: 'Courier New', Courier, monospace;")
            name_lbl.setToolTip(fp)

            is_untracked = (xy == "??")

            diff_btn = QPushButton("Diff")
            diff_btn.setFixedWidth(48)
            diff_btn.setEnabled(not is_untracked)
            if is_untracked:
                diff_btn.setText("----")
                diff_btn.setToolTip("No diff for untracked files")
            diff_btn.clicked.connect(lambda checked, f=fp, s=xy: self._on_diff(f, s))

            stage_btn = QPushButton("Stage")
            stage_btn.setFixedWidth(52)
            stage_btn.clicked.connect(lambda checked, f=fp, s=xy: self._on_stage(f, s))

            discard_btn = QPushButton("Discard")
            discard_btn.setFixedWidth(60)
            discard_btn.clicked.connect(lambda checked, f=fp, s=xy: self._on_discard(f, s))

            row.addWidget(badge)
            row.addWidget(name_lbl, 1)
            row.addWidget(diff_btn)
            row.addWidget(stage_btn)
            row.addWidget(discard_btn)

            row_widget = QWidget()
            row_widget.setLayout(row)
            fl.addWidget(row_widget)

        fl.addStretch()
        self._scroll.setWidget(fw)

    # ------------------------------------------------------------------
    def _on_diff(self, fp, xy):
        # Unstaged changes: working tree vs index
        rc1, out1, err1 = run_git_command(self._repo_path, "diff", "--", fp)
        # Staged changes: index vs HEAD
        rc2, out2, err2 = run_git_command(self._repo_path, "diff", "--cached", "HEAD", "--", fp)
        out = "\n".join(x for x in (out1, out2) if x.strip())
        rc = 0 if (rc1 == 0 or rc2 == 0) else rc1
        err = "\n".join(x for x in (err1, err2) if x.strip())
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Diff — {fp}")
        dlg.resize(700, 480)
        vl = QVBoxLayout(dlg)
        te = QPlainTextEdit()
        font = QFont("Courier New", 9)
        font.setStyleHint(QFont.StyleHint.Monospace)
        te.setFont(font)
        te.setReadOnly(True)
        if out.strip():
            te.setPlainText(out)
        elif rc != 0:
            te.setPlainText(f"Error running diff:\n{err}")
        else:
            te.setPlainText("(no diff output)")
        vl.addWidget(te)
        close = QPushButton("Close")
        close.clicked.connect(dlg.accept)
        vl.addWidget(close)
        dlg.exec()

    def _on_stage(self, fp, xy):
        run_git_command(self._repo_path, "add", fp)
        self._refresh()

    def _on_discard(self, fp, xy):
        if xy == "??":
            ans = QMessageBox.question(
                self, "Discard untracked file",
                f"Permanently delete untracked file:\n{fp}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                run_git_command(self._repo_path, "clean", "-f", "--", fp)
        else:
            run_git_command(self._repo_path, "restore", fp)
        self._refresh()

    def _on_commit(self):
        msg = self._commit_msg.text().strip()
        if not msg:
            self._status_lbl.setText("Please enter a commit message.")
            self._status_lbl.setStyleSheet("color: #dc3545;")
            return
        rc, out, err = run_git_command(self._repo_path, "commit", "-m", msg)
        if rc == 0:
            self._commit_msg.clear()
            self._action = self.COMMITTED_ACTION
            self._status_lbl.setText(f"Committed: {out.splitlines()[0] if out else 'OK'}")
            self._status_lbl.setStyleSheet("color: #28a745;")
        else:
            self._status_lbl.setText(f"Commit failed: {err or out}")
            self._status_lbl.setStyleSheet("color: #dc3545;")
        self._refresh()

    def _on_push(self):
        if self._push_thread and self._push_thread.isRunning():
            return
        self._push_btn.setEnabled(False)
        self._status_lbl.setText("Pushing\u2026")
        self._status_lbl.setStyleSheet("")
        self._push_thread = GitPushThread(self._repo_path)
        self._push_thread.push_done.connect(self._on_push_done)
        self._push_thread.start()

    def _on_push_done(self, success, message):
        self._push_btn.setEnabled(True)
        if success:
            self._action = self.COMMITTED_ACTION
            self._status_lbl.setText(f"Push succeeded. {message}".strip())
            self._status_lbl.setStyleSheet("color: #28a745;")
        else:
            self._status_lbl.setText(f"Push failed: {message}")
            self._status_lbl.setStyleSheet("color: #dc3545;")

    def _on_stash(self):
        self._action = self.STASH_ACTION
        self.accept()

    def _on_close(self):
        self.reject()

    def chosen_action(self):
        return self._action


class SyncPreviewDialog(QDialog):
    """Shows incoming file changes before the user confirms a sync."""

    def __init__(self, project_name, incoming_files, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Files to Sync \u2014 {project_name}")
        self.setMinimumWidth(480)
        geom = load_window_geometry("sync_preview")
        if geom:
            self.resize(geom["width"], geom["height"])
            self.move(geom["x"], geom["y"])
        layout = QVBoxLayout(self)

        if incoming_files:
            info = QLabel(
                f"<b>{project_name}</b>: {len(incoming_files)} file(s) will be updated from remote:"
            )
        else:
            info = QLabel(
                f"<b>{project_name}</b>: No individual file changes detected in incoming commits."
            )
        info.setWordWrap(True)
        layout.addWidget(info)

        if incoming_files:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setMaximumHeight(220)
            fw = QWidget()
            fl = QVBoxLayout(fw)
            fl.setSpacing(2)
            _colors = {"A": "#28a745", "D": "#dc3545", "M": "#fd7e14", "R": "#17a2b8", "C": "#17a2b8"}
            for line in incoming_files:
                status_char = line[0].upper() if line else "M"
                color = _colors.get(status_char, "#adb5bd")
                lbl = QLabel(f"  {line}")
                lbl.setStyleSheet(f'font-family: "Courier New", Courier, monospace; color: {color};')
                fl.addWidget(lbl)
            fl.addStretch()
            scroll.setWidget(fw)
            layout.addWidget(scroll)

            legend = QLabel(
                '<span style="color:#28a745">A</span>=added &nbsp; '
                '<span style="color:#fd7e14">M</span>=modified &nbsp; '
                '<span style="color:#dc3545">D</span>=deleted &nbsp; '
                '<span style="color:#17a2b8">R/C</span>=renamed/copied'
            )
            legend.setTextFormat(Qt.TextFormat.RichText)
            layout.addWidget(legend)

        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.button(QDialogButtonBox.StandardButton.Ok).setText("Sync")
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def done(self, result):
        g = self.geometry()
        save_window_geometry("sync_preview", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })
        super().done(result)


class SyncHistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sync History")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        geom = load_window_geometry("sync_history")
        if geom:
            self.resize(geom["width"], geom["height"])
            self.move(geom["x"], geom["y"])
        layout = QVBoxLayout(self)

        title = QLabel("Sync History (newest first)")
        title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setSpacing(4)

        entries = SyncLogger.load_all()
        if not entries:
            container_layout.addWidget(QLabel("No history yet."))
        else:
            for entry in entries:
                frame = QFrame()
                frame.setFrameShape(QFrame.Shape.StyledPanel)
                frame_layout = QVBoxLayout(frame)
                frame_layout.setContentsMargins(6, 4, 6, 4)

                event = entry.get("event", "unknown")
                project = entry.get("project", "?")
                timestamp = entry.get("timestamp", "")

                text, color = self._format_entry(entry, event)

                top_line = QLabel(f"<b>{timestamp}</b> \u2014 {project}")
                top_line.setStyleSheet("color: #aaaaaa; font-size: 11px;")
                frame_layout.addWidget(top_line)

                detail = QLabel(text)
                detail.setStyleSheet(f"color: {color};")
                detail.setWordWrap(True)
                frame_layout.addWidget(detail)

                container_layout.addWidget(frame)

        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def done(self, result):
        g = self.geometry()
        save_window_geometry("sync_history", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })
        super().done(result)

    def _format_entry(self, entry, event):
        if event == "dirty_detected":
            return "Dirty tree detected", "#e6ac00"
        elif event == "dirty_conflict":
            files = entry.get("dirty_files", [])
            return f"Dirty conflict \u2014 {len(files)} file(s) uncommitted", "#fd7e14"
        elif event == "user_action":
            action = entry.get("action", "unknown")
            if action == "stash_pull_restore":
                return "User chose: Stash \u2192 Pull \u2192 Restore", "#007bff"
            else:
                return "User chose: Cancel", "#888888"
        elif event == "sync_result":
            success = entry.get("success", False)
            message = entry.get("message", "")
            via_stash = entry.get("via_stash", False)
            prefix = "(via stash) " if via_stash else ""
            if success:
                return f"{prefix}Sync succeeded", "#28a745"
            else:
                first_line = message.split("\n")[0] if message else "Unknown error"
                return f"{prefix}Sync failed: {first_line}", "#dc3545"
        else:
            return f"Event: {event}", "#888888"


class GitInfoDialog(QDialog):
    """Drill-down dialog showing git show / git log for a project."""

    def __init__(self, project_name, project_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Git Info — {project_name}")
        self.setMinimumSize(620, 520)
        self._name = project_name
        self._path = project_path
        geom = load_window_geometry("git_info")
        if geom:
            self.resize(geom["width"], geom["height"])
            self.move(geom["x"], geom["y"])
        self._zoom_manager = ZoomManager.instance()

        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        # ── Overview strip ────────────────────────────────────────
        ov_frame = QFrame()
        ov_frame.setFrameShape(QFrame.Shape.StyledPanel)
        ov_grid = QGridLayout(ov_frame)
        ov_grid.setContentsMargins(8, 6, 8, 6)
        ov_grid.setHorizontalSpacing(12)

        self._lbl_branch   = QLabel()
        self._lbl_tracking = QLabel()
        self._lbl_head     = QLabel()
        self._lbl_head.setStyleSheet("font-family: 'Courier New', Courier, monospace;")
        self._lbl_url      = QLabel()
        self._lbl_url.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 11px;")
        self._lbl_url.setWordWrap(True)
        self._copy_url_btn = QPushButton("Copy URL")
        self._copy_url_btn.setFixedWidth(90)
        self._copy_url_btn.clicked.connect(self._copy_url)
        self._open_repo_btn = QPushButton("Open local repo")
        self._open_repo_btn.setFixedWidth(90)
        self._open_repo_btn.clicked.connect(self._open_local_repo)

        ov_grid.addWidget(QLabel("<b>Branch:</b>"),   0, 0)
        ov_grid.addWidget(self._lbl_branch,           0, 1)
        ov_grid.addWidget(QLabel("<b>Tracking:</b>"), 0, 2)
        ov_grid.addWidget(self._lbl_tracking,         0, 3)
        ov_grid.addWidget(self._open_repo_btn,        0, 4)
        ov_grid.addWidget(QLabel("<b>HEAD:</b>"),     1, 0)
        ov_grid.addWidget(self._lbl_head,             1, 1)
        ov_grid.addWidget(QLabel("<b>URL:</b>"),      1, 2)
        ov_grid.addWidget(self._lbl_url,              1, 3)
        ov_grid.addWidget(self._copy_url_btn,         1, 4)
        ov_grid.setColumnStretch(3, 1)
        layout.addWidget(ov_frame)

        # ── Tabs ──────────────────────────────────────────────────
        self._tabs = QTabWidget()

        self._show_edit = QTextEdit()
        self._show_edit.setReadOnly(True)
        self._show_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._show_edit, "Latest Commit")

        self._log_edit = QTextEdit()
        self._log_edit.setReadOnly(True)
        self._log_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._log_edit, "Log (last 20)")

        self._gitshow_edit = QTextEdit()
        self._gitshow_edit.setReadOnly(True)
        self._gitshow_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._gitshow_edit, "Git Show")

        self._diff_edit = QTextEdit()
        self._diff_edit.setReadOnly(True)
        self._diff_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._diff_edit, "Git Diff")

        self._status_edit = QTextEdit()
        self._status_edit.setReadOnly(True)
        self._status_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._status_edit, "Git Status")

        self._stash_edit = QTextEdit()
        self._stash_edit.setReadOnly(True)
        self._stash_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._stash_edit, "Git Stash")

        self._remote_edit = QTextEdit()
        self._remote_edit.setReadOnly(True)
        self._remote_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._remote_edit, "Git Remote")

        self._branches_edit = QTextEdit()
        self._branches_edit.setReadOnly(True)
        self._branches_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._branches_edit, "Git Branches")

        self._tags_edit = QTextEdit()
        self._tags_edit.setReadOnly(True)
        self._tags_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._tags_edit, "Git Tags")

        self._config_edit = QTextEdit()
        self._config_edit.setReadOnly(True)
        self._config_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._config_edit, "Git Config")

        self._gitlog_edit = QTextEdit()
        self._gitlog_edit.setReadOnly(True)
        self._gitlog_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._gitlog_edit, "Git Log")

        blame_widget = QWidget()
        blame_layout = QVBoxLayout(blame_widget)
        blame_layout.setContentsMargins(4, 4, 4, 4)
        blame_layout.setSpacing(4)
        input_row = QHBoxLayout()
        self._blame_input = QLineEdit()
        self._blame_input.setPlaceholderText("Relative file path…")
        self._blame_input.setStyleSheet("font-family: 'Courier New', Courier, monospace;")
        self._blame_input.returnPressed.connect(self._run_blame)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_blame_file)
        show_btn = QPushButton("Show")
        show_btn.clicked.connect(self._run_blame)
        input_row.addWidget(self._blame_input)
        input_row.addWidget(browse_btn)
        input_row.addWidget(show_btn)
        self._blame_edit = QTextEdit()
        self._blame_edit.setReadOnly(True)
        self._blame_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        blame_layout.addLayout(input_row)
        blame_layout.addWidget(self._blame_edit)
        self._tabs.addTab(blame_widget, "Git Blame")

        grep_widget = QWidget()
        grep_layout = QVBoxLayout(grep_widget)
        grep_layout.setContentsMargins(4, 4, 4, 4)
        grep_layout.setSpacing(4)
        grep_row = QHBoxLayout()
        self._grep_pattern = QLineEdit()
        self._grep_pattern.setPlaceholderText("Search pattern…")
        self._grep_pattern.returnPressed.connect(self._run_grep)
        self._grep_glob = QLineEdit()
        self._grep_glob.setPlaceholderText("File glob (e.g. *.py) — optional")
        self._grep_glob.setFixedWidth(200)
        grep_btn = QPushButton("Search")
        grep_btn.clicked.connect(self._run_grep)
        grep_row.addWidget(self._grep_pattern)
        grep_row.addWidget(self._grep_glob)
        grep_row.addWidget(grep_btn)
        self._grep_edit = QTextEdit()
        self._grep_edit.setReadOnly(True)
        self._grep_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        grep_layout.addLayout(grep_row)
        grep_layout.addWidget(self._grep_edit)
        self._tabs.addTab(grep_widget, "Git Grep")

        self._shortlog_edit = QTextEdit()
        self._shortlog_edit.setReadOnly(True)
        self._shortlog_edit.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        self._tabs.addTab(self._shortlog_edit, "Git Shortlog")

        layout.addWidget(self._tabs)

        self._mono_edits = [
            self._show_edit, self._log_edit, self._gitshow_edit,
            self._diff_edit, self._status_edit, self._stash_edit,
            self._remote_edit, self._branches_edit, self._tags_edit,
            self._config_edit, self._gitlog_edit, self._blame_edit,
            self._grep_edit, self._shortlog_edit,
        ]
        self._mono_viewports = {edit.viewport() for edit in self._mono_edits}
        for edit in self._mono_edits:
            edit.viewport().installEventFilter(self)

        # ── Buttons ───────────────────────────────────────────────
        btn_row = QHBoxLayout()

        zoom_out_btn = QPushButton("−")
        zoom_out_btn.setFixedWidth(28)
        zoom_out_btn.setToolTip("Zoom Out (Ctrl+-)")
        zoom_out_btn.clicked.connect(self._zoom_out)

        self._zoom_label = QPushButton(f"{self._zoom_manager.get_zoom_percentage()}%")
        self._zoom_label.setFixedWidth(48)
        self._zoom_label.setToolTip("Reset Zoom (Ctrl+0)")
        self._zoom_label.setFlat(True)
        self._zoom_label.clicked.connect(self._zoom_reset)

        zoom_in_btn = QPushButton("+")
        zoom_in_btn.setFixedWidth(28)
        zoom_in_btn.setToolTip("Zoom In (Ctrl++)")
        zoom_in_btn.clicked.connect(self._zoom_in)

        btn_row.addWidget(zoom_out_btn)
        btn_row.addWidget(self._zoom_label)
        btn_row.addWidget(zoom_in_btn)
        btn_row.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._populate)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._zoom_manager.zoom_changed.connect(self._on_zoom_changed)
        self._apply_mono_font()

        self._populate()

    # ── helpers ──────────────────────────────────────────────────

    def _git(self, *args):
        rc, out, _ = run_git_command(self._path, *args)
        return out.strip() if rc == 0 else ""

    def _git_text(self, *args):
        rc, out, err = run_git_command(self._path, *args)
        return out if rc == 0 else f"(error: {err})"

    def _copy_url(self):
        url = getattr(self, "_remote_url", "")
        if url and url != "(no remote)":
            QApplication.clipboard().setText(url)
            self._copy_url_btn.setText("Copied!")
            QTimer.singleShot(1500, lambda: self._copy_url_btn.setText("Copy URL"))

    def _open_local_repo(self):
        import subprocess, shutil, sys
        path = self._path
        if sys.platform == "win32":
            if shutil.which("wt"):
                subprocess.Popen(["wt", "-d", path])
            else:
                subprocess.Popen(["powershell", "-NoExit", "-Command", f"Set-Location '{path}'"],
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            # Linux/macOS: try common terminal emulators in order
            for term, args in [
                ("gnome-terminal", ["--working-directory", path]),
                ("x-terminal-emulator", [f"--working-directory={path}"]),
                ("xterm", ["-e", f"cd '{path}' && $SHELL"]),
                ("konsole", ["--workdir", path]),
                ("tilix", ["--working-directory", path]),
                ("xfce4-terminal", ["--working-directory", path]),
            ]:
                if shutil.which(term):
                    subprocess.Popen([term] + args)
                    return

    def _populate(self):
        branch   = self._git("branch", "--show-current") or "(detached HEAD)"
        tracking = self._git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}") or "(none)"
        head_sha = self._git("rev-parse", "--short", "HEAD") or "?"
        url      = self._git("remote", "get-url", "origin") or "(no remote)"
        self._remote_url = url

        self._lbl_branch.setText(branch)
        self._lbl_tracking.setText(tracking)
        self._lbl_head.setText(head_sha)
        self._lbl_url.setText(url)

        self._show_edit.setPlainText(self._git_text("show", "--stat", "HEAD"))
        self._gitshow_edit.setPlainText(self._git_text("show", "HEAD"))
        diff_out = self._git_text("diff")
        self._diff_edit.setPlainText(diff_out if diff_out.strip() else "(no unstaged changes)")
        self._status_edit.setPlainText(self._git_text("status"))
        stash_out = self._git_text("stash", "list")
        self._stash_edit.setPlainText(stash_out if stash_out.strip() else "(no stashes)")
        self._remote_edit.setPlainText(self._git_text("remote", "-v"))
        self._branches_edit.setPlainText(self._git_text("branch", "-a", "-vv"))
        tags_out = self._git_text("tag", "-n")
        self._tags_edit.setPlainText(tags_out if tags_out.strip() else "(no tags)")
        self._config_edit.setPlainText(self._git_text("config", "--local", "--list"))
        self._gitlog_edit.setPlainText(
            self._git_text("log", "--oneline", "--graph", "--decorate", "--all")
        )
        self._shortlog_edit.setPlainText(self._git_text("shortlog", "-sne", "--all"))
        first_file = self._git(
            "diff-tree", "--no-commit-id", "-r", "--name-only", "HEAD"
        ).splitlines()
        if first_file and not self._blame_input.text():
            self._blame_input.setText(first_file[0])
        self._log_edit.setPlainText(
            self._git_text(
                "log",
                "--pretty=format:%h  %<(14,trunc)%ar  %<(20,trunc)%an  %s",
                "-20",
            )
        )

    def _browse_blame_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select File for Blame", self._path)
        if path:
            rel = os.path.relpath(path, self._path).replace("\\", "/")
            self._blame_input.setText(rel)
            self._run_blame()

    def _run_blame(self):
        filepath = self._blame_input.text().strip()
        if not filepath:
            self._blame_edit.setPlainText("Enter a file path above and click Show.")
            return
        out = self._git_text("blame", filepath)
        self._blame_edit.setPlainText(out if out.strip() else f"(no blame output for '{filepath}')")

    def _run_grep(self):
        pattern = self._grep_pattern.text().strip()
        if not pattern:
            self._grep_edit.setPlainText("Enter a search pattern above and click Search.")
            return
        args = ["grep", "-n", "--heading", pattern]
        glob = self._grep_glob.text().strip()
        if glob:
            args += ["--", glob]
        out = self._git_text(*args)
        self._grep_edit.setPlainText(out if out.strip() else f"(no matches for '{pattern}')")

    # ── Zoom ─────────────────────────────────────────────────────

    def _zoom_in(self):
        self._zoom_manager.zoom_in(QApplication.instance())

    def _zoom_out(self):
        self._zoom_manager.zoom_out(QApplication.instance())

    def _zoom_reset(self):
        self._zoom_manager.reset_zoom(QApplication.instance())

    def _apply_mono_font(self):
        factor = self._zoom_manager.get_current_zoom()
        size = max(8, int(12 * factor))
        ss = f'font-family: "Courier New", Courier, monospace; font-size: {size}px;'
        for edit in self._mono_edits:
            edit.setStyleSheet(ss)

    def _on_zoom_changed(self, factor: float):
        self._zoom_label.setText(f"{int(factor * 100)}%")
        self._apply_mono_font()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            app = QApplication.instance()
            key = event.key()
            if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
                self._zoom_manager.zoom_in(app)
                event.accept()
                return
            elif key == Qt.Key.Key_Minus:
                self._zoom_manager.zoom_out(app)
                event.accept()
                return
            elif key == Qt.Key.Key_0:
                self._zoom_manager.reset_zoom(app)
                event.accept()
                return
        super().keyPressEvent(event)

    def done(self, result):
        g = self.geometry()
        save_window_geometry("git_info", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })
        super().done(result)

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.Wheel
                and obj in self._mono_viewports
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            app = QApplication.instance()
            if event.angleDelta().y() > 0:
                self._zoom_manager.zoom_in(app)
            elif event.angleDelta().y() < 0:
                self._zoom_manager.zoom_out(app)
            return True  # consume — don't pass to QTextEdit
        return super().eventFilter(obj, event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            app = QApplication.instance()
            if event.angleDelta().y() > 0:
                self._zoom_manager.zoom_in(app)
            elif event.angleDelta().y() < 0:
                self._zoom_manager.zoom_out(app)
            event.accept()
        else:
            super().wheelEvent(event)


class ClaudeResponseDialog(QDialog):
    def __init__(self, project_name, response, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Claude's Suggestion — {project_name}")
        self.setMinimumWidth(540)
        self.setMinimumHeight(400)
        layout = QVBoxLayout(self)

        title = QLabel(f"Claude's suggestion for <b>{project_name}</b>:")
        title.setWordWrap(True)
        layout.addWidget(title)

        text_area = QTextEdit()
        text_area.setReadOnly(True)
        text_area.setPlainText(response)
        text_area.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
        layout.addWidget(text_area)

        btn_layout = QHBoxLayout()
        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(response))
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(copy_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)


class GitHubScanDialog(QDialog):
    """Reports GitHub repos with recent commits that are not in the GSC project list."""

    def __init__(self, missing_repos: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("GitHub Scan — Untracked Active Repos")
        self.setMinimumWidth(640)
        self.setMinimumHeight(320)
        layout = QVBoxLayout(self)

        if missing_repos:
            info = QLabel(
                f"Found <b>{len(missing_repos)}</b> GitHub repo(s) with commits in the last 7 days "
                f"that are not in your GSC project list:"
            )
        else:
            info = QLabel(
                "All of your recently active GitHub repos are already tracked in GSC. Nothing to add."
            )
        info.setWordWrap(True)
        layout.addWidget(info)

        if missing_repos:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            fw = QWidget()
            fl = QVBoxLayout(fw)
            fl.setSpacing(4)
            fl.setContentsMargins(4, 4, 4, 4)

            for name, url, pushed_at, version in sorted(missing_repos, key=lambda x: x[2], reverse=True):
                row = QHBoxLayout()
                name_lbl = QLabel(f"<b>{name}</b>")
                name_lbl.setFixedWidth(240)
                ver_lbl = QLabel(version)
                ver_lbl.setStyleSheet("color: #888888;")
                ver_lbl.setFixedWidth(90)
                date_str = pushed_at[:10] if pushed_at else ""
                date_lbl = QLabel(date_str)
                date_lbl.setStyleSheet("color: #888888;")
                date_lbl.setFixedWidth(90)
                open_btn = QPushButton("Open")
                open_btn.setFixedWidth(55)
                open_btn.clicked.connect(lambda checked, u=url: QDesktopServices.openUrl(QUrl(u)))
                row.addWidget(name_lbl)
                row.addWidget(ver_lbl)
                row.addWidget(date_lbl)
                row.addWidget(open_btn)
                row.addStretch()
                rw = QWidget()
                rw.setLayout(row)
                fl.addWidget(rw)

            fl.addStretch()
            scroll.setWidget(fw)
            layout.addWidget(scroll)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(self.accept)
        layout.addWidget(btn_box)


class RecentGitHubReposDialog(QDialog):
    """Lists the most recently pushed GitHub repos, highlighting those with no local clone."""

    def __init__(self, repos: list, scan_roots: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recent Active GitHub Repos")
        self.setMinimumSize(560, 320)
        self.resize(820, 560)
        geom = load_window_geometry("recent_github_repos")
        if geom:
            self.resize(geom["width"], geom["height"])
            self.move(geom["x"], geom["y"])
        layout = QVBoxLayout(self)

        # Pick a highlight that stays readable on both dark and light themes.
        dark = self.palette().base().color().lightness() < 128
        bg, fg = ("#5a4300", "#ffe08a") if dark else ("#ffe9a8", "#4a3500")

        missing = sum(1 for r in repos if not r["local_paths"])
        roots = ", ".join(scan_roots)
        info = QLabel(
            f"Your {len(repos)} most recently pushed GitHub repos, newest first. "
            f"<span style='background-color:{bg}; color:{fg};'>&nbsp;Highlighted&nbsp;</span> "
            f"= not found on this computer (<b>{missing}</b>)."
        )
        info.setToolTip(f"Looked in: {roots}, plus projects added to GSC")
        info.setWordWrap(True)
        layout.addWidget(info)

        home = os.path.expanduser("~")
        self._table = QTableWidget(len(repos), 4)
        self._table.setHorizontalHeaderLabels(["Repository", "Last push", "Visibility", "Local folder"])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        for row, repo in enumerate(repos):
            pushed = datetime.datetime.fromisoformat(repo["pushedAt"].replace("Z", "+00:00"))
            visibility = "Private" if repo.get("isPrivate") else "Public"
            if repo.get("isArchived"):
                visibility += ", archived"
            paths = repo["local_paths"]
            if paths:
                local = paths[0].replace(home, "~", 1)
                if len(paths) > 1:
                    local += f"  (+{len(paths) - 1} more)"
            else:
                local = "Not on this computer"
            texts = [repo["nameWithOwner"], pushed.astimezone().strftime("%Y-%m-%d %H:%M"),
                     visibility, local]
            tips = [repo.get("description") or "", "", "",
                    "\n".join(paths) or f"Looked in: {roots}, plus projects added to GSC"]
            for col, (text, tip) in enumerate(zip(texts, tips)):
                item = QTableWidgetItem(text)
                item.setToolTip(tip)
                if not paths:
                    item.setBackground(QColor(bg))
                    item.setForeground(QColor(fg))
                self._table.setItem(row, col, item)
            self._table.item(row, 0).setData(Qt.ItemDataRole.UserRole, repo["url"])
        self._table.resizeColumnsToContents()
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.cellDoubleClicked.connect(lambda row, _col: self._open_row(row))
        self._table.itemSelectionChanged.connect(
            lambda: self._open_btn.setEnabled(bool(self._table.selectedItems())))
        layout.addWidget(self._table)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self._open_btn = btn_box.addButton("Open on GitHub", QDialogButtonBox.ButtonRole.ActionRole)
        self._open_btn.setEnabled(False)
        self._open_btn.setToolTip("Open the selected repo in your browser (or double-click its row)")
        self._open_btn.clicked.connect(lambda: self._open_row(self._table.currentRow()))
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def _open_row(self, row):
        item = self._table.item(row, 0)
        if item:
            QDesktopServices.openUrl(QUrl(item.data(Qt.ItemDataRole.UserRole)))

    def done(self, result):
        g = self.geometry()
        save_window_geometry("recent_github_repos", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })
        super().done(result)


class PreferencesDialog(QDialog):
    def __init__(self, prefs, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferences")
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.auto_refresh_spin = QSpinBox()
        self.auto_refresh_spin.setRange(0, 120)
        self.auto_refresh_spin.setValue(prefs.get("auto_refresh_interval", 0))
        self.auto_refresh_spin.setSpecialValueText("Disabled")
        self.auto_refresh_spin.setSuffix(" min")
        form.addRow("Auto-refresh interval:", self.auto_refresh_spin)

        self.auto_check_cb = QCheckBox()
        self.auto_check_cb.setChecked(prefs.get("auto_check_on_launch", True))
        form.addRow("Auto-check on launch:", self.auto_check_cb)

        self.theme_combo = QComboBox()
        registry = get_theme_registry()
        self._theme_names = []
        for name, theme in registry.get_all_themes().items():
            self._theme_names.append(name)
            self.theme_combo.addItem(theme.display_name)
        current_theme = prefs.get("theme", "dark")
        if current_theme in self._theme_names:
            self.theme_combo.setCurrentIndex(self._theme_names.index(current_theme))
        form.addRow("Theme:", self.theme_combo)

        # ── Project list ──
        self.list_mode_combo = QComboBox()
        self.list_mode_combo.addItem("Most recently active", "recent")
        self.list_mode_combo.addItem("Manual list", "manual")
        mode_idx = self.list_mode_combo.findData(prefs.get("project_list_mode", "recent"))
        self.list_mode_combo.setCurrentIndex(max(0, mode_idx))
        form.addRow("Project list:", self.list_mode_combo)

        self.recent_count_spin = QSpinBox()
        self.recent_count_spin.setRange(1, 100)
        self.recent_count_spin.setValue(int(prefs.get("recent_project_count", 15)))
        self.recent_count_spin.setSuffix(" projects")
        form.addRow("Show most recent:", self.recent_count_spin)

        self.scan_roots_edit = QLineEdit("; ".join(prefs.get("scan_roots") or ["~/Projects"]))
        self.scan_roots_edit.setToolTip(
            "Folders searched for git repos (up to 4 levels deep). Separate several with ';'."
        )
        form.addRow("Scan folders:", self.scan_roots_edit)

        self.github_activity_cb = QCheckBox()
        self.github_activity_cb.setChecked(prefs.get("use_github_activity", True))
        self.github_activity_cb.setToolTip(
            "Also rank by GitHub push time (via gh), so work pushed from another\n"
            "machine moves a project up the list before it is fetched here."
        )
        form.addRow("Include GitHub push activity:", self.github_activity_cb)

        self.clear_hidden = False
        hidden_count = len(_load_path_list("hidden_projects"))
        self._unhide_btn = QPushButton(f"Unhide {hidden_count} removed project(s)")
        self._unhide_btn.setEnabled(hidden_count > 0)
        self._unhide_btn.setToolTip("Projects removed from the recent list stay hidden until unhidden here.")
        self._unhide_btn.clicked.connect(self._on_unhide)
        form.addRow("Hidden projects:", self._unhide_btn)

        def _sync_enabled():
            recent = self.list_mode_combo.currentData() == "recent"
            for w in (self.recent_count_spin, self.scan_roots_edit, self.github_activity_cb):
                w.setEnabled(recent)
        self.list_mode_combo.currentIndexChanged.connect(_sync_enabled)
        _sync_enabled()

        layout.addLayout(form)

        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def _on_unhide(self):
        self.clear_hidden = True
        self._unhide_btn.setText("Will unhide on OK")
        self._unhide_btn.setEnabled(False)

    def get_preferences(self):
        roots = [r.strip() for r in self.scan_roots_edit.text().split(";") if r.strip()]
        return {
            "auto_refresh_interval": self.auto_refresh_spin.value(),
            "auto_check_on_launch": self.auto_check_cb.isChecked(),
            "theme": self._theme_names[self.theme_combo.currentIndex()],
            "project_list_mode": self.list_mode_combo.currentData(),
            "recent_project_count": self.recent_count_spin.value(),
            "scan_roots": roots or ["~/Projects"],
            "use_github_activity": self.github_activity_cb.isChecked(),
        }


def _show_text_file_dialog(parent, title, file_path):
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumSize(620, 520)
    layout = QVBoxLayout(dlg)
    text_area = QTextEdit()
    text_area.setReadOnly(True)
    text_area.setStyleSheet("font-family: 'Courier New', Courier, monospace; font-size: 12px;")
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            text_area.setPlainText(f.read())
    except Exception as e:
        text_area.setPlainText(f"Could not load file:\n{e}")
    layout.addWidget(text_area)
    close_btn = QPushButton("Close")
    close_btn.clicked.connect(dlg.accept)
    layout.addWidget(close_btn)
    dlg.exec()


class DocViewerDialog(QDialog):
    """Renders a markdown document (changelog, user guide) in a themed QTextBrowser.
    Falls back to plain text if the `markdown` library is unavailable."""

    def __init__(self, title, markdown_text, source_note=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(800, 560)
        layout = QVBoxLayout(self)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)

        html = self._render(markdown_text)
        if html is None:
            browser.setPlainText(markdown_text)
        else:
            browser.setHtml(html)

        layout.addWidget(browser)

        if source_note:
            source_label = QLabel(f"Source: {source_note}")
            source_label.setStyleSheet("color: #888888; font-style: italic;")
            f = source_label.font()
            f.setPointSizeF(f.pointSizeF() * 0.85)
            source_label.setFont(f)
            source_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            layout.addWidget(source_label)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(self.accept)
        layout.addWidget(btn_box)

    def _render(self, markdown_text):
        """Return themed HTML string, or None if markdown library is unavailable."""
        try:
            import markdown as _md
        except ImportError:
            return None

        body = _md.markdown(
            markdown_text,
            extensions=["fenced_code", "tables", "nl2br", "toc"],
        )

        palette = QApplication.instance().palette()
        bg = palette.color(palette.ColorRole.Window)
        is_dark = (bg.red() + bg.green() + bg.blue()) / 3 < 128
        if is_dark:
            page_css = "background:#1e1e1e; color:#c8c8c8;"
            code_css = "background:#2d2d2d; color:#ccc;"
            border_color = "#555"
        else:
            page_css = "background:#ffffff; color:#212529;"
            code_css = "background:#f5f5f5; color:#333;"
            border_color = "#ccc"

        return f"""<!DOCTYPE html><html><head><style>
body {{ {page_css} font-family: sans-serif; padding: 14px; line-height: 1.5; }}
h1, h2, h3 {{ border-bottom: 1px solid {border_color}; padding-bottom: 4px; }}
code {{ {code_css} font-family: "Courier New", Courier, monospace; border-radius: 3px; padding: 2px 5px; }}
pre {{ {code_css} font-family: "Courier New", Courier, monospace; padding: 10px; border-radius: 4px; overflow-x: auto; }}
pre code {{ padding: 0; background: none; }}
table {{ border-collapse: collapse; width: 100%; margin: 8px 0; }}
th, td {{ border: 1px solid {border_color}; padding: 6px 10px; }}
th {{ font-weight: bold; }}
a {{ color: #58a6ff; }}
blockquote {{ border-left: 4px solid {border_color}; margin: 0; padding-left: 12px; color: #888; }}
</style></head><body>{body}</body></html>"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Git Sync Checker v{__version__}")
        self.setMinimumSize(500, 300)
        self.setWindowIcon(icons.app_icon())
        self._restore_geometry("main")
        self._setup_menu_bar()

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        header_row = QHBoxLayout()

        header = QLabel("Project Sync Status")
        _header_font = header.font()
        _header_font.setBold(True)
        header.setFont(_header_font)
        header_row.addWidget(header)

        header_row.addStretch()

        self.last_refresh_label = QLabel("Last refreshed: —")
        self.last_refresh_label.setStyleSheet("color: #888888;")
        self.last_refresh_label.setFont(QApplication.instance().font())
        self.last_refresh_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header_row.addWidget(self.last_refresh_label)

        main_layout.addLayout(header_row)

        refresh_row = QHBoxLayout()
        refresh_row.addStretch()
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.start_check)
        refresh_row.addWidget(self.refresh_btn)
        refresh_row.addStretch()
        main_layout.addLayout(refresh_row)

        self.status_frame = QFrame()
        self.status_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.status_layout = QGridLayout(self.status_frame)
        self.status_layout.setHorizontalSpacing(10)
        self.status_layout.setColumnStretch(1, 1)
        main_layout.addWidget(self.status_frame)

        self._prefs = load_preferences()
        if self._recent_mode():
            # The list is built by discovery; don't flash the manual list first.
            PROJECT_PATHS[:] = []
            PROJECT_NAMES[:] = []

        self.project_widgets: dict[str, dict[str, Any]] = {}
        self._initialize_project_ui()


        self.git_thread: Optional[QThread] = None
        self._discovery_thread: Optional[ProjectDiscoveryThread] = None
        self._sync_threads: list[GitSyncThread] = []
        self._stash_threads: list[GitStashSyncThread] = []
        self._claude_threads: list[ClaudeResponseThread] = []
        self._github_scan_thread: Optional[GitHubScanThread] = None
        self._recent_github_thread: Optional[RecentGitHubReposThread] = None
        self._dirty_state: dict[str, bool] = {}
        self._last_results: dict[str, tuple] = {}

        if self._recent_mode() and not self._prefs.get("auto_check_on_launch", True):
            self._discover_projects(then_check=False)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.start_check)
        self._apply_auto_refresh()
        self._apply_theme()

        self.zoom_manager = ZoomManager.instance()
        self.zoom_manager.zoom_changed.connect(self._on_zoom_changed)

    def _clear_project_ui(self):
        while self.status_layout.count():
            item = self.status_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.project_widgets.clear()


    def _initialize_project_ui(self):
        self._clear_project_ui()
        fm = QFontMetrics(QApplication.instance().font())
        max_name_width = max((fm.horizontalAdvance(n) for n in PROJECT_NAMES), default=80) + 20
        for i, name in enumerate(PROJECT_NAMES):
            row = self.create_project_row(name, max_name_width)
            self.project_widgets[name] = row
            for col, widget in enumerate(row["widgets"]):
                self.status_layout.addWidget(widget, i, col)


    def create_project_row(self, name, name_width):
        path = PROJECT_PATHS[PROJECT_NAMES.index(name)]
        pinned = self._recent_mode() and _norm_path(path) in PROJECT_PINNED
        name_label = QPushButton(f"📌 {name}" if pinned else name)
        name_label.setFlat(True)
        name_label.setCursor(Qt.CursorShape.PointingHandCursor)
        tip = f"Click to view git details for {name}\n{path}"
        ts = PROJECT_ACTIVITY.get(_norm_path(path))
        if ts:
            tip += "\nLast activity: " + datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
        if pinned:
            tip += "\nPinned (added manually)"
        name_label.setToolTip(tip)
        name_label.setStyleSheet("text-align: left; padding: 2px 0px; font-weight: bold;")
        name_label.setFixedWidth(name_width)
        name_label.clicked.connect(lambda: self.show_git_info(name))

        version_label = QLabel("—")
        version_label.setFixedWidth(125)
        version_label.setStyleSheet("color: #888888;")
        # On Windows, setStyleSheet() can reset the widget font to the system
        # default instead of inheriting from app.setFont(). Re-apply explicitly.
        version_label.setFont(QApplication.instance().font())
        version_label.setToolTip("Latest git tag, or last commit date if untagged")

        status_label = QLabel("⏳ Checking...")

        count_label = QLabel("")
        count_label.setFixedWidth(60)

        sync_btn = QPushButton("Sync")
        sync_btn.setEnabled(False)
        sync_btn.clicked.connect(lambda: self.sync_project(name))

        claude_btn = QPushButton("Get Help")
        claude_btn.clicked.connect(lambda: self.ask_claude(name))

        delete_btn = QPushButton("Remove")
        delete_btn.clicked.connect(lambda: self.delete_project(name))

        widgets = [name_label, version_label, status_label, count_label, sync_btn, claude_btn, delete_btn]
        row = {"widgets": widgets, "name": name_label, "version": version_label, "status": status_label, "count": count_label, "sync_btn": sync_btn, "claude_btn": claude_btn}
        return row

    def _recent_mode(self):
        return self._prefs.get("project_list_mode", "recent") == "recent"

    def _syncs_running(self):
        return any(t.isRunning() for t in self._sync_threads + self._stash_threads)

    def start_check(self):
        if (self.git_thread and self.git_thread.isRunning()) or \
                (self._discovery_thread and self._discovery_thread.isRunning()):
            return
        # Rebuilding the rows mid-sync would drop the sync's progress display.
        if self._recent_mode() and not self._syncs_running():
            self._discover_projects(then_check=True)
        else:
            self._start_status_check()

    def _discover_projects(self, then_check):
        self.refresh_btn.setEnabled(False)
        self.statusBar().showMessage("Finding recently active projects…")
        self._discovery_thread = ProjectDiscoveryThread(self._prefs)
        self._discovery_thread.discovered.connect(
            lambda rows: self._on_projects_discovered(rows, then_check))
        self._discovery_thread.start()

    def _on_projects_discovered(self, rows, then_check):
        self.statusBar().clearMessage()
        if rows:  # on failure keep the current list rather than blanking it
            paths = [r[0] for r in rows]
            PROJECT_ACTIVITY.clear()
            PROJECT_ACTIVITY.update({_norm_path(p): ts for p, ts, _ in rows})
            PROJECT_PINNED.clear()
            PROJECT_PINNED.update(_norm_path(p) for p, _, pinned in rows if pinned)
            if paths != PROJECT_PATHS or not self.project_widgets:
                PROJECT_PATHS[:] = paths
                PROJECT_NAMES[:] = _unique_names(paths)
                self._initialize_project_ui()
        elif not PROJECT_PATHS:
            self.statusBar().showMessage(
                "No git repos with a remote found — check Scan folders in Edit > Preferences.")
        if then_check:
            self._start_status_check()
        else:
            self.refresh_btn.setEnabled(True)

    def _start_status_check(self):
        self.refresh_btn.setEnabled(False)
        for row in self.project_widgets.values():
            row["status"].setText("⏳ Checking...")
            row["status"].setStyleSheet("")
            row["count"].setText("")

        self.git_thread = GitCheckThread(PROJECT_PATHS, PROJECT_NAMES)
        self.git_thread.result_ready.connect(self.on_result_ready)
        self.git_thread.finished.connect(self.on_finished)
        self.git_thread.start()

    def on_result_ready(self, name, status, ahead, behind, dirty, stash_count, version, version_tip):
        row = self.project_widgets.get(name)
        if row is None:
            return
        self._last_results[name] = (name, status, ahead, behind, dirty, stash_count, version, version_tip)
        self._dirty_state[name] = dirty
        row["version"].setText(version)
        row["version"].setToolTip(version_tip)

        row["status"].setToolTip("")

        if status == "error":
            row["status"].setText("❌ Error")
            row["status"].setStyleSheet("color: #888888;")
        elif status == "synced":
            row["status"].setText("✓ In Sync")
            row["status"].setStyleSheet("color: #28a745;")
        elif status == "ahead":
            row["status"].setText("↑ Ahead")
            row["status"].setStyleSheet("color: #007bff;")
            row["count"].setText(f"+{ahead}")
        elif status == "behind":
            row["status"].setText("↓ Behind")
            row["status"].setStyleSheet("color: #fd7e14;")
            row["count"].setText(f"-{behind}")
        elif status == "diverged":
            row["status"].setText("⇅ Diverged")
            row["status"].setStyleSheet("color: #dc3545;")
            row["count"].setText(f"+{ahead} -{behind}")

        if dirty and status != "error":
            row["status"].setText(row["status"].text() + " \u26a0")
            if status == "synced":
                row["status"].setStyleSheet("color: #e6ac00;")

        if dirty:
            SyncLogger.log({"event": "dirty_detected", "project": name})

        if stash_count > 0:
            row["status"].setText(row["status"].text() + " 📦")
            stash_tip = f"{stash_count} stash(es) found — may be a leftover from a failed sync.\nOpen Git Info > Stash tab to review."
            existing_tip = row["status"].toolTip()
            row["status"].setToolTip((existing_tip + "\n" + stash_tip).strip() if existing_tip else stash_tip)

        row["sync_btn"].setEnabled(status == "behind" or (dirty and status != "error"))

    def on_finished(self):
        self.refresh_btn.setEnabled(True)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.last_refresh_label.setText(f"Last refreshed: {ts}")

    def sync_project(self, name):
        idx = PROJECT_NAMES.index(name)
        path = PROJECT_PATHS[idx]
        row = self.project_widgets[name]

        # Show incoming-file preview; user must confirm before syncing proceeds.
        rc_prev, prev_out, _ = run_git_command(path, "diff", "HEAD..@{u}", "--name-status")
        incoming_files = [l for l in prev_out.splitlines() if l.strip()] if rc_prev == 0 else []
        preview = SyncPreviewDialog(name, incoming_files, parent=self)
        if preview.exec() != QDialog.DialogCode.Accepted:
            return

        if self._dirty_state.get(name, False):
            dlg = UncommittedChangesDialog(name, path, parent=self)
            dlg.exec()
            action = dlg.chosen_action()
            if action == UncommittedChangesDialog.CLOSE_ACTION:
                SyncLogger.log({"event": "user_action", "project": name, "action": "cancel"})
                return
            elif action == UncommittedChangesDialog.COMMITTED_ACTION:
                SyncLogger.log({"event": "user_action", "project": name, "action": "committed_in_dialog"})
                self.start_check()
                return
            # else STASH_ACTION → fall through to stash thread
            SyncLogger.log({"event": "user_action", "project": name, "action": "stash_pull_restore"})
            row["sync_btn"].setEnabled(False)
            row["status"].setText("\u23f3 Stashing...")
            row["status"].setStyleSheet("")
            row["count"].setText("")
            thread = GitStashSyncThread(name, path)
            thread.sync_done.connect(self.on_sync_done)
            thread.start()
            self._stash_threads.append(thread)
            return

        row["sync_btn"].setEnabled(False)
        row["status"].setText("⏳ Syncing...")
        row["status"].setStyleSheet("")
        row["count"].setText("")

        thread = GitSyncThread(name, path)
        thread.sync_done.connect(self.on_sync_done)
        thread.start()
        self._sync_threads.append(thread)

    def on_sync_done(self, name, success, message):
        SyncLogger.log({"event": "sync_result", "project": name, "success": success, "message": message})
        row = self.project_widgets.get(name)
        if row is None:
            return
        if success:
            self._dirty_state[name] = False
            row["status"].setText("⏳ Checking...")
            row["status"].setStyleSheet("")
            self.start_check()
        else:
            row["status"].setText("❌ Sync failed — ask Claude Code?")
            row["status"].setStyleSheet("color: #888888;")
            row["status"].setToolTip(message)
            row["sync_btn"].setEnabled(True)
            QMessageBox.warning(self, "Sync Failed",
                                f"{name}:\n{message}\n\nTip: ask Claude Code to help fix this.")

    def ask_claude(self, name):
        idx = PROJECT_NAMES.index(name)
        path = PROJECT_PATHS[idx]
        row = self.project_widgets[name]

        status_text = row["status"].text()
        error_msg   = row["status"].toolTip()
        dirty       = self._dirty_state.get(name, False)

        _, status_out, _ = run_git_command(path, "status")
        _, log_out,    _ = run_git_command(path, "log", "--oneline", "-5")

        dirty_section = ""
        if dirty:
            _, porcelain, _ = run_git_command(path, "status", "--porcelain")
            dirty_section = f"\nUncommitted changes:\n{porcelain}"

        error_section = f"\nLast error:\n{error_msg}" if error_msg else ""

        prompt = (
            f"I'm using git-sync-checker to monitor git repos.\n\n"
            f"Project: {name}\nPath: {path}\nStatus: {status_text}"
            f"{error_section}{dirty_section}\n\n"
            f"Git status:\n{status_out}\n\n"
            f"Recent commits:\n{log_out}\n\n"
            f"Please diagnose this git issue and suggest clear, practical steps to fix it."
        )

        row["claude_btn"].setEnabled(False)
        row["claude_btn"].setText("⏳ Asking...")

        thread = ClaudeResponseThread(name, path, prompt)
        thread.response_ready.connect(self.on_claude_response)
        thread.start()
        self._claude_threads.append(thread)

    def on_claude_response(self, name, success, response):
        row = self.project_widgets.get(name)
        if row is not None:
            row["claude_btn"].setEnabled(True)
            row["claude_btn"].setText("Get Help")
        if success:
            ClaudeResponseDialog(name, response, parent=self).exec()
        else:
            QMessageBox.warning(self, "Claude Error",
                                f"Could not get a response:\n{response}")

    def add_project_dialog(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Project Directory")
        if not directory:
            return

        new_key = _norm_path(directory)
        if self._recent_mode():
            # In recent mode, adding a project pins it: always shown, whatever its activity.
            pinned = _load_path_list("pinned_projects")
            if new_key in {_norm_path(p) for p in pinned}:
                QMessageBox.warning(self, "Duplicate Project", "This project is already pinned.")
                return
            _save_path_list("pinned_projects", pinned + [directory])
            hidden = [p for p in _load_path_list("hidden_projects") if _norm_path(p) != new_key]
            _save_path_list("hidden_projects", hidden)
            self.start_check()
            return

        if new_key in {_norm_path(p) for p in PROJECT_PATHS}:
            QMessageBox.warning(self, "Duplicate Project", "This project is already in the list.")
            return
        PROJECT_PATHS.append(directory)
        PROJECT_NAMES[:] = _unique_names(PROJECT_PATHS)
        save_projects(PROJECT_PATHS)
        self._initialize_project_ui()
        self.start_check()

    def delete_project(self, name):
        if name not in PROJECT_NAMES:
            QMessageBox.warning(self, "Error", f"Project '{name}' not found.")
            return
        path = PROJECT_PATHS[PROJECT_NAMES.index(name)]
        recent = self._recent_mode()
        question = (f"Hide project '{name}' from the recent list?\n\n"
                    "It stays hidden even when active. Unhide it in Edit > Preferences."
                    if recent else f"Are you sure you want to remove project '{name}'?")
        reply = QMessageBox.question(self, "Remove Project", question,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return

        if recent:
            key = _norm_path(path)
            _save_path_list("hidden_projects", _load_path_list("hidden_projects") + [path])
            pinned = [p for p in _load_path_list("pinned_projects") if _norm_path(p) != key]
            _save_path_list("pinned_projects", pinned)
            # Rebuild so the next most recent project takes its slot.
            self.start_check()
            return

        idx = PROJECT_NAMES.index(name)
        PROJECT_PATHS.pop(idx)
        PROJECT_NAMES.pop(idx)
        save_projects(PROJECT_PATHS)
        self._initialize_project_ui()
        QMessageBox.information(self, "Project Removed", f"Project '{name}' has been removed.")

    def show_history_dialog(self):
        SyncHistoryDialog(parent=self).exec()

    def show_git_info(self, name):
        idx = PROJECT_NAMES.index(name)
        GitInfoDialog(name, PROJECT_PATHS[idx], parent=self).exec()

    # ------------------------------------------------------------------ menu

    def _setup_menu_bar(self):
        menu_bar = self.menuBar()

        # File
        file_menu = menu_bar.addMenu("&File")
        exit_action = QAction("E&xit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Edit
        edit_menu = menu_bar.addMenu("&Edit")
        add_project_action = QAction("&Add Project", self)
        add_project_action.triggered.connect(self.add_project_dialog)
        edit_menu.addAction(add_project_action)
        scan_github_action = QAction("Scan &GitHub for New Projects…", self)
        scan_github_action.triggered.connect(self._action_github_scan)
        edit_menu.addAction(scan_github_action)
        edit_menu.addSeparator()
        prefs_action = QAction("&Preferences", self)
        prefs_action.triggered.connect(self._action_preferences)
        edit_menu.addAction(prefs_action)

        # View
        view_menu = menu_bar.addMenu("&View")

        refresh_action = QAction("&Refresh", self)
        refresh_action.triggered.connect(self.start_check)
        view_menu.addAction(refresh_action)

        f5_action = QAction(self)
        f5_action.setShortcut("F5")
        f5_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        f5_action.triggered.connect(self.start_check)
        self.addAction(f5_action)

        view_menu.addSeparator()

        zoom_in_action = QAction("Zoom &In", self)
        zoom_in_action.setShortcut("Ctrl++")
        zoom_in_action.triggered.connect(self._zoom_in)
        view_menu.addAction(zoom_in_action)

        zoom_in_alt = QAction(self)
        zoom_in_alt.setShortcut("Ctrl+=")
        zoom_in_alt.triggered.connect(self._zoom_in)
        self.addAction(zoom_in_alt)

        zoom_out_action = QAction("Zoom &Out", self)
        zoom_out_action.setShortcut("Ctrl+-")
        zoom_out_action.triggered.connect(self._zoom_out)
        view_menu.addAction(zoom_out_action)

        view_menu.addSeparator()
        zoom_reset_action = QAction("&Reset Zoom", self)
        zoom_reset_action.setShortcut("Ctrl+0")
        zoom_reset_action.triggered.connect(self._zoom_reset)
        view_menu.addAction(zoom_reset_action)

        view_menu.addSeparator()
        history_action = QAction("&History", self)
        history_action.triggered.connect(self.show_history_dialog)
        view_menu.addAction(history_action)
        recent_github_action = QAction("Recent active &GitHub repos…", self)
        recent_github_action.triggered.connect(self._action_recent_github_repos)
        view_menu.addAction(recent_github_action)

        # Help
        help_menu = menu_bar.addMenu("&Help")
        changelog_action = QAction("&Changelog", self)
        changelog_action.triggered.connect(self._action_changelog)
        help_menu.addAction(changelog_action)
        userguide_action = QAction("&User Guide", self)
        userguide_action.triggered.connect(self._action_user_guide)
        help_menu.addAction(userguide_action)
        issuelog_action = QAction("&Issue Log", self)
        issuelog_action.triggered.connect(self._action_issue_log)
        help_menu.addAction(issuelog_action)
        help_menu.addSeparator()
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._action_about)
        help_menu.addAction(about_action)

    def _apply_auto_refresh(self):
        self._refresh_timer.stop()
        interval_min = self._prefs.get("auto_refresh_interval", 0)
        if interval_min > 0:
            self._refresh_timer.start(interval_min * 60 * 1000)

    def _apply_theme(self):
        theme_name = self._prefs.get("theme", "dark")
        palette = get_fusion_palette(theme_name)
        QApplication.instance().setPalette(palette)

    def _action_preferences(self):
        dlg = PreferencesDialog(self._prefs, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            old_prefs = self._prefs
            self._prefs = dlg.get_preferences()
            save_preferences(self._prefs)
            self._apply_auto_refresh()
            self._apply_theme()

            if dlg.clear_hidden:
                _save_path_list("hidden_projects", [])
            list_keys = ("project_list_mode", "recent_project_count", "scan_roots", "use_github_activity")
            if dlg.clear_hidden or any(old_prefs.get(k) != self._prefs.get(k) for k in list_keys):
                if not self._recent_mode():
                    paths, _ = load_projects()
                    PROJECT_PATHS[:] = paths
                    PROJECT_NAMES[:] = _unique_names(paths)
                    self._initialize_project_ui()
                self.start_check()

    def _action_github_scan(self):
        if self._github_scan_thread and self._github_scan_thread.isRunning():
            return
        self.statusBar().showMessage("Scanning GitHub for recently active repos…")
        self._github_scan_thread = GitHubScanThread()
        self._github_scan_thread.scan_done.connect(self._on_github_scan_done)
        self._github_scan_thread.start()

    def _on_github_scan_done(self, missing_repos: list, error: str):
        self.statusBar().clearMessage()
        if error:
            QMessageBox.warning(self, "GitHub Scan Error", error)
            return
        GitHubScanDialog(missing_repos, parent=self).exec()

    def _action_recent_github_repos(self):
        if self._recent_github_thread and self._recent_github_thread.isRunning():
            return
        self.statusBar().showMessage("Loading recent GitHub repos…")
        roots = self._prefs.get("scan_roots") or ["~/Projects"]
        self._recent_github_thread = RecentGitHubReposThread(roots)
        self._recent_github_thread.repos_ready.connect(
            lambda repos, error: self._on_recent_github_repos(repos, error, roots))
        self._recent_github_thread.start()

    def _on_recent_github_repos(self, repos: list, error: str, roots: list):
        self.statusBar().clearMessage()
        if error:
            QMessageBox.warning(self, "Recent Active GitHub Repos", error)
            return
        RecentGitHubReposDialog(repos, roots, parent=self).exec()

    def _action_changelog(self):
        local = _get_bundled_path("CHANGELOG.md")
        github = "https://raw.githubusercontent.com/juren53/git-sync-checker/master/CHANGELOG.md"
        content, note = _load_doc_with_fallback(local, github, "Changelog")
        DocViewerDialog("Changelog", content, note, parent=self).exec()

    def _action_issue_log(self):
        QDesktopServices.openUrl(QUrl("https://github.com/juren53/git-sync-checker/issues"))

    def _action_user_guide(self):
        local = _get_bundled_path("README.md")
        github = "https://raw.githubusercontent.com/juren53/git-sync-checker/master/README.md"
        content, note = _load_doc_with_fallback(local, github, "User Guide")
        DocViewerDialog("User Guide", content, note, parent=self).exec()

    def _zoom_in(self):
        app = QApplication.instance()
        self.zoom_manager.zoom_in(app)

    def _zoom_out(self):
        app = QApplication.instance()
        self.zoom_manager.zoom_out(app)

    def _zoom_reset(self):
        app = QApplication.instance()
        self.zoom_manager.reset_zoom(app)

    def _on_zoom_changed(self, factor: float):
        self._initialize_project_ui()
        for args in self._last_results.values():
            self.on_result_ready(*args)
        zoom_pct = self.zoom_manager.get_zoom_percentage()
        self.statusBar().showMessage(f"Zoom: {zoom_pct}%", 2000)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            app = QApplication.instance()
            if event.angleDelta().y() > 0:
                self.zoom_manager.zoom_in(app)
            elif event.angleDelta().y() < 0:
                self.zoom_manager.zoom_out(app)
            event.accept()
        else:
            super().wheelEvent(event)

    def _restore_geometry(self, key):
        geom = load_window_geometry(key)
        if geom:
            self.resize(geom["width"], geom["height"])
            self.move(geom["x"], geom["y"])

    def closeEvent(self, event):
        g = self.geometry()
        save_window_geometry("main", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })
        app = QApplication.instance()
        self.zoom_manager.save_zoom_preference(app)
        event.accept()

    def _action_about(self):
        identity = AppIdentity(
            name="Git Sync Checker",
            short_name="GSC",
            version=__version__,
            description="A PyQt6 desktop app that monitors git repository sync status.",
            features=[
                "Monitor multiple git repositories",
                "Sync behind repos with one click",
                "Stash \u2192 Pull \u2192 Restore for dirty repos",
                "Get Help via Claude Code integration",
                "Persistent sync history log",
            ],
        )
        info = gather_info(identity, caller_file=__file__)
        dlg = AboutDialog(info, parent=self)
        font = dlg.font()
        font.setPointSize(int(font.pointSize() * 1.15))
        dlg.setFont(font)
        dlg.exec()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setOrganizationName("juren")
    app.setApplicationName("Git Sync Checker")
    app.setDesktopFileName("git-sync-checker")
    app.setWindowIcon(icons.app_icon())

    # ── Single-instance guard ──────────────────────────────────────
    _INSTANCE_KEY = "git-sync-checker"
    socket = QLocalSocket()
    socket.connectToServer(_INSTANCE_KEY)
    if socket.waitForConnected(500):
        # Another instance is already running — ask it to raise itself
        socket.write(b"raise")
        socket.flush()
        socket.disconnectFromServer()
        sys.exit(0)

    instance_server = QLocalServer()
    QLocalServer.removeServer(_INSTANCE_KEY)  # clear any stale socket
    instance_server.listen(_INSTANCE_KEY)
    # ──────────────────────────────────────────────────────────────

    zoom_mgr = ZoomManager.instance()
    zoom_mgr.initialize_base_font(app)
    zoom_mgr.apply_saved_zoom(app)

    window = MainWindow()

    def _on_new_instance():
        conn = instance_server.nextPendingConnection()
        if conn:
            conn.waitForReadyRead(200)
            conn.disconnectFromServer()
        window.setWindowState(
            window.windowState() & ~Qt.WindowState.WindowMinimized
        )
        window.raise_()
        window.activateWindow()

    instance_server.newConnection.connect(_on_new_instance)

    window.show()
    icons.set_taskbar_icon(window, app_id="com.juren.git-sync-checker")
    if window._prefs.get("auto_check_on_launch", True):
        window.start_check()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
