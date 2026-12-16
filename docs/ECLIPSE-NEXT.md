# Next Eclipse projects: Symphony, OpenSOVD, Open Vehicle API, LMOS

Decided 1 Dec 2026: use all four (this reverses the earlier exclusion of LMOS). Findings below come from the project
pages on 1 Dec; "not checked" means exactly that.

## 1. Eclipse Symphony – done in the fleet console, one step to apply
- Console page **Desired state**: declare "vehicle X runs app Y version Z"; shows declared, reported and state;
  "Send again" after a Symphony restart (it keeps state in memory). Each vehicle now has its own solution.
- `hub/symphony/bridge.py`: never cancels a pending update (including OS), does not repeat a version already
  installed or declined. Apply: `cd ~/sdv-platform/hub && docker compose restart symphony-bridge`.
- Tested: bridge rules, create/remove against the real Symphony with a fake vehicle id, console page in demo mode.
  Not yet tested: a real declaration for APM-DBW-01.
- `scripts/symphony-setup.sh` / `symphony-deploy.sh` are replaced by the page (the old setup script supports only
  one vehicle correctly).

## 2. Eclipse OpenSOVD: real vehicle data (built, tested, not yet on the vehicle)
- The upstream gateway only has mock data and no configuration for real data, so `vehicle/sovd/sdv-sovd` is a small Rust
  program on the OpenSOVD server library (same command line options) that serves the vehicle's real data as two SOVD
  components: `apm-dbw` (speed, battery, gear, steering, brake, parking brake, data source, active faults) and
  `vehicle-computer` (platform version, app versions, container and service states, uptime, storage, update state).
- Read only: it listens to the vehicle's local MQTT broker and asks the diagnostics agent; it cannot change the vehicle.
  If the diagnostics agent does not answer, faults return an error, never an empty list. Binds to 127.0.0.1 in the VM.
- Build (arm64 Jetson to x86-64, Zig as the cross compiler): `vehicle/sovd/install-toolchain.sh` once, then `vehicle/sovd/build.sh`;
  test without a vehicle: `vehicle/sovd/tests/run-test.sh`; image: see vehicle/sovd/Dockerfile; release manifest
  `vehicle/releases/opensovd-0.2.0`. Faults and operations REST routes are not documented upstream, so faults are exposed as a data item.

## 3. Eclipse Open Vehicle API – evaluation example
- C++ framework, CMake >= 3.20, GCC 14.2, Windows and Linux; no Docker image or release found; README calls the
  project "pre-investigation status". CAN/DBC, MQTT or gRPC input not confirmed (the initial contribution lists a
  DBC parser).
- Vehicle toolchain is older (kirkstone), so build in an x86-64 container, preferably on the laptop.
- Proposed: build the framework, run its smallest example, then try one service that exposes speed and gear taken
  from KUKSA. If integration is not practical, deliver an evaluation report.

## 4. Eclipse LMOS – read-only assistant on the hub
- ARC agent framework; model backends include Ollama and OpenAI-compatible services. Installed with JBang (brings
  Java). No container image found.
- Proposed: one agent that answers "why is my vehicle faulty?" using read-only hub calls (state, faults, events).
  It must not publish updates or control anything. With an owner login it sees only that owner's vehicle.
- Needs a decision: local model (Ollama on the Jetson; several GB of disk, only 5.7 GB free on the system disk) or a
  cloud model (API key, vehicle data leaves the hub).

## Order
Symphony (apply) → LMOS → OpenSOVD → Open Vehicle API.
