I couldn't do a test merge because those commands needed approval, but the commit lists show what happened and the fix is simple.

## What happened

Your laptop and GitHub each picked up commits the other doesn't have, starting from the same point:

| Side | Commits | Files touched |
|---|---|---|
| **Only on your laptop (1)** | `595518b` Add golf course banquet options (Dec 9) | `trips/LA-2027-01/party-venue-shortlist.md` |
| **Only on GitHub (5)** | `454af6f`, `ee85f50` ignore boarding pass PDFs; `c1bdfe5` expand Morro Bay options; `5e7aca2` note bounced San Antonio Winery CC address; `2278064` add Windows on the Water to the status table (all Dec 8) | `.gitignore`, `trips/LA-2027-01/party-venue-shortlist.md` |

The 5 GitHub commits were made on Dec 8, some under the `juren53` name, so probably from another machine or the GitHub web editor. This laptop never pulled them. Then the golf course commit was made here on Dec 9 on top of the older copy. Nothing is lost. The two histories just need to be combined.

**Risk:** the `.gitignore` changes will combine cleanly. Both sides edited `party-venue-shortlist.md`, so there could be a conflict there. If your golf course section is in a different part of the file from the Morro Bay, status table and San Antonio edits, git will combine them on its own.

My view of GitHub may also be out of date, because I couldn't fetch.

## Fix

```bash
cd ~/Projects/trip-planning
git fetch origin
git pull --rebase origin master   # replays your golf-course commit on top of the 5 remote ones
git push origin master
```

I suggest rebasing because it gives a straight history with no extra "merge" commit, and it only rewrites the one commit that exists only on this laptop. If you'd rather merge, `git pull --no-rebase` works too.

**If it stops with a conflict in `party-venue-shortlist.md`:**
1. Open the file and look for the `<<<<<<<` / `=======` / `>>>>>>>` markers. Keep both sides' content (the golf courses and the Morro Bay / Windows on the Water / San Antonio edits), then delete the markers.
2. Run `git add trips/LA-2027-01/party-venue-shortlist.md`, then `git rebase --continue`.
3. Run `git push origin master`.
4. If you need to back out at any point, `git rebase --abort` puts everything back how it was.

## To prevent it

Run `git pull` before editing on a machine you haven't used for a while, especially when you're switching between this laptop, another computer and GitHub's web editor. You can also set `git config --global pull.rebase true` so that a plain `git pull` always rebases.

If you approve the git commands, I can run the fetch, rebase and push for you and sort out any conflict in the shortlist.
