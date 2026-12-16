# 15. Decisions and roadmap

## 15.1 Decisions taken
| Decision | Reason |
|---|---|
| Lock and unlock out of scope (25 Nov), then allowed as a limited Auto-mode demo (10 Dec) | Actuation needs bounds and a safety owner; see 12.9 |
| Read-only toward the vehicle (listen-only CAN, no Modbus writes, read-only AI) | Software faults cannot move the vehicle |
| Local language model (qwen2.5:7b, Ollama) with LMOS ARC | Data stays on the hub, no per-question cost |
| Owner accounts scoped per request, staff refused from the internet | Fleet access is an operator function |
| hawkBit for updates, soft assignment with owner consent | Owner stays in control; install only in safe state |
| A/B slots with a health check | Automatic rollback |
| Email setup dropped | Not needed; invitation codes are shown to the operator |
| OpenSOVD built as a small Rust program on the server library | Upstream image only serves mock data |
| No retraining of the model for now | Instructions and notes change instantly; fine-tuning needs hundreds of reviewed examples |
| Remote brake-hold proposal reviewed, not built | Open safety questions |

## 15.2 Open items
| Item | Notes |
|---|---|
| OpenSOVD 0.2.1 | Background refresh with longer waits; designed, not built |
| Open Vehicle API, S-CORE, openDuT | Not evaluated; openDuT is the candidate for failure automation |
| Assistant, Funnel, console autostart | Manual after reboot |
| Signing keys off the Jetson; Jetson SSH hardening | Security gaps in chapter 11 |
| Registry catalogue listing public | Hide or require credentials |
| Disk space | About 5 GB free |
| Park brake unverified; accelerator frame unidentified | Needs physical test |
| Failure items from 12.7 | Container restart, steering stale flag, storage fault, backups |
| Deck and documentation refresh | This handover set |

## 15.3 Suggested sequence
1. Physical failure phase using the plan in 12.10; fix residual risks 3 to 5.
2. Backups and autostart; hide the registry listing.
3. Move the hub to a cloud host; keys to a hardware token.
4. Staged rollout across more than one vehicle.
5. Evaluate Open Vehicle API, S-CORE and openDuT.
6. Only then consider actuation, with a safety concept owned by the vehicle's safety lead.
