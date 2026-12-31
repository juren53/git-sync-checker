**Diagnosis:** this is a harmless divergence, and I expect it to reconcile without conflicts. The checker says "Behind", but the branch is actually both ahead and behind: `master` has 1 commit GitHub doesn't, and GitHub has 2 you don't have locally. Both sides started from `01acc2f` (Dec 10).

| Where | Commit | Change |
|---|---|---|
| Local only | `34b58eb` (Dec 30, 16:00) | Adds `Search-for photos-of-Condors-at-Kagel.md` |
| GitHub only | `a9a7819` (Dec 30, 13:31) | Updates Addendum A (Python exception) |
| GitHub only | `8a3c010` (Dec 30, 13:42) | Renames the naming FAQs and policy drafts to SFN |

**Cause:** the two GitHub commits were pushed earlier today under the `juren53` identity, probably from another machine or clone. The condor commit was then made here without pulling first.

**Conflict risk:** very low, because the two sides touch completely different files. Your working tree is clean, so there is nothing to stash.

## Fix

```bash
cd /home/juren/Projects/JAUs-bio
git pull --rebase origin master
git push origin master
git status
```

The rebase replays your condor commit on top of the two GitHub commits, keeping the history linear. Its hash will change, which is fine because it hasn't been pushed. `git status` should finish with "up to date with 'origin/master'".

- **If you prefer a merge commit:** use `git pull --no-rebase origin master` instead, then push.
- **If the rebase unexpectedly conflicts:** `git rebase --abort` puts everything back as it was.
- **Avoid:** `git push --force`, which would erase the two GitHub commits, and `git reset --hard origin/master`, which would drop your condor commit from the branch.

## Preventing it

Pull before you start work on each machine. You can also make rebasing the default for this repo:

```bash
git config pull.rebase true
```

I haven't changed anything. My `git fetch` needed approval and didn't run, so this reflects the last time this clone fetched. The pull will pick up anything newer.

Want me to run the rebase and push for you? The condor filename also has a space in it, which your SFN convention rules out, so I could rename it at the same time.
