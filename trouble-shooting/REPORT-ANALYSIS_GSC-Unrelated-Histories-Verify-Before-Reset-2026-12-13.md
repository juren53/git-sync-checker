I've found the cause. The rest of my checks were blocked by permission prompts, so the step that confirms your local commits are all on the remote is left for you to run (step 1 below).

## What's wrong

This isn't an ordinary divergence: **your local `master` and `origin/master` share no commits at all.** Both histories start with the same first commit ("Initial commit: HSTL Photo Framework setup", 2025-10-06), but the commit IDs differ (`b7b7ceb` locally vs `4154bab` on the remote). The same is true for every later commit.

That means **the remote history was rewritten from the very first commit and force-pushed.** Common causes are `git filter-repo` or BFG (to remove large files or secrets) or a rewrite of author names. The name change from "Jim Uren" to "Jim U'Ren" in later commits hints at a rewrite of name/email details, but that's a guess.

The timeline:
- **Local:** 348 commits, the newest from 2026-03-14 ("added gdk pixbuf issues doc").
- **Remote:** 362 commits, the newest from 2026-11-30 ("Contingency procedure: reword Status line").

So the remote probably holds your 348 commits in rewritten form, plus about 14 newer ones made from another clone. This copy just never got updated after the rewrite.

**Don't run `git pull`** as the checker suggests. Merging two unrelated histories would double every commit, and if the rewrite removed files on purpose, a merge would bring them back.

## How to fix it

**1. Check that nothing exists only locally.** Your newest commits should already be on the remote:
```bash
cd /home/jure/Projects/HST-Metadata
git fetch origin
git log origin/master --oneline --grep='gdk pixbuf'
git log origin/master --oneline --grep='BitPerSample'
```
If these print matches, your work is on the remote. To compare everything at once:
```bash
diff <(git log --format='%ad|%s' --date=iso origin/master | sort) \
     <(git log --format='%ad|%s' --date=iso HEAD | sort) | grep '^>'
```
Any lines printed are local commits missing from the remote. No output means everything is accounted for.

**2a. If nothing is missing (the likely case),** reset to the remote, keeping a backup branch first:
```bash
git branch backup/pre-rewrite-master    # safety net
git reset --hard origin/master
```
Your working tree is clean, so no uncommitted work is lost. Delete the backup branch once you're happy with the result.

**2b. If some local commits are missing,** copy just those onto the remote history:
```bash
git branch backup/pre-rewrite-master
git reset --hard origin/master
git cherry-pick <hash1> <hash2> ...     # from the backup branch, oldest first
git push
```

**3. Optional cleanup.** After a rewrite, old objects (possibly including the large files or secrets that were removed) stay in this clone. Once you no longer need the backup:
```bash
git branch -D backup/pre-rewrite-master
git reflog expire --expire=now --all && git gc --prune=now
```

Any other clones of this repo from before the rewrite will show the same ⇅ Diverged status and need the same fix. A fresh `git clone` also works.

If you allow the `git log` commands, I can run the step 1 check and do the reset for you.
