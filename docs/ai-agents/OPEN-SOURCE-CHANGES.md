# Changes AI agents made while building the open-source projects, and what happened

This lists what had to be changed in the Eclipse and other open-source projects to make them build and run here, who made each change, and the result.

**How to read it**
- **Who:** *Antigravity* = September to October work (with the team). *Claude Code* = the Claude Code session on the Jetson, 25 November onwards. Attribution is by the period in which a change appears in the records.
- **Result:** *worked* = seen working afterwards; *per log* = the record says fixed, not re-tested later; *open* = not solved.
- **Proof:** the raw diffs and files are in `../final-review/sources/leda-changes/`; each problem is in `../final-review/02-issues-and-fixes.md` (numbers such as B16 or C9).
- As far as the recorded diffs show, the changes are to build recipes, configuration, manifests and packaging, plus new code of our own. No change was sent upstream.

## Eclipse Leda and the Yocto build

| # | Change | Who | Why | What happened |
|---|---|---|---|---|
| 1 | `kas/common-kirkstone.yaml`: added `meta-lts-mixins` (Go), pinned `meta-kanto` to `v1.0.0-kirkstone`, added our `telemetry-manifest` | Antigravity | Build needed a newer Go and a fixed Kanto version | Build succeeded; per log |
| 2 | New `kas/leda-genericx86-64.yaml`; removed the non-existent `meta-rauc-genericx86` layer (B11) | Antigravity | Upstream target was QEMU only | Image for generic x86-64; worked |
| 3 | `EFI_PROVIDER = systemd-boot`, U-Boot removed, new disk layout (B16) | Antigravity | U-Boot caused a CPU triple fault in the VM | VM boots; worked |
| 4 | The new disk layout had no boot entries (C2) | Antigravity's layout, fixed by Claude Code | Side effect of change 3 | First v3 image booted with no root device; fixed with `boot.conf` and `boot-b.conf`; worked |
| 5 | `INCOMPATIBLE_LICENSE` commented out in the image recipe (B15) | Antigravity | GPL-3 packages blocked the bootloader packaging | Build passed. **Side effect:** the image can now include GPL-3 software; this needs a licence review before any product use |
| 6 | `IMAGE_FSTYPES += ext4` (B14) | Antigravity | RAUC bundle needed an ext4 rootfs | Bundles build; per log |
| 7 | Data partition 3 GB (2 GB in places) to 6144 MiB (B4, B19) | Antigravity | No space left while pulling containers | Fixed; per log |
| 8 | Root slots about 750 MB to 1536 MiB each (B23, C8) | Claude Code | A full update failed at 99 % | Updates fit either slot; worked |
| 9 | Removed `build/tmp`, cleaned `grub` state, repaired the build disk after power loss (B9, B12, B13) | Antigravity | Corrupted build after power cuts | Build resumed from cache; per log |
| 10 | Wired network file and CAN network settings in systemd | Antigravity | VMware and QEMU network cards | Network comes up; per log |
| 11 | New layer `meta-sdv-kle`: six services, app manifests, data mount, health check | Claude Code | Put the v3 platform into the image | Worked after fixing Windows line endings and a missing mount unit (C3) |

## RAUC (A/B updates)

| # | Change | Who | Why | What happened |
|---|---|---|---|---|
| 12 | `system.conf` rewritten for x86-64 (`/dev/sda4`, `/dev/sda5`, `bootloader=noop`) | Antigravity | The example config was for U-Boot under QEMU | Slots defined, but nothing switched them |
| 13 | Custom boot backend with one-shot boot (`bootloader=custom`, `LoaderEntryOneShot`) (C9) | Claude Code | The slot never switched | Trial boot and rollback work; real rollback on 30 Nov |
| 14 | The public Leda example signing CA replaced by the project's own | Claude Code | The example private key is public | Only our bundles are accepted |

## Eclipse Kanto (containers)

