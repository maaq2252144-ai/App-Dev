[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 10)]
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
    }
    Write-Host "`nChallenge $Number is ready: $Destination"
    Write-Host "Open TASK.md in that folder and start with git status."
    Write-Host "`n$($tasks[$Number])"
} finally { Pop-Location }
