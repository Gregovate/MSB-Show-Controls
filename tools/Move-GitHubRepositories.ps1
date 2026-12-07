# Standardize checkout locations. Placement keeps the branch and working files intact.
[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$SourceRoot,
    [string[]]$AdditionalSourceRoot,
    [string]$DestinationRoot = 'C:\MSB-GitHub',
    [switch]$SyncShowRepos,
    [switch]$AllMsbRepos,
    [string[]]$EnsureRepository = @()
)

$ErrorActionPreference = 'Stop'
Get-Command git -ErrorAction Stop | Out-Null

function Get-FullPath([string]$Path) {
    $providerPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    [IO.Path]::GetFullPath($providerPath)
}

function Get-CheckoutRoot([string]$Path) {
    $top = git -C $Path rev-parse --show-toplevel
    if ($LASTEXITCODE -ne 0 -or !$top) { throw "Git could not open $Path." }
    Get-FullPath $top
}

function Get-MsbRepositoryName($Folder) {
    $origin = git -C $Folder.FullName config --get remote.origin.url
    if ($LASTEXITCODE -gt 1) { throw "Cannot read the Git origin in $($Folder.FullName)." }
    if ($origin) {
        $name = (($origin.TrimEnd('/') -split '[/\\:]')[-1] -replace '\.git$', '')
    } else {
        $name = $Folder.Name
    }
    if ($name -match '^MSB[-_][a-z0-9][a-z0-9._-]*$') { return $name }
}

function Test-MsbOrigin([string]$Path, [string]$Name) {
    $origin = git -C $Path config --get remote.origin.url
    $expected = [regex]::Escape($Name)
    return ($LASTEXITCODE -eq 0 -and $origin -match "^(https://github\.com/|git@github\.com:|ssh://git@github\.com(:22)?/)Gregovate/${expected}(\.git)?/?$")
}

