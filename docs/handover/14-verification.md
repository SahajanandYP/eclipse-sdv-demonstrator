# 14. Verification: what was tested and how

Status words: **verified** (seen on the real system), **tested** (automated or simulated), **designed** (follows from the code, not provoked).

## 14.1 Use cases
| UC | Verified by | Status |
|---|---|---|
| UC1 Live vehicle data to the hub | Cockpit, hub and app show the same values; source and age shown | Verified |
| UC2 Fleet console | Operators see presence, faults, updates, history | Verified |
| UC3 Faults and diagnostics | Faults raised and cleared on the vehicle, shown on the hub | Verified |
| UC4 Update with owner consent (apps) | Offer, consent, install, restore on failure | Verified |
| UC5 OS update with rollback | Successful OS update on 2 Dec; deliberately broken release rolled back automatically | Verified |
| UC6 Automatic rollback | Real rollback on 30 Nov; deliberately broken release rolled back | Verified (confirmed by user 2 Dec) |
| UC7 Remote deployment | Same image on another machine and network, managed from the hub | Verified (confirmed by user 2 Dec) |
| Extra: owner app | Reported complete by the app team on 2 Dec | Verified by user |
| Extra: plain-language health and assistant | 20 of 20 evaluation questions; real vehicle report | Verified |
| Symphony | Desired state sent through the bridge; target seen; resend after restart | Verified by user |
| OpenSOVD | Live signals through the hub match the cockpit | Verified (faults/versions: known gap) |

## 14.2 Automated checks
| Suite | Location | Scope |
|---|---|---|
| AI evaluation | `hub/assistant/eval` | 20 questions across nine situations plus health report status checks |
| OpenSOVD tests | `vehicle/sovd/tests/run-test.sh` | 23 checks with a throwaway broker and fake diagnostics agent |
| Feeder and profile tests | `vehicle/apps` tests | Profile decoding, Modbus against a fake device |
| Simulator scenarios | `sim/cmd` | drive, idle, hard_brake, low_battery, can_silent |

## 14.3 Incidents that proved the safeguards
See section 12.11: bundle too large, boot slot switch, resumed downloads, a real rollback on 30 Nov, duplicate containers, wrong frame mappings, a Tailscale outage, history shown as current by the AI.

## 14.4 Not verified
Physical failure injection (power cuts, cable pulls, scripted fault runs); park brake; accelerator frame; OpenSOVD fault and version items on the slow VM; behaviour with more than one vehicle; load or long-duration runs; restore from a backup (none exists).
