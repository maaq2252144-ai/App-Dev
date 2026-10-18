# Hints

Paths here are relative to the generated challenge repo.

1. Compare `git diff` with `git diff --staged`. `git restore --staged` changes
   the staging area; plain `git restore` changes your working file.
2. Restore the working file from the index. You have no staged changes here.
3. Stage the fix and the forgotten file, then use `git commit --amend`.
4. Inspect `git log --all --oneline --graph`. Cherry-pick onto feature first.
   Once the work is safe there, move main back one commit.
5. An ordinary stash does not save untracked files. Look up `git stash push -u`.
6. Read the conflict markers; edit the file into the desired final text, stage,
   and commit. A merge combines two lines of history.
7. Edit and stage the conflicted file, then use `git rebase --continue`.
   A rebase replays commits and changes their hashes.
8. `git revert` creates an inverse commit. `git reset` moves a branch pointer
   and does not meet this exercise's requirement to preserve shared history.
9. `git reflog` records recent local HEAD movements, including detached commits.
   Create a branch at the lost commit hash before making more changes.
10. Mark the current revision bad and `start-good` good. Test each revision with
    `./check.ps1`, or let `git bisect run` launch PowerShell automatically.
    Save the full first-bad hash before `git bisect reset`.
