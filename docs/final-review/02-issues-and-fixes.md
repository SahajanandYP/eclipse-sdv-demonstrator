# Difficulties, errors and fixes

Confidence key: **V** verified working afterwards; **T** fixed according to the transcript or document (not re-tested now); **O** open. Dates are approximate when only file dates exist.

## A. First attempt: Jetson-first architecture (7 to 8 Sep)
| # | Problem | Cause | Fix / outcome | Conf. |
|---|---|---|---|---|
| A1 | `sdv-vehicle-autorun` service restarting, status `217/USER` | systemd unit pointed at a path with a space (`Eclipse SDV`) and a user problem | Unit and paths corrected during the session | T |
| A2 | Cockpit window would not start: `no module named pygame` | Dependency missing on the target | Install step added; you asked for an OS-version check so install commands match Ubuntu 18 to 26 | T |
| A3 | Dashboard showed battery right but speed 0 and mode N although the board moved | Wrong CAN frame/byte decoding; you identified the byte that changes (`...5F 61 00`, the `61` byte) | Mapping investigated; the "did you configure from the CAN IDs I gave or take random ones" question exposed that mapping was not from the supplied file | T |
| A4 | OTA only by `git pull` on the vehicle | Design mistake: the vehicle should receive updates automatically with a consent pop-up | Led to the decision to use hawkBit + RAUC later | T |
| A5 | `git push` rejected: token lacked `workflow` scope (`.github/workflows/build-apk.yml`) | GitHub PAT permissions | Token rights corrected / workflow file handled | T |
| A6 | Python `SyntaxError` in `native_fleet_app.py` (`\n` characters in the file) | File written with literal `\n` | Rewritten | T |
| A7 | Cloudflare tunnel binary: `Exec format error` | arm64 binary downloaded for an x64 board | amd64 binary used; later Cloudflare restricted anonymous tunnels | T |
| A8 | ROS `source` error in an unrelated workspace | Typing error (`source␣`) | Ignored | T |
| A9 | Whole architecture judged obsolete | Jetson treated as the vehicle; each vehicle needs its own OS; fleet hub separate | Fresh start with official Eclipse projects (Phase 2) | V |

