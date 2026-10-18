# Solutions (spoilers)

Run commands in a freshly generated challenge folder using PowerShell.
These solutions assume you have not made additional commits or edits.
Only challenge 4 intentionally uses `reset --hard`, on the disposable local lab.

## 1. Accidentally staged file

```powershell
git status
git diff --staged
git restore --staged scratch.txt
git commit -m "Practice staging only the intended file"
git show --stat HEAD
git status --short
```

The commit changes only notes.txt; status lists `?? scratch.txt`.

## 2. Unwanted edits

```powershell
git diff
git restore notes.txt
Get-Content notes.txt
git status --short
```

The text is `Release day: Friday`; status prints nothing.

## 3. Incomplete last commit

```powershell
Set-Content welcome.txt 'Welcome to Git practice'
git add welcome.txt credits.txt
git commit --amend -m "Add welcome and credits"
git show --stat HEAD
git rev-list --count HEAD
git status --short
```

The latest commit includes both files, the count is 2, and status is clean.
Amending replaces the latest commit with a new hash; use it for unshared work.

## 4. Wrong branch

```powershell
$misplaced = git rev-parse main
git switch feature
git cherry-pick $misplaced
git switch main
git reset --hard HEAD~1
git log --all --oneline --graph
git show feature:feature.txt
git status --short
```

main points to the baseline; feature contains the feature file. Save the work
on feature before resetting main. `reset --hard` discards tracked local edits;
these commands apply to this clean, unshared lab only.

## 5. Interrupted work

```powershell
git stash push -u -m "Unfinished feature"
git switch main
Set-Content status.txt 'Hotfix shipped'
git add status.txt
git commit -m "Ship hotfix"
git switch feature
git stash pop
git status --short
git stash list
git show main:status.txt
```

feature has app.txt modified and ideas.txt untracked; the stash list is empty.
The hotfix exists on main, while your unfinished feature remains uncommitted.

## 6. Merge conflict

```powershell
Set-Content greeting.txt 'Hello, team and friends!'
git add greeting.txt
git commit -m "Merge both greetings"
git show -s --format=%P HEAD
git status --short
```

There are two parent hashes and a clean working tree. The greeting contains
the combined text and no conflict markers.

## 7. Rebase conflict

```powershell
Set-Content greeting.txt 'Hello from main and feature'
git add greeting.txt
git -c core.editor=true rebase --continue
git log --oneline --graph --all
git merge-base --is-ancestor main feature
git status
```

The ancestor command exits 0. You are on feature with a clean tree, no rebase
in progress, and three commits in a straight line. `core.editor=true` skips
the message editor for this one command; the original message is retained.

## 8. Revert a shared mistake

```powershell
git revert --no-edit bad-release
Get-Content mode.txt
Get-Content release-notes.txt
git merge-base --is-ancestor shared-tip HEAD
git log --oneline
```

mode.txt is `safe`, useful docs remain, the ancestor check exits 0, and there
are four commits including the revert. No previous commit was rewritten.

## 9. Recover a lost commit

```powershell
git reflog
# Find "Work made in detached HEAD" and substitute its hash below:
git switch -c recovered-work <lost-commit-hash>
Get-Content rescue.txt
git log --oneline --all --graph
git status --short
```

Replace the placeholder (including angle brackets) with the actual hash.
recovered-work contains the recovered file and main is still one commit behind.
Reflogs are local and expire; they are not a substitute for backups or pushing.

## 10. Find a regression

```powershell
git bisect start
git bisect bad main
git bisect good start-good
git bisect run powershell -NoProfile -ExecutionPolicy Bypass -File ./check.ps1
$firstBad = git rev-parse refs/bisect/bad
git bisect reset
Set-Content answer.txt $firstBad
git show --stat $firstBad
git status --short
```

On macOS/Linux or when using PowerShell 7, replace the `git bisect run` line with:

```powershell
git bisect run pwsh -NoProfile -File ./check.ps1
```

The first bad commit is `Update iteration 4`. You are back on main with only
answer.txt untracked. Its full hash should match `git rev-parse 'main~3'`.
