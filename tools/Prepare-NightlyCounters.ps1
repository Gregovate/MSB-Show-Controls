# Build both candidates with the laptop's existing PlatformIO libraries and local credentials.
param([string]$Projects = "$HOME\Documents\PlatformIO\Projects")
$ErrorActionPreference = 'Stop'
$pio = (Get-Command pio -ErrorAction SilentlyContinue).Source
if (-not $pio) { $pio = Join-Path $HOME '.platformio\penv\Scripts\platformio.exe' }
if (-not (Test-Path $pio)) { throw 'PlatformIO was not found.' }
$branch = 'fix/nightly-occupancy-20261129'
foreach ($name in 'MSB-Car-Counter-2024','MSB-Gate-Counter-2025') {
    Push-Location (Join-Path $Projects $name)
    try {
        $changes = git status --porcelain --untracked-files=no
        if ($LASTEXITCODE -ne 0 -or $changes) { throw "Check tracked local changes in $name before switching branches." }
        git fetch origin $branch
        if ($LASTEXITCODE -ne 0) { throw "Fetch failed for $name." }
        git show-ref --verify --quiet "refs/heads/$branch"
        if ($LASTEXITCODE -eq 0) {
            git switch $branch
        } else {
            git switch -c $branch FETCH_HEAD
        }
        if ($LASTEXITCODE -ne 0) { throw "Could not select $branch in $name." }
        git merge --ff-only FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "Fast-forward failed for $name." }
        $local = git rev-parse HEAD
        $candidate = git rev-parse FETCH_HEAD
        if ($local -ne $candidate) { throw "$name has local commits beyond the candidate." }
        & $pio run -e az-delivery-devkit-v4
        if ($LASTEXITCODE -ne 0) { throw "$name build failed." }
        Write-Host "$name built at $local"
    } finally { Pop-Location }
}
Write-Host 'Both ESP32 builds passed. Ready for the normal PlatformIO upload during maintenance.'
