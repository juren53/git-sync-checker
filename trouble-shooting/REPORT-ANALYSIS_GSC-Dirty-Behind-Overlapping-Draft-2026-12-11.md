Your local changes are an **earlier draft of the work in the 2 incoming commits**, so the fix is to set the draft aside and pull. Nothing needs merging.

## What's going on

`origin/master` has 2 commits that aren't on this machine. They were probably made from another machine or session:

- `9a05b71` Linux: add System Menu entry and `vtw` command on PATH
- `74e9377` CHANGELOG: Unreleased entry for Linux menu entry and `vtw` command

Every one of your uncommitted files is part of that same feature:

| Local file | Incoming version |
|---|---|
| `CHANGELOG.md` | Same `[Unreleased]` "Linux System Menu entry" item, plus the `vtw` command and `run.sh` changes |
| `README.md` | Same "System Menu" install section, plus `vtw path/to/video.mp4` usage |
| `src/main.py` | Same `app.setDesktopFileName("vtw")` line, one line higher in the file |
| `assets/VTW.desktop` (untracked) | Added by the incoming commit |
| `install-desktop.sh` (untracked) | Added by the incoming commit. Yours is 1559 bytes; the incoming one is larger because it also links `~/.local/bin/vtw` |

The incoming version does everything yours does, plus the `vtw` command and the `run.sh` symlink fixes.

**Why a plain `git pull` would fail:** the incoming commits change the same lines in all three modified files. They also add `assets/VTW.desktop` and `install-desktop.sh`, which already exist here as untracked files. Git refuses to overwrite either.

`temp/` holds only `ICON_3D-movie-reel.jpg`, the source photo left over from the icon work. It has nothing to do with this problem.

## Fix

```bash
cd ~/Projects/video-tag-writer

# 1. Stash the draft (temp/ is left out)
git stash push -u -m "local draft of Linux menu entry" -- \
    CHANGELOG.md README.md src/main.py assets/VTW.desktop install-desktop.sh

# 2. Fast-forward to origin
git pull --ff-only

# 3. Optional: check that the draft has nothing the committed version lacks
git stash show -p stash@{0}

# 4. Throw the draft away
git stash drop

# 5. Re-run the installer so the `vtw` command gets linked too
./install-desktop.sh
```

For `temp/`, either delete it, since `assets/ICON_vtw_reel_photo.jpg` already holds the photo the icon is built from, or add `temp/` to `.gitignore` so it stops showing as untracked.

One more thing: the incoming `CHANGELOG.md` entry is hard-wrapped at a fixed column, which breaks your no-hard-wraps rule. I can unwrap it after you pull if you'd like.

I haven't run any of these commands. Tell me if you want me to do them.
