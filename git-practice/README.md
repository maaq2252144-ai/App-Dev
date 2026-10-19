# 20 hands-on Git challenges

These exercises simulate common Git mistakes in small, separate repositories.
The setup script creates real commits, branches, and conflicts. Your clone of
App-Dev is only the source of the exercises; solve them in the generated folder.
Every learner gets their own copy. No GitHub write access is required.

## Get started

Requirements: Git and Windows PowerShell 5.1 or PowerShell 7 (`pwsh` on macOS/Linux).
Run these commands from a terminal:

```sh
git clone --depth 1 --single-branch --branch codex/git-practice-01 https://github.com/maaq2252144-ai/App-Dev.git
cd App-Dev
```

In PowerShell, create challenge 1:

```powershell
./git-practice/Start-Challenge.ps1 -Number 1
```

If Windows blocks running the script, after reviewing its contents, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ./git-practice/Start-Challenge.ps1 -Number 1
```

On macOS/Linux, you can launch it from your terminal with:

```sh
pwsh -NoProfile -File ./git-practice/Start-Challenge.ps1 -Number 1
```

The script prints a new folder in your system's temporary directory. `cd` to
that exact folder, then read `TASK.md` and run `git status`. You can instead
choose a new destination with `-Destination "C:/git-labs/challenge-01"` (or an
absolute path on your OS). The destination must not already exist. Re-running
setup without a destination creates a fresh attempt; it never resets an attempt.
Temporary folders may be cleared by your OS, so use `-Destination` to keep work.

The generated repos have a local practice identity and no remote. Their commits
use `Git Learner <learner@example.invalid>` without changing your global Git
settings. Commands in the hints/solutions assume your terminal is in that
generated repo. Git may open your configured editor during rebase or revert.

## Challenges

| # | Difficulty | Situation | Finish line |
|---|---|---|---|
| 1 | Easy | Accidentally staged a scratch file | Commit only notes; scratch stays untracked |
| 2 | Easy | Unwanted edits to a tracked file | Restore the original tracked content |
| 3 | Easy | Last commit has a typo and a missing file | Amend it into one complete commit |
| 4 | Medium | Committed work on the wrong branch | Move the work to feature; restore main |
| 5 | Medium | Need to switch branches with unfinished work | Stash, make a hotfix, then restore your work |
| 6 | Medium | Two branches changed the same line | Resolve a merge conflict and finish the merge |
| 7 | Hard | Feature rebase conflicts with main | Resolve it and finish a linear history |
| 8 | Hard | A bad commit was already shared | Revert it while preserving later useful work |
| 9 | Hard | Lost a commit made in detached HEAD | Recover it onto a named branch via reflog |
| 10 | Hard | A regression appeared somewhere in history | Use bisect to identify its first bad commit |
| 11 | Easy | main has not diverged from feature | Integrate with a fast-forward only |
| 12 | Easy | Team wants an explicit merge record | Merge with --no-ff and keep two parents |
| 13 | Medium | Three feature commits belong in one change | Squash-merge without rewriting feature |
| 14 | Medium | One branch deleted a file another edited | Resolve a modify/delete merge conflict |
| 15 | Medium | You started merging the wrong branch | Abort, then integrate the correct hotfix |
| 16 | Medium | main advanced during feature development | Rebase two commits onto main yourself |
| 17 | Hard | Two replayed commits each conflict | Resolve and continue twice without skipping |
| 18 | Hard | A stacked branch has an unwanted dependency | Transplant only its work with rebase --onto |
| 19 | Hard | One useful topic commit conflicts with main | Complete a cherry-pick without unrelated work |
| 20 | Hard | A shared merge introduced a bad feature | Revert the merge using the correct mainline |

Start each with the matching `-Number` (1 through 20). Setup deliberately leaves
conflicts in 6, 7, 14, 15, 17, and 19; conflict messages are expected.
Challenges 8 and 20 simulate shared history locally: no exercise pushes to a
real remote.

For the new merging/rebasing series, start here from your App-Dev folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ./git-practice/Start-Challenge.ps1 -Number 11
```

Change 11 to any number through 20. Enter the printed folder, read `TASK.md`,
and inspect `git status` and `git log --oneline --graph --all` before changing
anything. Challenges 11, 12, 13, 16, 18, and 20 require you to start the operation
yourself; the others begin partway through an operation.

In a conflict, editing the file is only the first step. Stage the resolution,
then finish the operation: commit a merge, continue a rebase, or continue a
cherry-pick. If a rebase stops again, resolve the next commit too. The task's
finish line includes the final branch and history, not just the file contents.

Try the task first. [Hints](HINTS.md) give a nudge;
[solutions](SOLUTIONS.md) contain commands and ways to check your answer.

The older `CHALLENGE.md`, `notes.txt`, and `scratch.txt` beside this README belong
to the original chat exercise. The numbered setup script works independently.
