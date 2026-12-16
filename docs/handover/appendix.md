# Appendix

## A. File map
| Path | Content |
|---|---|
| `vehicle/services/*.py` | Vehicle services: uplink, ota-agent, diag-agent, health-check, apps, can-setup |
| `vehicle/apps/` | can_feeder, can_profile, modbus_client, vehicle_gateway |
| `vehicle/apps/profiles/apm-dbw.json` | CAN/Modbus profile for the drive-by-wire vehicle |
| `vehicle/sovd/sdv-sovd/` | OpenSOVD Rust program; `build.sh`, `install-toolchain.sh`, `tests/` |
| `vehicle/releases/` | Released versions |
| `hub/api/app/` | FastAPI hub; `assistant.py`, `explain.py` |
| `hub/fleet-console/server.py` | Operator console |
| `hub/assistant/` | `VehicleAssistant.kt`, `guide.md`, `run.sh`, `eval/` |
| `hub/symphony/bridge.py` | Symphony bridge |
| `yocto/meta-sdv-kle` | Image layer |
| `docs/` | Contract, CAN profiles, owner app API and update docs, build notes, this handover set |

## B. Versions
Leda (Yocto kirkstone, genericx86-64); KUKSA databroker 0.4.1; hawkBit 1.2.1; Symphony 0.49.4; OpenSOVD 0.2.0; LMOS ARC 0.235.0; langchain4j-ollama 1.24.1; Ollama 0.40.19 with qwen2.5:7b; owner app 1.1.0+4; registry:2.

## C. Network addresses (internal)
| Service | Address |
|---|---|
| Public hub | Tailscale Funnel address (`https://hub.example.com`), paths `/mqtt`, `/DEFAULT/controller`, `/api`, `/ws`, read-only `/v2` |
| Assistant | `172.18.0.1:8087` (Docker network only) |
| Ollama | `127.0.0.1:11434` |
| OpenSOVD (in the vehicle VM) | `127.0.0.1:7690` |

## D. Glossary
| Term | Meaning |
|---|---|
| SDV | Software-defined vehicle |
| OTA | Over-the-air update |
| RAUC | Update tool writing A/B slots |
| hawkBit | Eclipse update server |
| KUKSA | Eclipse vehicle data broker (VSS signals) |
| Kanto | Eclipse container manager for the vehicle |
| Symphony | Eclipse orchestration; desired state for targets |
| SOVD | Service-oriented vehicle diagnostics (ISO 17978) |
| LMOS ARC | Eclipse agent framework used for the assistant |
| Funnel | Tailscale feature that publishes a service to the internet |
| Last Will | MQTT message sent when a client disconnects unexpectedly |
| QoS | MQTT delivery guarantee level |
