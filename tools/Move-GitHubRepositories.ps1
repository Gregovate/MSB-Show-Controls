# Move local checkouts without changing branches, the index, or the working tree.
[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$SourceRoot,
    [string]$DestinationRoot = 'C:\GitHub'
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

$destination = Get-FullPath $DestinationRoot
if (!$PSBoundParameters.ContainsKey('SourceRoot')) {
    $documents = @([Environment]::GetFolderPath('MyDocuments'), (Join-Path $HOME 'Documents'))
    $SourceRoot = @(foreach ($dir in ($documents | Where-Object { $_ } | Select-Object -Unique)) {
        Join-Path $dir 'github'
        Join-Path $dir 'PlatformIO/Projects'
    })
    $SourceRoot += Join-Path $HOME 'source/repos'
}

# A source may be a single checkout or a parent holding several sibling checkouts.
$seen = @{}
$checkouts = @(foreach ($source in $SourceRoot) {
    if (!(Test-Path -LiteralPath $source -PathType Container)) {
        if ($PSBoundParameters.ContainsKey('SourceRoot')) { Write-Warning "Folder missing: $source" }
        continue
    }
    $parent = Get-Item -LiteralPath $source -Force
    if ($parent.FullName -eq $destination) { continue }
    if (Test-Path -LiteralPath (Join-Path $parent.FullName '.git')) {
        $folders = @($parent)
    } else {
        $folders = @(Get-ChildItem -LiteralPath $parent.FullName -Directory -Force)
    }
    foreach ($folder in $folders) {
        if ($folder.FullName -eq $destination -or $seen.ContainsKey($folder.FullName)) { continue }
        if (!(Test-Path -LiteralPath (Join-Path $folder.FullName '.git'))) { continue }
        $seen[$folder.FullName] = $true
        $folder
    }
})

if (!$checkouts.Count) {
    if (!(Test-Path -LiteralPath $destination) -and $PSCmdlet.ShouldProcess($destination, 'Create repository root')) {
        [IO.Directory]::CreateDirectory($destination) | Out-Null
    }
    Write-Host "No checkouts to move from the selected folders. Destination: $destination"
    return
}

$problems = 0
foreach ($folder in $checkouts) {
    $old = $folder.FullName
    $new = Join-Path $destination $folder.Name
    $moved = $false
    try {
        if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Source is a link. Use its physical checkout path."
        }
        if ($destination.StartsWith($old + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Destination is inside the source checkout."
        }
        if (@($checkouts | Where-Object Name -eq $folder.Name).Count -gt 1) {
            throw "Multiple source checkouts are named '$($folder.Name)'. Select the intended source with -SourceRoot."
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
        $location = if ($moved) { $new } else { $old }
        Write-Warning "$location - $($_.Exception.Message)"
    }
}
if ($problems) { throw "$problems checkout(s) need attention. See the paths above." }