| # | Change | Who | Why | What happened |
|---|---|---|---|---|
| 15 | Kernel options for bridge, veth, netfilter and NAT; `iptables`, `iproute2`, `bridge-utils` added (B17) | Antigravity | `container-management` crashed on start | Fixed; per log |
| 16 | systemd drop-in `HOME=/root` (B18) | Antigravity | Crash loop without `HOME` | Fixed; per log |
| 17 | Removed `SRCREV = AUTOREV` in two recipes | Antigravity | Builds took whatever was newest | Builds are repeatable |
| 18 | Manifest format: top-level `mount_points`, no empty `devices` with privileged (B3) | Antigravity | Files were not mounted, so the DBC was "not found" | Fixed; per log |
| 19 | `kanto-cm` options `--e` instead of `-e` (B20, C1) | Claude Code | Containers could not be created | Worked |
| 20 | Snapshot clean-up script at boot (C5, C12) | Antigravity first; made safe by Claude Code | Stale snapshots stopped containers | A leftover snapshot still broke the data broker in 3.1.4; the health check rolled the vehicle back; the clean-up was then made conservative |
| 21 | App manager waits for a successful listing and removes duplicates (C13) | Claude Code | It acted on an empty list and created duplicates | Worked |

## Eclipse KUKSA, Velocitas and the feeder

| # | Change | Who | Why | What happened |
|---|---|---|---|---|
| 22 | Databroker manifest switched to **host network**; port mapping and log limits removed | Antigravity | Containers could not reach each other | Worked. **Side effect:** less isolation between the broker and the vehicle network, and logs no longer capped |
| 23 | Feeder manifest set to **privileged** with host network | Antigravity | Access to the CAN interface | Worked. **Side effect:** that container had full access to the system |
| 24 | A Tesla Model 3 DBC installed as the skateboard's vehicle profile | Antigravity | No skateboard DBC was available; the recipe's files were empty (B2) | The feeder stopped crashing, but signals were not decoded correctly for our vehicle; replaced in v3 by a measured profile (C14, C25) |
| 25 | Velocitas app wrapped in `asyncio.run` (B1) | Antigravity | SDK 0.7 made `run()` asynchronous | App ran; per log |
| 26 | Images built with `buildx --platform linux/amd64` (B5) | Antigravity | Built on ARM, run on x86 | Fixed; per log |
| 27 | Integer type for steering angle (C15) | Claude Code | KUKSA rejected the value | Worked |
| 28 | Own can-feeder with a CAN and Modbus profile; brake and steering remapped after physical tests (C14) | Claude Code | Earlier frame notes were wrong | Brake showed 49 % constantly before; correct after |

## Hub-side projects

| # | Project | Change | Who | What happened |
|---|---|---|---|---|
| 29 | Eclipse hawkBit 1.2.1 | Repackaged for ARM64 (`hub/hawkbit/Dockerfile`): upstream publishes x86-64 images only | Claude Code | Runs on the Jetson; worked |
| 30 | hawkBit (earlier) | Separate `hawkbit-simple-ui`, port corrected (B6, B7) | Antigravity | UI reachable; later replaced by our own console |
| 31 | Eclipse Symphony 0.49.4 | Standalone run, plus our bridge to hawkBit; single instance (C6) | Claude Code | Two instances had offered updates alternately; fixed, tested 2 Dec |
| 32 | Eclipse OpenSOVD | Upstream image serves only mock data, so a small Rust server was written on its library | Claude Code | Live data works; fault and version items still time out on the slow VM (C22, open) |
| 33 | Eclipse LMOS (ARC) | The published command-line runner points to a build that no longer exists; wrote a service directly on the ARC libraries | Claude Code | Assistant works, 20 of 20 evaluation questions; needed separate agents and a rule-based safety net (C19, C20) |

## What these changes mean for anyone reusing this

1. Review the licence setting (change 5) before distributing the image.
2. Recheck container isolation (changes 22 and 23, and the v3 cockpit app, which still runs privileged) before production.
3. Test every vehicle signal against a physical action (changes 24 and 28).
4. After changing the boot loader or disk layout, check the built image, not only the build log (changes 3 and 4).