## B. Leda build and edge platform (Sep to Oct), from the Antigravity bug register and chats
| # | Symptom | Cause | Fix | Conf. |
|---|---|---|---|---|
| B1 | Velocitas app: `coroutine 'VehicleApp.run' was never awaited` | SDK 0.7+ made `run()` asynchronous | Wrapped in `asyncio.run(app.run())`; image rebuilt | T |
| B2 | FeederCAN crash loop | DBC and mapping files were 0-byte stubs from the recipe | Real DBC and a valid VSS mapping installed | T |
| B3 | `FileNotFoundError ...Model3CAN.dbc` | Kanto 0.1 ignores mounts under `host_config.mounts` | Use top-level `mount_points` with `rprivate` bind | T |
| B4 | `ENOSPC` during image or first boot | `/data` only 2 GB | `/data` raised to 6 GB (`--size 6144M`) | T |
| B5 | `exec format error` for the telemetry image | Image built on arm64 Jetson, VM is x86-64 | `docker buildx build --platform linux/amd64`, new tag `v2`/`v3` (cache of `latest` ignored) | T |
| B6 | hawkBit UI 404 | Newer server image has no built-in UI | Separate `hawkbit-simple-ui` deployed | T |
| B7 | hawkBit UI refused | UI listens on 8088, service mapped 8080 | Service `targetPort` corrected | T |
| B8 | `curl: (7) connection refused` on Jetson file server | Stale Python process holding the port; host IP changed | `fuser -k`, new port, firewall rules | T |
| B9 | Build disk `Input/output error` after power-off | Loop device lost, ext4 journal inconsistent | `e2fsck -y`, clean `losetup` and remount | T |
| B10 | Build disk went read-only | Kernel remounted after errors | Unmount, repair, remount `rw` | T |
| B11 | `meta-rauc-genericx86` does not exist | The community layer has no generic x86 BSP | Layer removed from the kas file | T |
| B12 | `grub` configure error `AM_INIT_AUTOMAKE` | Corrupt build state after power loss | `bitbake -c cleansstate grub-native grub` | T |
| B13 | Sysroot overlap (`systemd-serialgetty`, `grub-bootconf`) | Stale sysroot manifests | Removed `build/tmp`, kept `sstate-cache` and `downloads` | T |
| B14 | RAUC bundle: missing `...rescue-genericx86-64.ext4` | Machine default builds only `wic` | `IMAGE_FSTYPES:append = " ext4"` | T |
| B15 | `grub-efi incompatible license GPL-3.0` | `INCOMPATIBLE_LICENSE` in the image recipe | Setting removed for this build | T |
| B16 | VM boot: CPU **triple fault**, "U-Boot EFI Payload" | U-Boot as x86 bootloader under QEMU/VMware | `EFI_PROVIDER = systemd-boot`, u-boot removed, new WKS file | T/V (later releases boot) |
| B17 | `container-management` panic in `initializeDefaultHostNetwork` | Kernel lacked bridge/netfilter options for Kanto's libnetwork | `kanto-container-networking.cfg` (BRIDGE, VETH, NETFILTER, iptables, NAT, conntrack) plus iptables | T/V |
| B18 | Kanto `HOME` panic loop | Service ran without `HOME` | systemd drop-in `Environment=HOME=/root` in the recipe | T |
| B19 | Containers corrupted: `no space left` while pulling v2 | Small data partition | Partition grown (see B4) | T |
| B20 | `kanto-cm create`: unknown shorthand `-e`, `-f` | Kanto uses `--e`; no `-f` on remove | Commands corrected (also fixed in code in Nov, see C1) | V |
| B21 | Manifest typed on the VM did nothing; `rauc` inactive (dead) | Manual JSON; RAUC service starts on demand | Manifests baked into the image and watched by `kanto-auto-deployer`; enable flag `KAD.enabled` | T |
| B22 | VMware could not boot the QEMU image | Missing VirtIO drivers | Generic x86-64 target with SATA/e1000 | V |
| B23 | Image showed `Root 754 MB, only 137 MB free` | Slots too small | Enlarged later (1.5 GiB slots) | V |
| B24 | 2 to 3 s delay from the VM to the cloud dashboard | HTTP POST telemetry through a tunnel | Replaced in v3 by MQTT over WebSocket, persistent session and live stream at up to 20 Hz | V |
| B25 | ngrok limits reached; Cloudflare anonymous tunnels restricted | Free-tier limits | Moved to **Tailscale Funnel** (fixed public address) | V |
| B26 | Jetson powered off in the middle of a build | Accidental | Build resumed from the sstate cache | T |
| B27 | Windows/PowerShell: "running scripts is disabled", Expo CLI problems | Host policy | Worked around on the personal laptop | T |
| B28 | Two Antigravity tasks running at once during a build | Chat tasks left open | Tasks stopped | T |

