# 10. OpenSOVD

## 10.1 What SOVD is
SOVD (Service-Oriented Vehicle Diagnostics, ISO 17978) is the successor to classical diagnostic protocols: a **web (REST/JSON) interface** through which a
tester, a cloud service or an app reads a vehicle's components and data. **Eclipse OpenSOVD** provides a server library and gateway in Rust.
Here it gives the vehicle a standard diagnostic interface in addition to the project's own diagnostics agent.

## 10.2 What runs
The upstream gateway image only serves **mock** data and has no configuration for real data (its options cover listening, authentication, TLS, CORS and mDNS announcement).
Real data needs a program that supplies the data resources, so `vehicle/sovd/sdv-sovd` is a small Rust program on the OpenSOVD server library with the same command-line options.
It is packaged into the OpenSOVD image (release **0.2.0**) and runs as a Kanto container; it listens on `127.0.0.1:7690` inside the vehicle VM.

| Component | Data items (SOVD data resources) |
|---|---|
| `apm-dbw` (the drive-by-wire vehicle) | `vehicle.id`, `vehicle.speed` (km/h), `vehicle.battery` (%), `vehicle.gear`, `vehicle.steering_angle`, `vehicle.brake_applied`, `vehicle.parking_brake`, `vehicle.data_source`, `faults.active` |
| `vehicle-computer` (the Leda computer) | `os.version`, `apps.versions`, `containers.state`, `services.state`, `system.uptime_s`, `system.storage_free_percent`, `updates.state`, `updates.blocked_reason` |

Paths: `/sovd/version-info`, `/sovd/v1/components`, `/sovd/v1/components/{component}/data`, `/sovd/v1/components/{component}/data/{item}`.
Values answer as `{"id": "...", "data": {"value": ...}}`.

## 10.3 How the data gets in
The server connects to the vehicle's **local** Mosquitto and:
- subscribes to `summary`, `live`, `local/can` and `ota/state` for the current signals; and
- asks the diagnostics agent (`diag/req`, `diag/res`) for faults, components and system data, caching the answers for a few seconds.
It is **read only**: it never publishes vehicle data and cannot write to anything. If the diagnostics agent does not answer in time, the fault and version items
return an **error**, never an empty list (an empty fault list would wrongly say "no faults").
From the hub, staff can read it through the `sovd` diagnostic resource (`GET /vehicles/{id}/diag/sovd?path=sovd/v1/components/...`).

## 10.4 Status and limits
| Item | State |
|---|---|
| Live signals and update state | **Verified** on the vehicle through the hub: values match the cockpit and hub |
| Faults, versions, container states, storage | Return errors or null on the real vehicle today: the VM answers diagnostic requests slowly (the container listing can take several seconds) and the server waits 3 s. A fix is designed (a background refresh with longer waits and cached answers) and not built |
| Faults and operations routes | Not documented upstream; faults are exposed as a data item |
| Authentication, TLS, mDNS | Not enabled (loopback only); available as server options |
| Build | Rust 1.100.0 and Zig as the cross C compiler on the arm64 Jetson (`vehicle/sovd/install-toolchain.sh`, `build.sh`); tests in `vehicle/sovd/tests/run-test.sh` use a throwaway broker and a fake diagnostics agent (23 checks) |
