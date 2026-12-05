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

Keep Windows checkouts side by side under `C:\GitHub\<repository-name>` on the show PC and laptops. Set this as the destination for future clones. To move existing checkouts, close their VS Code windows and run [Move-GitHubRepositories.ps1](tools/Move-GitHubRepositories.ps1) from a PowerShell window outside the folders being moved. It checks both Windows Documents locations for `github` and `PlatformIO\Projects`, plus `source\repos` under the user profile. Use `-SourceRoot` for another checkout or parent folder, or `-WhatIf` to preview. The tool moves checkouts on the same drive and reports destination name collisions. Reopen each project from its new path.

Use main at the same revision on the laptop and show PC. Check both with `git status --short --branch` and `git log -1 --oneline`. Pull committed updates with `git pull --ff-only`. Installation on park HA is a separate step.

The Car Counter supplies entrance data and the Gate Counter supplies exit data. Both consume HA operating settings and report what they applied. Follow the [two-way MQTT interface](firmware-interface/expected_topics.md#follow-a-transaction-across-repositories) or go directly to the firmware MQTT contracts: [Car Counter](https://github.com/Gregovate/MSB-Car-Counter-2024/blob/main/docs/MQTT_Contract.md) · [Gate Counter](https://github.com/Gregovate/MSB-Gate-Counter-2025/blob/main/docs/MQTT_Contract.md).

[Three-repository main baseline and opening-night checks](docs/friday-system-check.md).
