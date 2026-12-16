# What we changed in Eclipse Leda

Upstream base: Eclipse Leda `meta-leda` with Yocto **kirkstone**, `MACHINE = genericx86-64`, `DISTRO = leda`, built on the arm64 Jetson (cross for x86-64) with `kas`. The raw diffs and files are in `sources/leda-changes/`. Reasons are in `02-issues-and-fixes.md` (issue numbers in brackets).

## 1. Build environment
| Item | Change |
|---|---|
| Build disk | Loop-mounted ext4 image `yocto_build_disk.img` on the external Seagate drive, mounted at `~/yocto_build` (internal disk too small) [B9, B10] |
| Mode | Jetson `nvpmodel -m 0` and `jetson_clocks` for the long builds; overnight builds; recovery with `e2fsck` after power loss [B9, B26] |
| Cache | `sstate-cache` and `downloads` kept; `build/tmp` purged when sysroots collided [B13] |

## 2. kas and layer configuration (`kas/common-kirkstone.yaml`, `kas/leda-genericx86-64.yaml`)
- New standalone kas file for **genericx86-64** (was qemux86-64 only); invalid `meta-rauc-genericx86` layer removed [B11].
- `meta-kanto` pinned to `v1.0.0-kirkstone`; extra `meta-lts-mixins` branch `kirkstone/go` added.
- `IMAGE_INSTALL:append = " telemetry-manifest"` (first version), later `packagegroup-sdv-kle`.
- `IMAGE_FSTYPES:append = " ext4"` so RAUC bundles can be built; `wic.vmdk` and `wic.qcow2` for VMware and QEMU [B14].
- `EFI_PROVIDER = "systemd-boot"`, `WKS_FILE = sdv-image-all-systemd-boot.wks`, `EXTRA_IMAGEDEPENDS:remove = "u-boot"` [B16].
- `INCOMPATIBLE_LICENSE` removed from the image recipe so the EFI bootloader can be packaged [B15].
- RAUC signing: the public Leda example CA was replaced by the **project's own CA** (RSA 4096); key kept on the Jetson (not in this dossier).

## 3. Disk layout and boot (WIC)
| Partition | Upstream | Ours |
|---|---|---|
| BOOT (EFI, systemd-boot) | with U-Boot on x86 | systemd-boot; entries `boot.conf` (slot A, `root=PARTLABEL=root_a`) and `boot-b.conf` (slot B, `root_b`) [C2] |
| rescue | present | kept (10 M fixed) |
| `root_a`, `root_b` | about 750 MB | **1536 MiB each** so any bundle fits either slot [C8, B23] |
| `data` | 2 GB | **6144 MiB** [B4] |

## 4. RAUC and updates
| Item | Change |
|---|---|
| `system.conf` | Own file for genericx86-64: `compatible=KLE-SDV-Leda-genericx86-64`, `bootloader=custom`, slots `/dev/sda4` (A) and `/dev/sda5` (B), keyring `/etc/rauc/ca.cert.pem`, status in `/data/rauc` |
| Custom boot backend | `rauc-systemd-boot-backend.sh`: **one-shot boot** into the new slot with `LoaderEntryOneShot`; the slot becomes the permanent default only after `sdv-health-check` marks it good; a failed or hung trial boot returns to the old slot [C9] |
| Bundles | `sdv-rauc-bundle-full` and `-minimal` bbappends; `build_rauc_bundle.sh` helper |
| Release flag | `SDV_VERSION` (reported to hawkBit and the app) and `SDV_FAULT_INJECT=1` to build a deliberately unhealthy release for the rollback demo |

## 5. Kanto and containers
- `container-management_%.bbappend`: removed `SRCREV=AUTOREV`, added systemd drop-in `Environment=HOME=/root` [B18].
- Kanto 0.1 manifest rules applied: mounts as top-level `mount_points`; no empty `devices` with `privileged:true`; log options `max_files` [B3].
- `kanto-auto-deployer` enabled by the flag file `/data/var/lib/kanto-auto-deployer/KAD.enabled`; manifests directory `/data/var/containers/manifests` [B21].
- Stale snapshot safeguard `kanto-cleanup-snapshots.sh` / `sdv-cleanup-snapshots.sh` [C5, C12].
- New manifests: `zenoh.json`, telemetry (v2 era), later `can-feeder`, `vehicle-gateway`, `cockpit`, `opensovd`, KUKSA `databroker` 0.4.1 [B1 to B3].

## 6. Kernel and networking
- `kanto-container-networking.cfg`: BRIDGE, VETH, NETFILTER (ADVANCED), IP_NF_IPTABLES/FILTER/NAT/MASQUERADE, XT match addrtype/conntrack/ipvs, NF_NAT, NF_CONNTRACK [B17].
- `80-wired.network` (systemd-networkd): match `en*` and `eth*`, DHCP, so VMware and QEMU NICs both work.
- `sdv-misc-kernel-config.inc`, `systemd-conf_%.bbappend`; udev rule `80-sdv-can.rules` and `sdv-can-setup` (PEAK PCAN-USB listen-only, virtual CAN fallback `vcan0`).

## 7. Our platform layer: `meta-sdv-kle` (v3)
Recipe `sdv-platform_3.0.bb` installs under `/usr/lib/sdv` and enables six services: `sdv-can-setup`, `sdv-apps`, `sdv-uplink`, `sdv-ota-agent`, `sdv-diag-agent`, `sdv-health-check`; plus `data.mount`, `/etc/sdv/sdv.conf`, `/etc/sdv/apps/*.json` (can-feeder, vehicle-gateway, cockpit, opensovd) and `/etc/sdv-release`. Image bbappends for `sdv-image-all/full/minimal/data`; `sdv-boot-entries` recipe; `packagegroup-sdv-kle`. Dependencies: python3, paho-mqtt, requests, iproute2, can-utils, rauc.

## 8. Image and release history (from the documents)
| Version | Note |
|---|---|
| v2 era (Sep to Oct) | qemux86-64 then generic x86; telemetry over HTTP; manual RAUC |
| 3.0.0 | First v3 image (26 Nov), UC1 to UC4 verified |
| 3.0.1 | Rebuild checked in `logs/sdv-build-v3.0.1.log` (0 errors) |
| 3.1.0 | Signed full bundle (195 MB) for the OS-update demo |
| 3.1.1-broken | Built with `SDV_FAULT_INJECT=1` for the rollback demo |
| 3.1.4 | Booted, data broker failed, automatic rollback to 3.0.0 (30 Nov) |
| 3.2.0 | Final image on the Seagate drive: `sdv-vehicle1-v3.2.0.vmdk` plus minimal RAUC bundle, `SHA256SUMS`, setup guide |
Vehicle app versions: can-feeder 1.0.1 to 1.0.3, cockpit 1.0.0 to 1.0.4, vehicle-gateway 1.1.0 and 1.1.1, opensovd 0.1.1 and 0.2.0.
