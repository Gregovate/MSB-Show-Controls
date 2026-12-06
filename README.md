# MSB Show Controls

Home Assistant coordinates the Making Spirits Bright entrance and exit counters, show equipment and two roadside signs. The show PC runs the Light-O-Rama schedule. This repository owns HA scheduling, traffic, signs, food and monetary-donation integrations, dashboards, deployment scripts, tests and operating documentation. The maintained installation files live together under [ha/](ha/README.md).

| Task | Start here |
| --- | --- |
| Install or update park HA from either computer | [Install file map](ha/README.md) and [warm-up update](docs/warmup-extension.md) |
| Maintain season food totals, cart emails or sign slot 17 | [Season food and Goal Grocery Cart](docs/season-food.md) |
| Run a show night, extend admission or resolve a sign problem | [Park captain runbook](docs/operator_runbook.md) |
| Restore show PC audio or check the 89.1 FM transmitter | [Broadcast radio settings](docs/fm_broadcast.md) |
| Understand which clock controls which device | [System overview](docs/overview.md) and [show windows](docs/show_times_and_windows.md) |
| Install or verify the live Car Count Audit screen | [Audit dashboard installation and checks](ha/README.md#car-count-audit) |
| Diagnose counts or check an extension at the counter | [Traffic automations](ha/automations/traffic_automations.md) and [MQTT topics](firmware-interface/expected_topics.md) |
| Maintain the bridge or verify a change | [Sign operating contract](docs/signs.md) and [validation](signs/VALIDATION.md) |
| Determine what reaches the website | [Website publishing status](docs/website_publishing.md) |
| Review the guest information plan and proposed 2027 projects | [MSB Show Controls and Guest Information Plan (Word)](docs/MSB_Show_Controls_and_Guest_Information_Plan.docx) |

### Windows repository setup

Use `C:\MSB-GitHub\<repository-name>` on the Show PC, laptop and Office PC. Keep Show Controls, Car Counter and Gate Counter on `main`. Sign Bridge lives inside Show Controls.

Close VS Code windows open to these projects. Run this block in a separate PowerShell window on each PC to download and run the [MSB repository setup script](tools/Move-GitHubRepositories.ps1).

```powershell
& {
    Set-Location $env:TEMP
    $msbSetup = Join-Path $env:TEMP 'Move-MSBRepositories.ps1'
    $url = 'https://raw.githubusercontent.com/Gregovate/MSB-Show-Controls/main/tools/Move-GitHubRepositories.ps1'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $msbSetup -ErrorAction Stop
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File $msbSetup -SyncShowRepos
}
```

The script looks in `C:\GitHub`, both Windows Documents locations under `github` and `PlatformIO\Projects`, and the user profile's `source\repos`. It moves existing MSB checkouts, including local files and Git history, and leaves unrelated projects in place. With `-SyncShowRepos`, it also clones any missing member of the three show repos and fast-forwards their clean checkouts to GitHub `main`. Other MSB repos keep their current branches. A `CURRENT` line confirms each of the three. A warning gives the path to inspect for a collision, local edits, or commits outside `origin/main`.

Use `-WhatIf` to preview. If a checkout lives elsewhere, pass its containing folder with `-AdditionalSourceRoot` so the script includes it in the search. Reopen VS Code from the new location.

The Car Counter supplies entrance data and the Gate Counter supplies exit data. Both consume HA operating settings and report what they applied. Follow the [two-way MQTT interface](firmware-interface/expected_topics.md#follow-a-transaction-across-repositories) or go directly to the firmware MQTT contracts: [Car Counter](https://github.com/Gregovate/MSB-Car-Counter-2024/blob/main/docs/MQTT_Contract.md) · [Gate Counter](https://github.com/Gregovate/MSB-Gate-Counter-2025/blob/main/docs/MQTT_Contract.md).

[Three-repository main baseline and opening-night checks](docs/friday-system-check.md).
