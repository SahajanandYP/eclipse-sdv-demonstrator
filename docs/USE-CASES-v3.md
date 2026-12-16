# KLE SDV demonstrator v3 — use cases (current)

This file replaces the earlier use-case documents (DEMO_USE_CASES_EXPLAINED.md, eclipse_sdv_complete_summary,
sdv_presentation_brief, network guide). Those describe the old v2 setup: HTTP POST telemetry through temporary
tunnels, OTA that installed and rebooted automatically, and placeholder feeder/cockpit. Do not use them.

**Setup for every use case**
- Vehicle: Eclipse Leda v3 VM (VMware, laptop). Data from the built-in CAN simulator on `vcan0`, or the
  PEAK PCAN-USB (listen-only) when plugged in — switches automatically.
- Hub: NVIDIA Jetson — Eclipse Mosquitto, Eclipse hawkBit, SDV API, PostgreSQL, published on the internet
  with Tailscale Funnel at one fixed address.
- Clients: mobile app and web, on any network.
- **Internet only.** Vehicle, hub and phone may each be on a different network; the vehicle connects out by itself.

| # | Use case | What the audience sees | Eclipse projects | Done when |
|---|---|---|---|---|
| UC1 | **Live telemetry anywhere** | Speed, battery, gear, steering, throttle, brake on the phone, with data age and CAN source (sim / PCAN) | Leda, Kanto, KUKSA, Velocitas, Mosquitto (+ COVESA VSS) | Phone on another network shows live values, ≤300 ms CAN-to-phone |
| UC2 | **Fleet management** | Fleet list, online/offline appears by itself when the VM starts or stops, speed history chart, alerts | Mosquitto, Leda | Powering off the VM shows "offline" within seconds; a second VM appears as a second vehicle |
| UC3 | **Remote diagnostics** | Components and versions, active faults, CAN status, system health, update status, logs | Kanto, KUKSA, Leda (SOVD-shaped, OpenSOVD later) | Switching the simulator to "CAN silent" or "low battery" raises a fault in the app; it clears when switched back |
| UC4 | **App update without restart** | hawkBit offers a new vehicle-gateway version; user taps Install; app swaps live, no reboot | hawkBit, Kanto, Velocitas | New version reported in app and hawkBit; telemetry keeps flowing |
| UC5 | **OS update with user consent** | v3.0 → v3.1 offered; downloads in background; Install now / When parked / Later / Skip; waits for Park; installs while running; "Restart now / Later"; boots new version | hawkBit, Leda, RAUC | Nothing installs or reboots without the user; app shows 3.1.0 after restart |
| UC6 | **Automatic rollback** | v3.1.1-broken installed with consent; post-boot health check fails; vehicle returns to the previous version by itself | hawkBit, Leda, RAUC | App and hawkBit report "rolled back"; vehicle runs the previous version |
| UC7 | **Remote deployment** | The same VM image runs on another team's machine and network; managed entirely from KLE (data, diagnostics, updates) | All of the above | VM on a different network appears in the fleet and accepts an update |

**OTA safety rules (UC4–UC6):** no install without user consent (unless hawkBit marks it mandatory); installs only
in Park, speed 0, battery ≥ 30 %; OS updates activate only on the restart the user chooses; a new OS version
becomes permanent only after the health check passes; updates are signed with the project's own key.

**Not in today's demo (planned):** companion lock/unlock, AI emergency braking, OpenSOVD, Eclipse Symphony,
Eclipse LMOS, openDuT, S-CORE, Open Vehicle API, on-vehicle display UI.

**Simulator scenarios** (engineer role, from the app or API): `drive` (default 60 s loop), `idle`, `hard_brake`,
`low_battery`, `can_silent`.
