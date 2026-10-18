# Challenge 1: Accidentally staged a file

You updated notes.txt, but accidentally staged scratch.txt too.
The scratch file contains pretend data only.

Your task:
1. Inspect the working tree and staged changes.
2. Unstage git-practice/scratch.txt while keeping the file on disk.
3. Commit only the update to git-practice/notes.txt with the message:
   Practice staging only the intended file

Success means:
- notes.txt has your new commit.
- scratch.txt still exists and is untracked.
- You are still on codex/git-practice-01.

Start with: git status
Inspect staged changes with: git diff --staged

Ask for a hint if you get stuck. Tell me when you finish so I can check it
and prepare the next challenge.