function Update-ShowCheckout([string]$Path, [string]$Name) {
    $url = "https://github.com/Gregovate/$Name.git"
    if (!(Test-Path -LiteralPath $Path)) {
        git clone --branch main $url $Path
        if ($LASTEXITCODE -ne 0) { throw "Could not clone $Name." }
    } else {
        if (((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -or !(Test-Path -LiteralPath (Join-Path $Path '.git')) -or (Get-CheckoutRoot $Path) -ne $Path) {
            throw "An existing folder is not a checkout of $Name."
        }
        if (!(Test-MsbOrigin $Path $Name)) {
            throw "The origin does not match Gregovate/$Name. Check this folder."
        }
        $changes = @(git -C $Path status --porcelain=v1 --untracked-files=normal)
        if ($LASTEXITCODE -ne 0 -or $changes.Count) { throw 'Review local changes with git status. Kept the current checkout.' }
        foreach ($marker in 'MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer','BISECT_START') {
            $statePath = git -C $Path rev-parse --git-path $marker
            if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect the current Git operation.' }
            if (![IO.Path]::IsPathRooted($statePath)) { $statePath = Join-Path $Path $statePath }
            if (Test-Path -LiteralPath $statePath) { throw 'A Git operation is in progress. Kept the current checkout.' }
        }
        git -C $Path fetch origin refs/heads/main:refs/remotes/origin/main
        if ($LASTEXITCODE -ne 0) { throw 'Could not fetch main from GitHub.' }
        # Keep unmerged local work on its current branch, including detached commits.
        git -C $Path merge-base --is-ancestor HEAD origin/main
        if ($LASTEXITCODE -ne 0) { throw 'The current checkout has commits outside origin/main. Kept it for review.' }
        git -C $Path show-ref --verify --quiet refs/heads/main
        if ($LASTEXITCODE -eq 1) {
            git -C $Path switch --no-overwrite-ignore --track -c main origin/main
        } elseif ($LASTEXITCODE -eq 0) {
            git -C $Path merge-base --is-ancestor main origin/main
            if ($LASTEXITCODE -ne 0) { throw 'Local main has commits outside origin/main. Kept it for review.' }
            git -C $Path switch --no-overwrite-ignore main
        } else { throw 'Cannot inspect local main.' }
        if ($LASTEXITCODE -ne 0) { throw 'Git could not switch to main. See its message above.' }
        git -C $Path merge --ff-only --no-overwrite-ignore origin/main
        if ($LASTEXITCODE -ne 0) { throw 'Git could not fast-forward main.' }
        git -C $Path branch --set-upstream-to=origin/main main
        if ($LASTEXITCODE -ne 0) { throw 'Could not set the tracking branch.' }
    }
    $head = git -C $Path rev-parse HEAD
    $upstream = git -C $Path rev-parse origin/main
    if (!$head -or $LASTEXITCODE -ne 0 -or $head -ne $upstream) { throw 'Local HEAD and origin/main differ.' }
    Write-Host ("CURRENT  {0}  main  {1}" -f $Name, $head.Substring(0, 7))
}

# A supplied inventory works with ordinary Git, including on PCs without GitHub CLI.
# Authenticated discovery also picks up new private projects visible to the operator.
if ($AllMsbRepos) {
    Get-Command gh -ErrorAction Stop | Out-Null
    $names = @(gh repo list Gregovate --limit 1000 --json name --jq '.[].name')
    if ($LASTEXITCODE -ne 0 -or !$names.Count) { throw 'GitHub repository discovery failed. Check gh auth status.' }
    $EnsureRepository += @($names | Where-Object { $_ -match '^MSB[-_]' })
}
$required = @{}
foreach ($name in $EnsureRepository) {
    if ($name -notmatch '^MSB[-_][a-z0-9][a-z0-9._-]*$' -or $name.EndsWith('.')) { throw "Invalid MSB repository name: $name" }
    $required[$name] = $true
}

$destination = Get-FullPath $DestinationRoot
if (!$PSBoundParameters.ContainsKey('SourceRoot')) {
    $documents = @([Environment]::GetFolderPath('MyDocuments'), (Join-Path $HOME 'Documents'))
    $SourceRoot = @(foreach ($dir in ($documents | Where-Object { $_ } | Select-Object -Unique)) {
        Join-Path $dir 'github'
        Join-Path $dir 'PlatformIO/Projects'
    })
    $SourceRoot += Join-Path $HOME 'source/repos'
    $SourceRoot += Join-Path $HOME 'GitHub'
    $SourceRoot += 'C:\GitHub'
    # Some older projects live directly under C:\. Deployment folders have no .git entry.
    $SourceRoot += @(Get-ChildItem -LiteralPath 'C:\' -Filter 'MSB*' -Directory | Where-Object {
        Test-Path -LiteralPath (Join-Path $_.FullName '.git')
    } | ForEach-Object { $_.FullName })
}

$roots = @($SourceRoot) + @($AdditionalSourceRoot)
if (Test-Path -LiteralPath $destination -PathType Container) { $roots += $destination }
# A source may be a single checkout or a parent holding several sibling checkouts.
$seen = @{}
$checkouts = @(foreach ($source in ($roots | Where-Object { $_ })) {
    if (!(Test-Path -LiteralPath $source -PathType Container)) {
        if ($PSBoundParameters.ContainsKey('SourceRoot')) { Write-Warning "Folder missing: $source" }
        continue
    }
    $parent = Get-Item -LiteralPath $source -Force
    if (Test-Path -LiteralPath (Join-Path $parent.FullName '.git')) {
        $folders = @($parent)
    } else {
        $folders = @(Get-ChildItem -LiteralPath $parent.FullName -Directory -Force)
    }
    foreach ($folder in $folders) {
        if ($folder.FullName -eq $destination -or $seen.ContainsKey($folder.FullName)) { continue }
        if (!(Test-Path -LiteralPath (Join-Path $folder.FullName '.git'))) { continue }
        $seen[$folder.FullName] = $true
        $repoName = Get-MsbRepositoryName $folder
        if (!$repoName) { continue }
        # Keep the separate names of linked worktrees. Only the primary takes the repository name.
        $targetName = $repoName
        if (Test-Path -LiteralPath (Join-Path $folder.FullName '.git') -PathType Leaf) { $targetName = $folder.Name }
        [pscustomobject]@{ Folder = $folder; Name = $targetName; Repository = $repoName }
    }
})

if (!(Test-Path -LiteralPath $destination) -and $PSCmdlet.ShouldProcess($destination, 'Create MSB repository root')) {
    [IO.Directory]::CreateDirectory($destination) | Out-Null
}
$problems = 0
$blocked = @{}
foreach ($checkout in $checkouts) {
    $folder = $checkout.Folder
    $old = $folder.FullName
    $new = Join-Path $destination $checkout.Name
    $moved = $false
    try {
        if (@($checkouts | Where-Object Name -eq $checkout.Name).Count -gt 1) {
            throw "Multiple checkouts would occupy '$new'. Both copies were kept."
        }
        if ($required.ContainsKey($checkout.Repository) -and !(Test-MsbOrigin $old $checkout.Repository)) {
            throw "Expected a Gregovate/$($checkout.Repository) checkout. Check its origin."
        }
        if ($old -eq $new) { continue }
        if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Source is a link. Use its physical checkout path."
        }
        if ($destination.StartsWith($old + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Destination is inside the source checkout."
        }
        if (Test-Path -LiteralPath $new) { throw "Destination already exists: $new. Both copies were kept." }
        if ([IO.Path]::GetPathRoot($old) -ne [IO.Path]::GetPathRoot($new)) {
            throw "Cross-volume move requires a separate copy and verification."
        }
        if ((Get-CheckoutRoot $old) -ne $old) { throw "Git reports a different worktree root." }

        # Git records absolute paths for linked worktrees. Move those through Git and
        # repair the pointers of external worktrees when their primary checkout moves.
        $linked = Test-Path -LiteralPath (Join-Path $old '.git') -PathType Leaf
        $worktrees = @(git -C $old -c core.quotePath=false worktree list --porcelain)
        if ($LASTEXITCODE -ne 0) { throw "Could not read registered worktrees." }
        $registered = @($worktrees | Where-Object { $_ -like 'worktree *' })
        if ($linked) {
            $primary = Get-FullPath ($registered[0].Substring(9))
            if ($registered.Count -lt 2 -or $primary -eq $old) {
                throw "This checkout uses an external Git directory or belongs to a submodule."
            }
        } else {
            $configured = git -C $old config --path --get core.worktree
            if ($LASTEXITCODE -gt 1) { throw "Could not read core.worktree." }
            if ($configured -and [IO.Path]::IsPathRooted($configured)) {
                throw "Git pins this checkout to an absolute core.worktree path."
            }
        }

        if (!$PSCmdlet.ShouldProcess($old, "Move checkout to $new")) { continue }
        [IO.Directory]::CreateDirectory($destination) | Out-Null
        if ($linked) {
            git -C $primary worktree move $old $new
            if ($LASTEXITCODE -ne 0) { throw "Git declined the linked worktree move." }
        } else {
            [IO.Directory]::Move($old, $new)
        }
        $moved = $true
        if (!$linked -and $registered.Count -gt 1) {
            git -C $new worktree repair
            if ($LASTEXITCODE -ne 0) { throw "Git worktree repair failed at the new location." }
        }
        if ((Get-CheckoutRoot $new) -ne $new) { throw "Git could not verify the new checkout root." }
        Write-Host "Moved $old -> $new"
        git -C $new status --short --branch --untracked-files=no
        if ($LASTEXITCODE -ne 0) { throw "Git status failed at the new location." }
    } catch {
        $problems++
        $blocked[$checkout.Repository] = $true
        $location = if ($moved) { $new } else { $old }
        Write-Warning "$location - $($_.Exception.Message)"
    }
}
if ($SyncShowRepos) {
    foreach ($name in 'MSB-Show-Controls','MSB-Car-Counter-2024','MSB-Gate-Counter-2025') {
        if ($blocked.ContainsKey($name)) { continue }
        $path = Join-Path $destination $name
        if (!$PSCmdlet.ShouldProcess($path, 'Clone if missing or fast-forward to origin/main')) { continue }
        try { Update-ShowCheckout $path $name } catch {
            $problems++
            Write-Warning "$path - $($_.Exception.Message)"
        }
    }
}
foreach ($name in ($required.Keys | Sort-Object)) {
    if ($blocked.ContainsKey($name)) { continue }
    $path = Join-Path $destination $name
    try {
        if (!(Test-Path -LiteralPath $path)) {
            # In a preview the move above has only been printed.
            if ($WhatIfPreference -and ($checkouts | Where-Object Name -eq $name)) { continue }
            if (!$PSCmdlet.ShouldProcess($path, "Clone Gregovate/$name")) { continue }
            git clone -- "https://github.com/Gregovate/$name.git" $path
            if ($LASTEXITCODE -ne 0) { throw "Clone failed. Check GitHub access to Gregovate/$name." }
        }
        $folder = Get-Item -LiteralPath $path -Force
        if (($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            !(Test-Path -LiteralPath (Join-Path $path '.git') -PathType Container) -or
            (Get-CheckoutRoot $path) -ne $path -or !(Test-MsbOrigin $path $name)) {
            throw "This path is not the primary checkout of Gregovate/$name."
        }
        $commit = git -C $path rev-parse --short --verify 'HEAD^{commit}'
        if ($LASTEXITCODE -ne 0) { throw 'Checkout does not have a valid HEAD.' }
        Write-Host "READY  $path  $commit"
    } catch {
        $problems++
        Write-Warning "$path - $($_.Exception.Message)"
    }
}
if (!$SyncShowRepos -and !$required.Count -and !$checkouts.Count) {
    Write-Host "No MSB checkouts to move from the selected folders. Destination: $destination"
}
if ($problems) { throw "$problems checkout(s) need attention. See the paths above." }
