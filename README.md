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
| Protect or edit Beam A and stuck beam timers | [Counter timer cards](ha/README.md#counter-timer-cards) |
| Diagnose counts or check an extension at the counter | [Traffic automations](ha/automations/traffic_automations.md) and [MQTT topics](firmware-interface/expected_topics.md) |
| Maintain the bridge or verify a change | [Sign operating contract](docs/signs.md) and [validation](signs/VALIDATION.md) |
| Plan sign-system expansion, picker redesign and location-specific waits | [Sign engineering design and checkpoint](design/sign-system.md) |
| Determine what reaches the website | [Website publishing status](docs/website_publishing.md) |
| Review the guest information plan and proposed 2027 projects | [MSB Show Controls and Guest Information Plan (Word)](docs/MSB_Show_Controls_and_Guest_Information_Plan.docx) |

### Windows repository setup

All MSB repositories on the Show PC, laptop and Office PC use **`C:\MSB-GitHub\<GitHub repository name>`**. The production database checkout belongs at `C:\MSB-GitHub\MSB-Production-Database-Project`. The Show Controls checkout belongs at `C:\MSB-GitHub\MSB-Show-Controls`. Sign Bridge is part of Show Controls.

Close editors using folders you are moving. Run this block from a separate PowerShell window on any of the three PCs. It uses Git and the GitHub CLI signed in to an account with access to the MSB repositories.

```powershell
& {
    Set-Location $env:TEMP
    $msbSetup = Join-Path $env:TEMP 'Move-MSBRepositories.ps1'
    $url = 'https://raw.githubusercontent.com/Gregovate/MSB-Show-Controls/main/tools/Move-GitHubRepositories.ps1'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $msbSetup -ErrorAction Stop
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File $msbSetup -AllMsbRepos
}
```

The [setup script](tools/Move-GitHubRepositories.ps1) discovers Gregovate repositories starting with `MSB-` or `MSB_`, moves existing checkouts and clones missing ones. It scans legacy MSB checkouts directly under `C:\`, `C:\GitHub`, the destination, both Documents locations under `GitHub` and `PlatformIO\Projects`, and the user profile's `GitHub` and `source\repos`. Existing branches, staged edits, working files and ignored build inputs travel with the checkout. Linked worktrees keep their own folder names. A `READY` line gives the final path and commit for each primary checkout. If two folders would occupy the same path, the script reports both and leaves them in place.

For a PC with Git alone, pass the repository names as a PowerShell array to `-EnsureRepository`. Use `-WhatIf` for a preview or `-AdditionalSourceRoot` for an extra legacy checkout location. The optional `-SyncShowRepos` switch still updates the three show-control and firmware checkouts to `main`. Ordinary workspace placement preserves the existing branches and their revisions.

The Car Counter supplies entrance data and the Gate Counter supplies exit data. Both consume HA operating settings and report what they applied. Follow the [two-way MQTT interface](firmware-interface/expected_topics.md#follow-a-transaction-across-repositories) or go directly to the firmware MQTT contracts: [Car Counter](https://github.com/Gregovate/MSB-Car-Counter-2024/blob/main/docs/MQTT_Contract.md) · [Gate Counter](https://github.com/Gregovate/MSB-Gate-Counter-2025/blob/main/docs/MQTT_Contract.md).

[Three-repository main baseline and opening-night checks](docs/friday-system-check.md).
