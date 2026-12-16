# 6. Updates and lifecycle

## 6.1 Principles
1. **Consent.** The vehicle shows an *offer*; nothing installs until the owner decides, unless the offer is marked mandatory.
2. **Safe state.** An approved update waits until the vehicle reports live data, is in Neutral, stopped (speed 0.2 km/h or less), with the battery at or above 30 % (`OTA_MIN_SOC`).
3. **No surprise restarts.** An OS update installs into the spare slot; the running system keeps running until the owner chooses *Restart now*.
4. **Trust before install.** Every file is checked against hawkBit's checksum; an OS bundle must also verify against the project's signing key.
5. **Permanent only after proof.** A new OS slot becomes permanent only if the post-boot health check passes. Otherwise the vehicle returns to the previous slot by itself.
6. **Every step is reported** to hawkBit and to the hub (`ota/state`), so operators and owners see where an update is.

## 6.2 Two kinds of update
| | App update | OS update |
|---|---|---|
| Content | A manifest (name, version, image, arguments) uploaded to hawkBit; the image is pulled from the hub registry | A signed RAUC bundle (minimal about 172 MB; full about 195 MB) |
| Install | Replace the Kanto container; health-check it; restore the old one on failure | RAUC writes the inactive slot; the running slot is re-marked active |
| Restart | None | On the owner's *Restart now* |
| Rollback | Immediate, to the previous manifest | Automatic after a failed health check; also if the new slot cannot boot |

## 6.3 The update agent
`sdv-ota-agent` polls hawkBit's device API (outbound HTTPS, token authentication; about every 30 s as hawkBit instructs), sends the vehicle's
versions as attributes, and handles one action at a time.

### States
```
idle ─► downloading ─► offered ─► waiting_conditions ─► installing ─┬─► success                (app update)
                         │  ▲            ▲                         └─► restart_required ─► verifying ─┬─► success
                         │  └─ later ────┘                                                          └─► rolled_back
                         └─► (skip) idle        failed: download, signature or install problem; the old version stays
```
| State | Meaning |
|---|---|
| `downloading` | Background download with progress (resumable) |
| `offered` | Verified and ready; waiting for the owner. `later` snoozes (default 60 minutes), `skip` rejects (not allowed for mandatory) |
| `waiting_conditions` | Approved; waiting for the safe state; `blocked_reason` says what is missing |
| `installing` | Apps first (no restart), then the OS bundle |
| `restart_required` | OS installed in the spare slot; `restart_now` or `restart_later` |
| `verifying` | Restarted into the new slot; the health check is running |
| `success`, `failed`, `rolled_back` | Final states, reported to hawkBit |

### Owner commands (`ota/cmd`)
`install_when_parked` and `install_now` (identical: both wait for the safe state), `later`, `skip`, `restart_now`, `restart_later`.
Commands older than 10 minutes are ignored (the message session is persistent, so a command can arrive late after an outage).

### Download robustness
Downloads resume with HTTP Range after any interruption (this matters on a hotspot); progress is reported about every 4 MB; the
download is abandoned only after 20 consecutive attempts that bring no new data; a checksum mismatch deletes the file; older download
folders are removed so the data partition does not fill; an interrupted agent re-fetches a half-finished action after a restart.

## 6.4 The health check and rollback
After a restart into a new slot, `sdv-health-check` polls for up to about three minutes and requires **all** of:
| Check | Meaning |
|---|---|
| Data broker | TCP connection to the KUKSA Databroker works |
| Local messaging | TCP connection to the vehicle's Mosquitto works |
| Apps | Every app in the manifests is running |
| Vehicle data path | A summary message has been seen (the data path is alive; a switched-off vehicle must not cause a rollback) |

Healthy: `rauc status mark-good booted`, the update becomes permanent. Unhealthy: `mark-bad` for the booted slot, `mark-active` for the other
slot, and a reboot, which returns the vehicle to the previous version. If the new slot cannot even boot, the one-shot boot entry expires and the
next start uses the old slot. On normal boots the check only records its result and marks the booted slot good.
A release built with `SDV_FAULT_INJECT=1` is deliberately unhealthy and exists to demonstrate this. Both the demonstration (2 Dec) and one
unplanned rollback (30 Nov, data broker failure) are **verified**.

## 6.5 Publishing a release
Releases are published from the fleet console (page *Updates*, application or OS tab) or with `hub/scripts/release.sh`.
| Step | What happens |
|---|---|
| Choose | An app version (needs a manifest in `vehicle/releases/<app>-<version>/` and its image in the registry) or a bundle from `~/sdv-releases` |
| Pre-flight | Warns about reinstalling, downgrades, versions marked superseded or test, offline vehicles, a pending update that would be replaced; blocks a vehicle that is mid-install, retired or not provisioned; for OS bundles checks that hawkBit does not already hold a different file under the same version |
| Publish | Creates hawkBit software module and distribution set (types `os`, `app`, `os_app`) and assigns a **soft** update to the vehicle |
| Follow | Rollout card: Published, Download, Consent, Install, Restart, Verified; the console can also send the owner's decisions and withdraw a pending offer |

Version status in the catalog (`recommended`, `available`, `test`, `superseded`) is an operator note, not a technical gate.
Image building: app images with `docker buildx build --platform linux/amd64` into the local registry (`localhost:5000/sdv/...`); vehicles pull through the public path.
OS images and bundles are built with BitBake from the Seagate build disk (`docs/BUILD-IMAGE.md`).

## 6.6 Orchestration with Eclipse Symphony
The console page **Desired state** lets an operator declare "vehicle X should run app Y version Z". Symphony (standalone, state in memory) keeps one
solution and one instance per vehicle and app and calls the **bridge**, which offers the update through hawkBit. The vehicle still asks its owner.
Bridge rules protect updates: an active update of any kind is never cancelled; a version already installed or already declined is not offered again;
a withdrawn offer is offered again. Because Symphony keeps no state, the console remembers declarations and shows *Not in Symphony* with a *Send again* button after a restart.
The Symphony test was completed on 2 Dec. A declaration whose version the vehicle declines stays declined until the operator publishes it explicitly.

## 6.7 Release history (summary)
Apps: cockpit 1.0.0 to 1.0.4; can-feeder 1.0.0 to 1.0.3 (1.0.2 had a wrong brake mapping and is marked superseded); vehicle-gateway 1.0.0, 1.1.0, 1.1.1; OpenSOVD 0.1.1 (mock) and 0.2.0 (real data).
OS: 3.0.0, 3.1.0, 3.1.1-broken, 3.1.2, 3.1.4, **3.2.0**; the earlier bundles were removed from disk to save space (3.1.x had known faults).
