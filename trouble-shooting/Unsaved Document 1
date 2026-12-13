I diagnosed this without changing anything. Your local `main` has no unique work, so the fix is to reset it to `origin/main`.

## What happened
- **The two branches share no history.** `git merge-base main origin/main` finds no common commit, and each side starts from a different first commit (`070fc05` locally, `bafc241` on the remote). The history on GitHub was rewritten at some point, probably with `git filter-repo`, a BFG cleanup, or a rebase. Every commit got a new ID, so git sees 263 local and 297 remote commits that look unrelated. The rewritten copy you pushed may have been made on another machine.
- **Your local work is already on the remote under new IDs.** Your local tip `1791b49` ("Add Windows EXE Properties/Details metadata…", 2026-03-09) contains exactly the same files as remote commit `446759f`, which has the same message and timestamp. Their tree hashes match: `842567a8…`.
- **The remote has moved on.** It has about 34 newer commits, from March through November 2026, up to `c1d7e05` (Release v0.3.3a). This clone stopped updating at v0.2.2.

## Fix
Don't use `git pull` or `git merge` here. With no shared history, git would either refuse ("refusing to merge unrelated histories") or produce a messy merge that duplicates all 263 commits.

```bash
cd /home/jure/Projects/tag-writer
git branch backup/pre-rewrite-main main   # safety net (optional)
git fetch origin
git reset --hard origin/main
```

Your working tree is clean, so the reset won't lose any uncommitted changes. After it runs, `git status` should show "up to date with 'origin/main'". Once you're satisfied, you can delete the backup branch with `git branch -D backup/pre-rewrite-main`.

## Afterwards
- **Other clones:** Any other copy of this repo made before the rewrite will show the same "Diverged" status. Apply the same reset there, after checking that it has no unpushed work. Comparing tree hashes, as I did above, is a quick way to confirm.
- **Dependencies:** The remote is now at v0.3.3a and includes a PyQt6 version fix for a desktop launcher crash. Re-run `pip install -r requirements.txt` in your venv after the reset.

I can run the reset for you if you want.
