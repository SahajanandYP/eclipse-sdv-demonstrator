# Vehicle SOVD server (Eclipse OpenSOVD with real data)
- `sdv-sovd/`: Rust program (OpenSOVD server library). `src/vehicle.rs` is the data: reads the vehicle's local MQTT broker.
- `install-toolchain.sh` (Rust 1.100.0 and Zig under ~/.local, no sudo), `build.sh` (cross-compile to x86-64, result `dist/sdv-sovd`),
  `tests/run-test.sh` (throwaway broker plus fake diagnostics agent, nothing touches a vehicle), `Dockerfile`.
- Image: `docker buildx build --platform linux/amd64 -t localhost:5000/sdv/opensovd:0.2.0 --push -f Dockerfile .` (in this folder).
- On the vehicle: `curl -s http://127.0.0.1:7690/sovd/v1/components/apm-dbw/data/vehicle.speed`. From the hub (staff): diag resource `sovd`.
