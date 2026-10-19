[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 20)]
    [int]$Number,
    [string]$Destination
)

$ErrorActionPreference = 'Stop'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git first.' }
if (-not $Destination) {
    $Destination = Join-Path ([IO.Path]::GetTempPath()) ('git-challenge-{0:00}-{1}' -f $Number, [guid]::NewGuid().ToString('N').Substring(0, 8))
}
$Destination = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $Destination) { throw "Destination already exists: $Destination. Choose a new folder." }

function G {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git command failed: git $($args -join ' ')" }
}
function Write-LabFile([string]$Name, [string]$Content) {
    [IO.File]::WriteAllText((Join-Path $Destination $Name), ($Content + "`n"), [Text.UTF8Encoding]::new($false))
}
function Save-Step([string]$Message) {
    G add --all
    G commit -m $Message
}
function Expect-Conflict([string[]]$GitArguments) {
    # Windows PowerShell exposes native stderr as error records. Git writes
    # ordinary progress there too, so capture it without treating it as fatal.
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = & git @GitArguments 2>&1
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    $output | ForEach-Object { Write-Host "$_" }
    if ($code -ne 1) { throw "Expected a conflict, got exit code $code." }
    $unmerged = & git ls-files -u
    if (-not $unmerged) { throw 'Expected unmerged files, but none were found.' }
}

$tasks = @{
    1 = 'Both notes.txt and scratch.txt are staged. Commit ONLY the notes update with message "Practice staging only the intended file". Keep scratch.txt on disk and untracked.'
    2 = 'notes.txt has an accidental, unstaged edit. Discard that edit so it contains "Release day: Friday" again. Finish with a clean working tree and no new commit.'
    3 = 'The latest commit has the typo "Welcom" in welcome.txt and forgot credits.txt, which is untracked. Fix it to "Welcome to Git practice", include credits.txt, and amend the latest commit to message "Add welcome and credits". Keep exactly two commits total.'
    4 = 'The latest commit on main belongs on feature. The feature branch already exists at the previous commit. Put the misplaced commit onto feature and return main to its original commit. Both branches must have clean working trees. These commits are local and unshared.'
    5 = 'You are on feature with unfinished, unstaged edits to app.txt AND an untracked ideas.txt. Temporarily save both, switch to main, change status.txt to "Hotfix shipped" and commit it as "Ship hotfix". Return to feature, restore both unfinished files without committing them, and leave no stash entry.'
    6 = 'A merge of topic into main is paused with a conflict in greeting.txt. Keep exactly "Hello, team and friends!", remove conflict markers, and finish the merge with message "Merge both greetings". Keep both branches in the history (a merge commit with two parents).'
    7 = 'You started rebasing feature onto main and hit a conflict in greeting.txt. Keep exactly "Hello from main and feature", stage the resolution, and continue the rebase. Finish on feature with no rebase in progress. main must be an ancestor of feature; feature must have a linear history.'
    8 = 'The commit tagged bad-release changed mode.txt from safe to broken. A later commit added useful docs. Pretend both were already shared. Undo ONLY the bad release using a new revert commit. Keep the useful docs and all existing commits, including the one tagged shared-tip. Finish with mode.txt containing safe.'
    9 = 'Someone committed rescue.txt while in detached HEAD and then switched back to main. Find that lost commit with the reflog and recover it on a branch named recovered-work. Finish on that branch with rescue.txt tracked and containing "Recovered work matters". main must stay at its original tip.'
    10 = 'The start-good tag is known good; the current main tip is bad. Find the FIRST commit where health.txt became broken, using git bisect. check.ps1 exits 0 for good and 1 for bad. Record the full bad commit hash in answer.txt, then end the bisect and return to main. Leave answer.txt untracked.'
    11 = 'You are on main. Integrate feature using ONLY a fast-forward merge. Finish on main with main and feature pointing to the same commit, feature.txt present, exactly two commits, and no merge commits.'
    12 = 'feature can be fast-forwarded into main, but the team wants a visible merge commit. Merge feature into main with message "Merge feature with history". Keep both original commits and create a two-parent merge commit. Finish on main with exactly three commits and a clean tree.'
    13 = 'feature has three small commits. Squash-merge it into main as ONE new commit named "Add complete profile". Keep name.txt, bio.txt, and avatar.txt. Do not rewrite feature. main should have two commits and no merge commit; feature should still have four commits.'
    14 = 'A merge is paused: main deleted legacy.txt while feature edited it. Resolve by KEEPING the file with exactly "Legacy mode with security fix". Finish the merge with message "Keep patched legacy mode", on main with two merge parents and a clean tree.'
    15 = 'You accidentally started merging experimental into main and hit a conflict. Cancel that merge, preserving main at the main-before tag. Then merge hotfix into main using a fast-forward. Finish on main with config.txt containing "production", fix.txt present, no experimental changes, and main equal to hotfix.'
    16 = 'feature has two commits and main has advanced independently. Rebase feature onto main without merging. Preserve feature-a.txt and feature-b.txt as separate commits. main must stay at the main-before tag; finish on feature with four commits in a straight line and a clean tree.'
    17 = 'A rebase of feature onto main is paused at its FIRST conflict. Resolve first.txt as "First: main + feature" and continue. A SECOND commit will conflict in second.txt; resolve it as "Second: main + feature" and continue again. Keep both feature commits, do not skip either. Finish on feature with four linear commits and a clean tree.'
    18 = 'feature-b was built on feature-a, but must now be based directly on main. Use rebase --onto to transplant ONLY feature-b work. Finish on feature-b with b.txt and release.txt, without a.txt. main and feature-a must keep their original tips. feature-b should be exactly one commit ahead of main.'
    19 = 'A cherry-pick of the commit tagged pick-me is paused with a conflict. Resolve config.txt as "timeout=45", continue the cherry-pick, and finish on main. Keep main-only.txt but do not bring over unrelated.txt from topic. main must have three linear commits, no merge, and a clean tree.'
    20 = 'The merge tagged merged-feature introduced a broken feature. A later useful docs commit was already shared (tag shared-tip). Revert ONLY the merge using mainline parent 1. Keep all history and the useful docs. Finish on main with feature.txt removed, app.txt still "Stable app", and one new revert commit after shared-tip.'
}

