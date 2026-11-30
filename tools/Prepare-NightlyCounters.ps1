# Build fetched commits in separate project folders. Keep each working checkout intact.
param([string]$Projects = "$HOME\Documents\PlatformIO\Projects")
$ErrorActionPreference = 'Stop'
$pio = (Get-Command pio -ErrorAction SilentlyContinue).Source
if (-not $pio) { $pio = Join-Path $HOME '.platformio\penv\Scripts\platformio.exe' }
if (-not (Test-Path -LiteralPath $pio)) { throw 'PlatformIO was not found.' }

$branch = 'fix/nightly-occupancy-20261129'
$run = Join-Path (Join-Path $env:LOCALAPPDATA 'MSB\fw') ([guid]::NewGuid().ToString('N').Substring(0, 12))
New-Item -ItemType Directory -Path $run | Out-Null
$images = @()
foreach ($item in @(
    @{ Role = 'Car'; Repo = 'MSB-Car-Counter-2024'; Version = '26.11.29.2' }
    @{ Role = 'Gate'; Repo = 'MSB-Gate-Counter-2025'; Version = '26.11.29.3' }
)) {
    $repo = Join-Path $Projects $item.Repo
    $build = Join-Path $run $item.Role
    git -C $repo fetch origin $branch
    if ($LASTEXITCODE -ne 0) { throw "Fetch failed in $repo." }
    $candidate = git -C $repo rev-parse --verify 'FETCH_HEAD^{commit}'
    if ($LASTEXITCODE -ne 0) { throw "Could not resolve the fetched commit in $repo." }
    git -C $repo worktree add --detach $build $candidate
    if ($LASTEXITCODE -ne 0) { throw "Could not create build project $build." }

    # The counters use private credential headers and laptop-installed project libraries.
    # Carry only local build dependencies into the new checkout, preserving relative paths.
    $headers = @(git -C $repo ls-files --others --ignored --exclude-standard -- ':(top,glob)secrets*.h' ':(glob)include/**/secrets*.h' ':(glob)src/**/secrets*.h')
    if ($LASTEXITCODE -ne 0) { throw "Could not enumerate local headers in $repo." }
    foreach ($header in $headers) {
        $dest = Join-Path $build $header
        if (Test-Path -LiteralPath $dest) { continue }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
        Copy-Item -LiteralPath (Join-Path $repo $header) -Destination $dest
    }
    foreach ($lib in Get-ChildItem -LiteralPath (Join-Path $repo 'lib') -Directory) {
        $relative = "lib/$($lib.Name)"
        $dest = Join-Path $build $relative
        if (Test-Path -LiteralPath $dest) { continue }
        $tracked = git -C $repo ls-files -- $relative
        if ($LASTEXITCODE -ne 0) { throw "Could not inspect project library $relative." }
        if (-not $tracked) { Copy-Item -LiteralPath $lib.FullName -Destination $dest -Recurse }
    }

    $versionLine = 'const char FWVersion[] = "' + $item.Version + '";'
    if (-not (Select-String -LiteralPath (Join-Path $build 'src\main.cpp') -SimpleMatch $versionLine -Quiet)) {
        throw "Fetched $($item.Role) firmware does not match expected version $($item.Version)."
    }
    Write-Host "Building $($item.Role) $($item.Version) at $candidate in $build"
    & $pio run --project-dir $build -e az-delivery-devkit-v4
    if ($LASTEXITCODE -ne 0) { throw "$($item.Role) build failed in $build." }
    $bin = Join-Path $build '.pio\build\az-delivery-devkit-v4\firmware.bin'
    if (-not (Test-Path -LiteralPath $bin -PathType Leaf)) { throw "Missing build output $bin." }
    $images += [pscustomobject]@{ Counter = $item.Role; Firmware = $item.Version; Project = $build; Image = $bin }
}
Write-Host 'Both ESP32 builds passed. Ready for the normal PlatformIO upload during maintenance.'
$images | Format-List Counter,Firmware,Project,Image
