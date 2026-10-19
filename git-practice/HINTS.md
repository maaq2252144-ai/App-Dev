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

11. `--ff-only` refuses a merge if Git would need a merge commit. Compare branch
    hashes afterward.
12. `--no-ff` asks Git to keep a merge commit even when a fast-forward is possible.
13. `git merge --squash` stages the combined changes but does not make a commit.
    Commit them yourself. The feature branch stays untouched.
14. A modify/delete conflict may have no text markers. `git status` explains it.
    Keeping the file means staging its desired contents, rather than deleting it.
15. `git merge --abort` cancels the current merge. Check the restored state before
    merging the correct branch.
16. Start on feature, then rebase onto main. Compare the graph before and after.
    The feature commits get new parents and hashes; main stays put.
17. A rebase replays one commit at a time. Resolving the first conflict does not
    resolve a later commit. Inspect status after each continuation; do not skip.
18. `git rebase --onto NEW_BASE OLD_BASE BRANCH` replays the commits in
    `OLD_BASE..BRANCH` onto NEW_BASE. Which branch tip excludes the A dependency?
19. Cherry-pick copies one commit's patch, rather than all its ancestors. Resolve,
    stage, and use `git cherry-pick --continue`.
20. Reverting a merge requires `-m` to choose the parent you want to treat as the
    mainline. Inspect `git show -s --format=%P merged-feature`. In this lab the
    first parent is main before integration. Reverting does not erase history.
