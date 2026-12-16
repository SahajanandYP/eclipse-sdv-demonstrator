# Eclipse SDV Edge-to-Cloud Project: Session Summary

This document serves as a complete chronological record of all actions, bug fixes, configurations, and deployments performed on the NVIDIA Jetson Cloud/Build Backend to support the Eclipse Leda QEMU VM.

---

## 1. Project Planning & Documentation
* **Architecture Diagrams:** Authored multiple high-level system diagrams (Architecture, Dataflow, and Eclipse Leda internals) using Mermaid. Iterated on the styling to ensure diagrams were presentation-ready (high contrast, explanatory text outside blocks, 16:9 aspect ratio).
* **PowerPoint Generation:** Wrote a Python script utilizing `python-pptx` to automatically generate a 10-slide `Eclipse_SDV_Project_Presentation.pptx` on the Jetson Desktop, incorporating the system architecture and component details.

## 2. Phase 1: Yocto Build Configuration & Critical Fixes
The initial tests of the Leda VM on the Windows host revealed several blockers. The following critical fixes were applied directly to the Yocto recipes (`meta-leda`):

* **Bug 1: Docker Architecture Mismatch (`exec format error`)**
  * *Issue:* The `velocitas-telemetry` image was compiled natively on the Jetson (ARM64), causing an `exec format error` when Kanto attempted to run it on the x86_64 QEMU VM.
  * *Fix:* Utilized `docker buildx` with `qemu-user-static` to cross-compile the image for `--platform linux/amd64` and pushed it to Docker Hub as `v2`.
* **Bug 2: Kanto Negative Caching**
  * *Issue:* Kanto aggressively caches container start failures.
  * *Fix:* Updated the `telemetry-manifest.bb` Yocto recipe to pull the `v2` tag, forcing Kanto to discard the negative cache.
* **Bug 3: OS Disk Space Exhaustion**
  * *Issue:* The default 3GB disk image lacked sufficient space to download new Docker containers or RAUC bundles.
  * *Fix:* Modified the `qemux86-64-uboot-efi.wks` WIC configuration to expand the mutable `/data` partition to `6144M` (6GB).
* **Bug 4: Kanto Panic Loop (`$HOME` Environment)**
  * *Issue:* Kanto Container Management crashed continuously due to a missing `$HOME` variable.
  * *Fix:* Created a `container-management_%.bbappend` recipe injecting a systemd drop-in (`env.conf`) with `Environment=HOME=/root`. Overcame a Yocto `do_package_qa` error by ensuring the file path was added to `FILES:${PN}`.
* **Bug 5: Physical CAN Passthrough**
  * *Issue:* `feedercan` defaulted to a virtual `vcan0` interface.
  * *Fix:* Modified the `feedercan.json` manifest to set `network_mode: host` and updated the environment variables (`CAN_PORT`, `CAN`, `CAN_IF`) to bind to the physical `can0` interface mapped from the PEAK CAN adapter.

## 3. Phase 2: Telemetry & FeederCAN Runtime Debugging
After flashing the new `.qcow2` image, the user successfully launched the VM but encountered runtime container crashes:

* **Bug 6: FeederCAN Empty File Crash**
  * *Issue:* `feedercan` threw a `FileNotFoundError` (Exit Code 1) because the `Model3CAN.dbc` and `mapping.yml` files injected during the Yocto build were 0-byte dummy files.
  * *Fix:* Updated the Yocto recipe to download the official `Model3CAN.dbc` from Josh Wardell's GitHub and generated a valid `mapping.yml` linking the `DI_vehicleSpeed` CAN signal to the `Vehicle.Speed` VSS node.
* **Bug 7: Kanto Bind Mount Syntax Ignored**
  * *Issue:* Kanto 0.1 ignored the custom bind mounts because they were placed inside the legacy `host_config.mounts` array.
  * *Fix:* Refactored `feedercan.json` to define mounts within a root-level `"mount_points"` array using `"propagation_mode": "rprivate"`.
* **Bug 8: Velocitas Python Asyncio Crash**
  * *Issue:* `velocitas-telemetry:v2` crashed with `RuntimeWarning: coroutine 'VehicleApp.run' was never awaited`.
  * *Fix:* Patched `app.py` to wrap the entry point in `asyncio.run(app.run())`. Built and pushed a new `v3` AMD64 image, and updated the Yocto recipe to pull `v3`.

*Following these fixes, a second Yocto `kas build` was triggered, successfully generating a new `v3` RAUC bundle (.raucb) payload.*

## 4. Phase 3: HawkBit OTA (Over-The-Air) Deployment
To achieve the "Holy Grail" of SDV architecture, the focus shifted from manually flashing QEMU images to performing live A/B partition OTA updates via the Self-Update Agent (`sua`).

* **Network Troubleshooting:** Identified that the Jetson's IP address had changed from `192.0.2.107` to `192.0.2.224` (likely due to a corporate Wi-Fi transition), which resolved unreachable HTTP server issues.
* **Manual RAUC Testing:** Hosted the compiled Yocto `.raucb` payload via a Python HTTP server, allowing the user to manually trigger `rauc install <url>` from the Leda VM to prove A/B partition swapping works.
* **HawkBit Server Deployment:** Authored Kubernetes manifests to deploy the official `hawkbit-update-server` to the Jetson's local K3s cluster. 
* **HawkBit UI Resolution:** Discovered that the Eclipse team stripped the graphical dashboard from the main server image in 2023. Authored a second Kubernetes deployment to spin up `hawkbit-simple-ui`.
* **Port Binding Bug:** The UI deployment initially failed to load because the pod internally listened on port `8088` instead of `8080`. Updated the Kubernetes Service and Deployment to target `8088`, finally exposing the enterprise Fleet Management dashboard at `http://192.0.2.224:30081`.

## Conclusion & Next Steps
The Build & Cloud infrastructure is entirely stable. The Yocto pipeline correctly cross-compiles applications, and the HawkBit fleet manager is successfully hosted on the Jetson K3s cluster. 

**For Tomorrow's Session:**
1. Log into the HawkBit UI on the Windows laptop.
2. Update the `sua.json` manifest on the Leda VM to point to the Jetson's IP.
3. Upload the `v3` RAUC bundle to HawkBit and perform a live, automated OTA rollout to the vehicle!
4. Verify that the PEAK CAN physical steering wheel data successfully streams through Databroker to the Velocitas Telemetry App.