New-Item -ItemType Directory -Path $Destination | Out-Null
Push-Location -LiteralPath $Destination
try {
    G init -b main
    G config user.name 'Git Learner'
    G config user.email 'learner@example.invalid'
    G config commit.gpgsign false
    G config core.autocrlf false
    G config core.hooksPath (Join-Path $Destination '.no-hooks')
    G config rerere.enabled false
    Write-LabFile 'TASK.md' ("# Challenge $Number`n`n" + $tasks[$Number])
    switch ($Number) {
        1 {
            Write-LabFile 'notes.txt' 'I am learning Git.'
            Save-Step 'Initial notes'
            Write-LabFile 'notes.txt' "I am learning Git.`nI can choose what to commit."
            Write-LabFile 'scratch.txt' 'Temporary ideas. Keep me out of the commit.'
            G add -- notes.txt scratch.txt
        }
        2 {
            Write-LabFile 'notes.txt' 'Release day: Friday'
            Save-Step 'Record release day'
            Write-LabFile 'notes.txt' 'Release day: definitely a typo'
        }
        3 {
            Save-Step 'Start welcome project'
            Write-LabFile 'welcome.txt' 'Welcom to Git practice'
            Save-Step 'Add welcom'
            Write-LabFile 'credits.txt' 'Created by the Git practice team'
        }
        4 {
            Write-LabFile 'app.txt' 'Base app'
            Save-Step 'Base app'
            G branch feature
            Write-LabFile 'feature.txt' 'This belongs on feature'
            Save-Step 'Add feature on the wrong branch'
        }
        5 {
            Write-LabFile 'app.txt' 'Base app'
            Write-LabFile 'status.txt' 'No hotfix yet'
            Save-Step 'Base app'
            G switch -c feature
            Write-LabFile 'app.txt' "Base app`nUnfinished feature work"
            Write-LabFile 'ideas.txt' 'Remember this unfinished idea'
        }
        6 {
            Write-LabFile 'greeting.txt' 'Hello!'
            Save-Step 'Base greeting'
            G switch -c topic
            Write-LabFile 'greeting.txt' 'Hello, friends!'
            Save-Step 'Greet friends'
            G switch main
            Write-LabFile 'greeting.txt' 'Hello, team!'
            Save-Step 'Greet team'
            Expect-Conflict @('merge', 'topic')
        }
        7 {
            Write-LabFile 'greeting.txt' 'Hello'
            Save-Step 'Base greeting'
            G switch -c feature
            Write-LabFile 'greeting.txt' 'Hello from feature'
            Save-Step 'Feature greeting'
            G switch main
            Write-LabFile 'greeting.txt' 'Hello from main'
            Save-Step 'Main greeting'
            G switch feature
            Expect-Conflict @('rebase', 'main')
        }
        8 {
            Write-LabFile 'mode.txt' 'safe'
            Save-Step 'Safe baseline'
            Write-LabFile 'mode.txt' 'broken'
            Save-Step 'Enable broken mode'
            G tag bad-release
            Write-LabFile 'release-notes.txt' 'Useful documentation that must survive'
            Save-Step 'Add useful release docs'
            G tag shared-tip
        }
        9 {
            Save-Step 'Start recovery lab'
            G switch --detach
            Write-LabFile 'rescue.txt' 'Recovered work matters'
            Save-Step 'Work made in detached HEAD'
            G -c advice.detachedHead=false switch main
        }
        10 {
            Write-LabFile 'health.txt' 'healthy'
            Write-LabFile 'check.ps1' "if ((Get-Content -LiteralPath (Join-Path `$PSScriptRoot 'health.txt') -Raw).Trim() -eq 'healthy') { exit 0 }`nexit 1"
            Save-Step 'Healthy baseline'
            G tag start-good
            foreach ($step in 1..7) {
                Write-LabFile 'progress.txt' "Iteration $step"
                if ($step -eq 4) { Write-LabFile 'health.txt' 'broken' }
                Save-Step "Update iteration $step"
            }
        }
        11 {
            Save-Step 'Start fast-forward lab'
            G switch -c feature
            Write-LabFile 'feature.txt' 'A small feature'
            Save-Step 'Add small feature'
            G switch main
        }
        12 {
            Save-Step 'Start explicit merge lab'
            G switch -c feature
            Write-LabFile 'feature.txt' 'A visible feature'
            Save-Step 'Add visible feature'
            G switch main
        }
        13 {
            Save-Step 'Start profile lab'
            G switch -c feature
            Write-LabFile 'name.txt' 'Git Learner'
            Save-Step 'Add name'
            Write-LabFile 'bio.txt' 'Learning Git'
            Save-Step 'Add bio'
            Write-LabFile 'avatar.txt' 'avatar.png'
            Save-Step 'Add avatar'
            G switch main
        }
        14 {
            Write-LabFile 'legacy.txt' 'Legacy mode'
            Save-Step 'Base legacy mode'
            G switch -c feature
            Write-LabFile 'legacy.txt' 'Legacy mode with security fix'
            Save-Step 'Patch legacy mode'
            G switch main
            G rm legacy.txt
            Save-Step 'Remove legacy mode'
            Expect-Conflict @('merge', 'feature')
        }
        15 {
            Write-LabFile 'config.txt' 'base'
            Save-Step 'Base config'
            G switch -c experimental
            Write-LabFile 'config.txt' 'experimental'
            Save-Step 'Experimental config'
            G switch main
            Write-LabFile 'config.txt' 'production'
            Save-Step 'Production config'
            G tag main-before
            G switch -c hotfix
            Write-LabFile 'fix.txt' 'Production fix'
            Save-Step 'Add production fix'
            G switch main
            Expect-Conflict @('merge', 'experimental')
        }
        16 {
            Save-Step 'Base rebase lab'
            G switch -c feature
            Write-LabFile 'feature-a.txt' 'First feature step'
            Save-Step 'Feature step A'
            Write-LabFile 'feature-b.txt' 'Second feature step'
            Save-Step 'Feature step B'
            G switch main
            Write-LabFile 'release.txt' 'New main release'
            Save-Step 'Advance main'
            G tag main-before
            G switch feature
        }
        17 {
            Write-LabFile 'first.txt' 'First: base'
            Write-LabFile 'second.txt' 'Second: base'
            Save-Step 'Base two-step rebase'
            G switch -c feature
            Write-LabFile 'first.txt' 'First: feature'
            Save-Step 'Feature first step'
            Write-LabFile 'second.txt' 'Second: feature'
            Save-Step 'Feature second step'
            G switch main
            Write-LabFile 'first.txt' 'First: main'
            Write-LabFile 'second.txt' 'Second: main'
            Save-Step 'Update both on main'
            G switch feature
            Expect-Conflict @('rebase', 'main')
        }
        18 {
            Save-Step 'Base stacked branches'
            G switch -c feature-a
            Write-LabFile 'a.txt' 'Unwanted dependency A'
            Save-Step 'Feature A'
            G switch -c feature-b
            Write-LabFile 'b.txt' 'Independent feature B'
            Save-Step 'Feature B'
            G switch main
            Write-LabFile 'release.txt' 'Main release'
            Save-Step 'Advance main'
            G switch feature-b
        }
        19 {
            Write-LabFile 'config.txt' 'timeout=10'
            Save-Step 'Base timeout'
            G switch -c topic
            Write-LabFile 'unrelated.txt' 'Do not copy this feature'
            Save-Step 'Unrelated topic work'
            Write-LabFile 'config.txt' 'timeout=30'
            Save-Step 'Tune timeout'
            G tag pick-me
            G switch main
            Write-LabFile 'config.txt' 'timeout=20'
            Write-LabFile 'main-only.txt' 'Keep main work'
            Save-Step 'Main timeout and work'
            Expect-Conflict @('cherry-pick', 'pick-me')
        }
        20 {
            Write-LabFile 'app.txt' 'Stable app'
            Save-Step 'Stable baseline'
            G switch -c feature
            Write-LabFile 'feature.txt' 'Broken feature'
            Save-Step 'Add broken feature'
            G switch main
            G merge --no-ff feature -m 'Merge broken feature'
            G tag merged-feature
            Write-LabFile 'release-notes.txt' 'Useful docs after the merge'
            Save-Step 'Add useful docs'
            G tag shared-tip
        }
    }
    Write-Host "`nChallenge $Number is ready: $Destination"
    Write-Host "Open TASK.md in that folder and start with git status."
    Write-Host "`n$($tasks[$Number])"
} finally { Pop-Location }
