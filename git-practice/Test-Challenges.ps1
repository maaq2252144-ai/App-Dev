# Maintainer smoke test. Creates fresh temporary labs and solves every exercise.
$ErrorActionPreference = 'Stop'
function Run-Git {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git failed: $($args -join ' ')" }
}
function Assert-Lab([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}
function Read-Lab([string]$Name) { (Get-Content -LiteralPath $Name -Raw).Trim() }
$suiteRoot = Join-Path ([IO.Path]::GetTempPath()) ('git-lab-tests-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $suiteRoot | Out-Null
foreach ($number in 1..10) {
    $labPath = Join-Path $suiteRoot "lab-$number"
    & "$PSScriptRoot/Start-Challenge.ps1" -Number $number -Destination $labPath
    Push-Location -LiteralPath $labPath
    try {
        Assert-Lab (-not (git remote)) 'Lab must not have a remote'
        switch ($number) {
            1 {
                Assert-Lab ((@(git diff --cached --name-only)).Count -eq 2) 'Expected two staged files'
                Run-Git restore --staged scratch.txt
                Run-Git commit -m 'Practice staging only the intended file'
                Assert-Lab ((git diff-tree --no-commit-id --name-only -r HEAD) -eq 'notes.txt') 'Wrong committed files'
                Assert-Lab ((git status --porcelain) -eq '?? scratch.txt') 'Scratch must be untracked'
            }
            2 {
                Assert-Lab ((Read-Lab 'notes.txt') -ne 'Release day: Friday') 'Expected accidental edit'
                Run-Git restore notes.txt
                Assert-Lab ((Read-Lab 'notes.txt') -eq 'Release day: Friday') 'Restore failed'
                Assert-Lab (-not (git status --porcelain)) 'Tree must be clean'
                Assert-Lab ((git rev-list --count HEAD) -eq '1') 'No new commit expected'
            }
            3 {
                Assert-Lab ((Read-Lab 'welcome.txt') -eq 'Welcom to Git practice') 'Expected typo'
                Set-Content welcome.txt 'Welcome to Git practice'
                Run-Git add welcome.txt credits.txt
                Run-Git commit --amend -m 'Add welcome and credits'
                Assert-Lab ((git rev-list --count HEAD) -eq '2') 'Amend must keep two commits'
                Assert-Lab ((git ls-files credits.txt) -eq 'credits.txt') 'Credits missing'
                Assert-Lab (-not (git status --porcelain)) 'Tree must be clean'
            }
            4 {
                $original = git rev-parse feature
                $misplaced = git rev-parse main
                Run-Git switch feature
                Run-Git cherry-pick $misplaced
                Run-Git switch main
                Run-Git reset --hard 'HEAD~1'
                Assert-Lab ((git rev-parse main) -eq $original) 'Main must return to baseline'
                Assert-Lab ((git show feature:feature.txt) -eq 'This belongs on feature') 'Feature not recovered'
                Assert-Lab (-not (git status --porcelain)) 'Tree must be clean'
            }
            5 {
                Run-Git stash push -u -m 'Unfinished feature'
                Run-Git switch main
                Set-Content status.txt 'Hotfix shipped'
                Run-Git add status.txt
                Run-Git commit -m 'Ship hotfix'
                Run-Git switch feature
                Run-Git stash pop
                Assert-Lab ((Read-Lab 'ideas.txt') -eq 'Remember this unfinished idea') 'Untracked idea lost'
                Assert-Lab ((Read-Lab 'app.txt') -match 'Unfinished feature work') 'Tracked work lost'
                Assert-Lab (-not (git stash list)) 'Stash should be empty'
                Assert-Lab ((git show main:status.txt) -eq 'Hotfix shipped') 'Hotfix missing'
            }
            6 {
                Assert-Lab ([bool](git ls-files -u)) 'Expected merge conflict'
                Set-Content greeting.txt 'Hello, team and friends!'
                Run-Git add greeting.txt
                Run-Git commit -m 'Merge both greetings'
                Assert-Lab (((git show -s --format=%P HEAD) -split ' ').Count -eq 2) 'Expected two merge parents'
                Assert-Lab (-not (git status --porcelain)) 'Tree must be clean'
            }
            7 {
                Assert-Lab ([bool](git ls-files -u)) 'Expected rebase conflict'
                Set-Content greeting.txt 'Hello from main and feature'
                Run-Git add greeting.txt
                Run-Git -c core.editor=true rebase --continue
                Run-Git merge-base --is-ancestor main feature
                Assert-Lab ((git branch --show-current) -eq 'feature') 'Expected feature branch'
                Assert-Lab ((git rev-list --count HEAD) -eq '3') 'Expected three linear commits'
                Assert-Lab (-not (git rev-list --merges HEAD)) 'Expected no merges'
                Assert-Lab (-not (git status --porcelain)) 'Tree must be clean'
            }
            8 {
                Run-Git revert --no-edit bad-release
                Run-Git merge-base --is-ancestor shared-tip HEAD
                Assert-Lab ((Read-Lab 'mode.txt') -eq 'safe') 'Mode must be safe'
                Assert-Lab (Test-Path release-notes.txt) 'Useful docs lost'
                Assert-Lab ((git rev-list --count HEAD) -eq '4') 'History must be preserved'
            }
            9 {
                $originalMain = git rev-parse main
                $lost = @(git reflog --format='%H %gs') | Where-Object { $_ -match 'commit: Work made in detached HEAD' } | Select-Object -First 1
                Assert-Lab ([bool]$lost) 'Lost commit must be in reflog'
                $lostHash = ($lost -split ' ')[0]
                Run-Git switch -c recovered-work $lostHash
                Assert-Lab ((Read-Lab 'rescue.txt') -eq 'Recovered work matters') 'Recovery failed'
                Assert-Lab ((git rev-parse main) -eq $originalMain) 'Main was moved'
                Assert-Lab ((git ls-files rescue.txt) -eq 'rescue.txt') 'Rescue must be tracked'
            }
            10 {
                $expected = git rev-parse 'main~3'
                Run-Git bisect start
                Run-Git bisect bad main
                Run-Git bisect good start-good
                $psBinary = (Get-Process -Id $PID).Path
                Run-Git bisect run $psBinary -NoProfile -ExecutionPolicy Bypass -File ./check.ps1
                $firstBad = git rev-parse refs/bisect/bad
                Run-Git bisect reset
                Set-Content answer.txt $firstBad
                Assert-Lab ($firstBad -eq $expected) 'Bisect found wrong commit'
                Assert-Lab ((git branch --show-current) -eq 'main') 'Expected main after bisect'
                Assert-Lab ((git status --porcelain) -eq '?? answer.txt') 'Expected only answer.txt untracked'
            }
        }
        Write-Host "PASS: challenge $number"
    } finally { Pop-Location }
}
Write-Host "All 10 challenges passed. Test folders retained at $suiteRoot"
