# PHASE B: Architecture Component Verification

Before preparing the Jetson build environment, we must verify the exact nature and integration boundaries of every component in the architecture. 

---

## 1. Eclipse Leda
1. **What is it?** A Yocto-based Linux distribution providing the foundational OS for SDVs.
2. **Where does it run?** Target Machine (e.g., QEMU or Physical Edge hardware).
3. **What does it provide?** Linux kernel, network stack, container runtime (containerd), Kanto, Kuksa, and SDV APIs.
4. **What does it depend on?** Target-specific BSPs (Board Support Packages) and Yocto meta-layers.
5. **What talks to it?** Symphony Agent (via Cloud), Developers (via SSH).
6. **What does it talk to?** Physical hardware layers, network.
7. **How is it installed?** Flashed to storage (SD Card, USB, eMMC) as a `.wic` or `.img` file.
8. **How is it configured?** Pre-configured via Yocto recipes (`meta-leda`); runtime config via `/etc/`.
9. **How is it started?** Standard Linux boot sequence (systemd).
10. **How do we verify it is working?** SSH into the system; check `systemctl status`.
11. **Is it provided/integrated by Leda?** N/A (It *is* Leda).
12. **Separately build/deploy?** Yes, built via `kas` on the Jetson.
13. **Exact version:** `v0.1.0` / Latest `main` [VERIFY during clone].

---

## 2. Eclipse Kanto (Container Management)
1. **What is it?** A lightweight container orchestration framework for the edge.
2. **Where does it run?** Target Machine (Inside Leda).
3. **What does it provide?** Container lifecycle management (start/stop/update) via JSON manifests.
4. **What does it depend on?** `containerd` (the actual low-level runtime).
5. **What talks to it?** Symphony Agent (to trigger OTAs).
6. **What does it talk to?** `containerd` API.
7. **How is it installed?** Baked into the Leda Yocto image.
8. **How is it configured?** JSON manifest files in `/var/containers/manifests/`.
9. **How is it started?** Automatically via `systemd` on Leda boot (`kanto-cm.service`).
10. **How do we verify it is working?** Run `kanto-cm get` on Leda to list containers.
11. **Is it provided/integrated by Leda?** Yes, natively integrated.
12. **Separately build/deploy?** No.
13. **Exact version:** Provided by `meta-leda` recipes.

---

## 3. Eclipse Kuksa (Databroker)
1. **What is it?** High-performance vehicle data broker.
2. **Where does it run?** Target Machine (Inside Leda as a Kanto container).
3. **What does it provide?** A centralized gRPC registry of COVESA VSS signals.
4. **What does it depend on?** VSS model JSON.
5. **What talks to it?** CAN Feeders (writing data), Velocitas Apps (reading/subscribing).
6. **What does it talk to?** N/A (It acts as a server).
7. **How is it installed?** Baked into the Leda Yocto image as a pre-loaded container.
8. **How is it configured?** Environment variables and mounted VSS tree files.
9. **How is it started?** Managed by Kanto via `databroker.json` manifest.
10. **How do we verify it is working?** Connect via `kuksa-client` on port 55555.
11. **Is it provided/integrated by Leda?** Yes.
12. **Separately build/deploy?** No, but we will deploy `kuksa.val.feeders` separately.
13. **Exact version:** Provided by `meta-leda` recipes (typically 0.4.x).

---

## 4. Eclipse Velocitas (App SDK)
1. **What is it?** A development framework/SDK for building SDV applications.
2. **Where does it run?** SDK runs on Jetson (Build); App runs on Leda (Run).
3. **What does it provide?** Python/C++ vehicle model generators and MQTT/gRPC wrappers.
4. **What does it depend on?** Python 3, Velocitas CLI.
5. **What talks to it?** Cloud Backend (via MQTT commands).
6. **What does it talk to?** Kuksa Databroker (via gRPC), Cloud Backend (via MQTT).
7. **How is it installed?** CLI downloaded to Jetson; SDK pulled via `velocitas init`.
8. **How is it configured?** `appManifest.json` and Python code.
9. **How is it started?** Compiled to OCI container -> Kanto runs the container.
10. **How do we verify it is working?** Check Kanto container logs for successful Kuksa gRPC connection.
11. **Is it provided/integrated by Leda?** No. Leda provides the runtime; we provide the app.
12. **Separately build/deploy?** Yes, built on Jetson, pushed to registry, pulled by Leda.
13. **Exact version:** Latest `velocitas-linux-arm64` CLI release.

---

## 5. Eclipse Symphony (Cloud Orchestration)
1. **What is it?** Cloud-native edge orchestrator for OTA deployments.
2. **Where does it run?** Jetson (Control Plane in K3s) & Leda (Symphony Agent).
3. **What does it provide?** CRD-based deployment of containers to target vehicles.
4. **What does it depend on?** Kubernetes (K3s), Helm.
5. **What talks to it?** Developers (via `kubectl`), Cloud Backend (API).
6. **What does it talk to?** Symphony Agent on the Leda edge.
7. **How is it installed?** Helm charts deployed to K3s on Jetson.
8. **How is it configured?** Kubernetes Custom Resources (`Target`, `Solution`, `Instance`).
9. **How is it started?** Kubernetes manages the pod lifecycle.
10. **How do we verify it is working?** `kubectl get pods -n symphony` and API responses.
11. **Is it provided/integrated by Leda?** Only the *Agent* is on Leda. The Control Plane is separate.
12. **Separately build/deploy?** Yes, deployed on Jetson K3s.
13. **Exact version:** Latest Helm chart from `eclipse-symphony/symphony` [VERIFY during clone].
