# KLE SDV demonstrator — agreed scope (v3)

Source: industry scope deck (KLE_Industry_Eclipse_SDV_Scope.pptx) and industry shortlist email.
Decision (user, 25 Nov 2026): **everything in the industry scope except companion lock/unlock and AI emergency braking.**
Supersedes the earlier v2 documents. Use cases are detailed in USE-CASES-v3.md (UC1–UC7).

## Use cases in scope
| industry partner use case | v3 |
|---|---|
| Vehicle status and telemetry | UC1 live telemetry, UC2 fleet management |
| Remote diagnostics | UC3 (own agent first, then Eclipse OpenSOVD) |
| Remote OTA with rollback | UC4 app update, UC5 OS update with consent, UC6 automatic rollback |
| (Definition of done) workload deployment, resilience, handover | UC4 + Kanto, five failure scenarios, handover docs |
| Companion lock/unlock | **out of scope for now** |
| AI-assisted emergency braking | **out of scope for now** |

## Eclipse projects — where each one runs and when
| Project | Role | Runs on | Needs OS image change? | Stage |
|---|---|---|---|---|
| Eclipse Leda | Vehicle OS, A/B updates | Vehicle | is the image | v3 build (now) |
| Eclipse KUKSA | Vehicle data broker (VSS) | Vehicle container | no | v3 build (now) |
| COVESA VSS | Signal model | Everywhere | no | now |
| Eclipse Velocitas | Vehicle apps (gateway on Velocitas SDK) | Vehicle containers | no (app update) | today, shipped as UC4 |
| Eclipse Kanto | Container runtime on vehicle | Vehicle | in Leda | now |
| Eclipse Mosquitto | Vehicle↔hub MQTT | Vehicle + hub | in image | now |
| Eclipse hawkBit | OTA campaigns, consent (soft updates) | Hub | no | today |
| Eclipse Symphony | Fleet workload orchestration: desired state per vehicle → provider calls the hub → hawkBit rollout (Symphony coordinates, RAUC/Kanto install) | Hub (K3s, already deployed but failing) | no | next |
| Eclipse OpenSOVD | Standard (ISO 17978) diagnostics: SOVD server on the vehicle as a container; hub proxies SOVD requests over the MQTT diag channel | Vehicle container + hub | small diag-agent "sovd" pass-through → shipped in the **3.1 OS update** (UC5) | next |
| Eclipse LMOS | AI agents that read fleet data, faults and history and explain issues (read-only first) | Hub | no | next (needs an LLM API key) |
| Eclipse openDuT | Automated tests of the vehicle software (resilience scenarios) | Hub + test agent on vehicle | no (container) | next |
| Eclipse S-CORE | Evaluation: build examples, run on Leda VM, report fit | Vehicle container | no | evaluation |
| Eclipse Open Vehicle API | Evaluation: vehicle-function abstraction over KUKSA | Vehicle container | no | evaluation |

## Order of work
1. **Now:** user builds the v3 image as prepared (no further layer changes).
2. **Today:** hub on the Jetson (Mosquitto, API, PostgreSQL, hawkBit, Caddy, Tailscale Funnel), Velocitas gateway,
   mobile app, UC1–UC6 end to end.
3. **3.1 OS update** (also the UC5 demo): adds the OpenSOVD pass-through to diag-agent.
4. **Next:** Symphony integration, OpenSOVD container, LMOS agents, openDuT tests, S-CORE and Open Vehicle API evaluations,
   handover documentation.