## C. v3 platform (25 Nov to 2 Dec), from Claude Code sessions and project documents
| # | Problem | Cause | Fix | Conf. |
|---|---|---|---|---|
| C1 | `kanto-cm create` failed | `sdvcommon.py` passed `-e`; Kanto needs `--e` | Fixed in vehicle code and Yocto layer | V |
| C2 | Image had no root device ("root=None") | WIC wrote no EFI boot entries | Layer adds `boot.conf` (slot A) and `boot-b.conf` (slot B) | V |
| C3 | Slot script failed; `/data` not mounted; apps not created | Windows line endings; missing mount unit; wrong container flag | Scripts converted and verified inside the image, `data.mount` added | V |
| C4 | hawkBit errors; hub API crashed on restart | Duplicate admin setting; stored JSON read as text | Fixed; restart paths tested | V |
| C5 | KUKSA databroker stopped after a reboot | Stale containerd snapshot | Safe snapshot clean-up (only unreferenced snapshots, only when the manager answers) | V |
| C6 | Symphony and hawkBit offers alternated | Two Symphony instances reconciling | Single instance; restart Symphony before a release | V |
| C7 | Slow image pulls; college Wi-Fi resets `*.example.net` | Network filtering | App images pre-loaded into containerd; phone hotspot used | V |
| C8 | OS bundle did not fit the old second slot (install failed at 99 %) | Slots too small | Slots 1.5 GiB each; bundles fit either slot | V |
| C9 | Slot never switched | EFI variables not mounted; boot-variable written several times | Custom RAUC backend with one-shot boot (`LoaderEntryOneShot`) and a "good" state file | V |
| C10 | Download dropped or arrived corrupt | Flaky hotspot | Resumable downloads (Range), checksum, 20-attempt stall limit | V |
| C11 | Update stuck in "downloading" | No progress detection | Stall handling and clear states | V |
| C12 | 3.1.4 booted but databroker failed; vehicle rolled back to 3.0.0 on 30 Nov | Leftover snapshot (see C5) | The rollback itself worked; clean-up fixed | V |
| C13 | Duplicate feeder containers on 1 Dec | App manager acted on an empty list while container management was starting | Never act on a failed listing; remove duplicates by id | V |
| C14 | Brake always 49 %; steering constant | Wrong frame (0x12890812) and wrong bytes | Corrected: brake binary from `0x1826FF81`, steering from Modbus; unverified signals kept marked test | V |
| C15 | Steering angle rejected by KUKSA | Wrong datatype | Integer type required | V |
| C16 | Owner could see other owners' vehicles | Early app used the admin account | Per-owner accounts, server-side scoping, password-fingerprint tokens, invitation codes | V |
| C17 | History empty; faults not restored after a hub restart | Memory-only state | Events stored in PostgreSQL; active faults rebuilt from events and refreshed from the vehicle | V |
| C18 | AI assistant: stale test process kept answering | New instance failed to bind its port | Killed the right process and retested | V |
| C19 | AI greeted every question and skipped lookups | One prompt mixed chat and vehicle logic | Separate router, small-talk agent and helper (20 of 20 evaluation) | V |
| C20 | AI called an offline vehicle healthy; read finished events as current faults | Model judgement | Safety net in `explain.merge`; history labelled "Earlier:" | V |
| C21 | Kotlin build error | Unescaped quotes in a prompt | Escaped | V |
| C22 | OpenSOVD faults and versions return errors | VM answers diagnostics slowly; server waits 3 s | Designed fix (background refresh); not built | O |
| C23 | Vehicle showed offline though connected (2 Dec, about 14:10) | Jetson's Tailscale lost its control connection | `systemctl restart tailscaled`; vehicle reconnected by itself | V |
| C24 | Jetson disk 94 % full | Builds, model, old sources | Clean-ups; 5 to 6 GB free; `Desktop/src` undecided | O |
| C25 | Doc/CAN mapping confusion at the start of v3 | Old v2 documents still around | `USE-CASES-v3.md` replaced them | V |

## D. Warnings seen in builds (not errors)
- `preferred version 14.0.6 of llvm not available` (only 13.0.1): harmless for this image (3.0.1 build log).
- Yocto parse of 2750 recipes with 0 errors; 4260 targets, 357 skipped (same log).

## E. Open problems to state honestly in the review
Hub is a single Jetson with no backup; park brake unverified; accelerator frame unidentified; OpenSOVD fault/version items slow on the VM; assistant, Funnel and console do not auto-start; signing keys live on the Jetson; physical failure-injection tests not yet run (conceptual plan in `../handover/12-failure-cases.md`).
