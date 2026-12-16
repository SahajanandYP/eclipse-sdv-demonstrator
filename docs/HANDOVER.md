# KLE SDV v3 – Handover and run book

Status as of 26 Nov 2026. Never put secrets (hub/.env, hub/vehicles/*.sdv.conf, ~/sdv-keys) in git or documents.

## Network
The college Wi-Fi blocks Tailscale. Run the Jetson (and the laptop) on a phone hotspot or another open network.
Public hub: https://hub.example.com (Tailscale Funnel). hawkBit UI, tailnet only: https://hub.example.com:8443

## 1. Build disk (Seagate)
```bash
sudo mount -o loop,rw "/media/nvidia/Seagate Expansion Drive/yocto_build_disk.img" /home/user/yocto_build
export LC_ALL=C.UTF-8 LANG=C.UTF-8 && cd /home/user/yocto_build/leda-distro && source poky/oe-init-build-env build
```
Unmount before unplugging: `sudo umount /home/user/yocto_build`.
If a build fails with `du: cannot access ... No such file or directory`, run the same command again (wic race).

## 2. OS releases (RAUC bundles, signed with ~/sdv-keys)
In the build shell:
```bash
# 3.1.0 = good update (UC5), contains all fixes (CRLF, /data mount, RAUC config)
sed -i 's/^SDV_VERSION = .*/SDV_VERSION = "3.1.0"/' conf/local.conf && bitbake sdv-rauc-bundle-full
cp tmp/deploy/images/genericx86-64/$(ls -t tmp/deploy/images/genericx86-64 | grep -m1 'sdv-rauc-bundle-full-genericx86-64-.*raucb$') ~/sdv-releases/sdv-rauc-bundle-full-v3.1.0.raucb

# 3.1.1-broken = health check fails on purpose -> automatic rollback (UC6)
echo 'SDV_FAULT_INJECT = "1"' >> conf/local.conf && sed -i 's/^SDV_VERSION = .*/SDV_VERSION = "3.1.1-broken"/' conf/local.conf && bitbake sdv-rauc-bundle-full
cp tmp/deploy/images/genericx86-64/$(ls -t tmp/deploy/images/genericx86-64 | grep -m1 'sdv-rauc-bundle-full-genericx86-64-.*raucb$') ~/sdv-releases/sdv-rauc-bundle-full-v3.1.1-broken.raucb

# reset
sed -i '/^SDV_FAULT_INJECT/d; s/^SDV_VERSION = .*/SDV_VERSION = "3.0.0"/' conf/local.conf && grep SDV_ conf/local.conf
cd ~/sdv-releases && sha256sum *.vmdk *.raucb > SHA256SUMS
```
Check a bundle: `$BUILDDIR/tmp/sysroots-components/aarch64/rauc-native/usr/bin/rauc info --keyring=$HOME/sdv-keys/ca.cert.pem <bundle>`

## 3. Hub (Jetson, ~/sdv-platform/hub)
```bash
cd ~/sdv-platform/hub
docker compose up -d                 # mosquitto, postgres, api, hawkbit, registry, caddy, symphony, symphony-bridge
./scripts/publish-funnel.sh          # once per boot if Funnel is off (sudo)
./scripts/symphony-setup.sh APM-DBW-01   # Symphony keeps state in memory: rerun after the symphony container restarts
```
Public check (from the Jetson use public DNS): `curl --doh-url https://dns.google/dns-query https://hub.example.com/api/v1/healthz`
Fixes already applied: K3s service `symphony-service-ext` set to ClusterIP (it hijacked ports 8080/8081); SPRING_SECURITY_USER_* removed from compose (it broke hawkBit tenants).

## 4. Vehicle app images (UC4) -> hub registry
```bash
cd ~/sdv-platform/vehicle/apps && ./build-images.sh 1.0.0      # can-sim, can-feeder, vehicle-gateway 1.0.0 + Velocitas gateway 1.1.0
cd ~/sdv-platform/hub && ./scripts/mirror-opensovd.sh 0.1.1     # Eclipse OpenSOVD gateway (registry copy, no build)
curl -s http://127.0.0.1:5000/v2/_catalog
```

## 5. Vehicle (VMware VM, root login)
Provision once (contains credentials – copy from the Jetson, do not share):
```bash
# Jetson: cat ~/sdv-platform/hub/vehicles/APM-DBW-01.sdv.conf     -> paste on the VM into /data/etc/sdv/sdv.conf
mkdir -p /data/etc/sdv && vi /data/etc/sdv/sdv.conf
systemctl restart sdv-uplink sdv-ota-agent sdv-diag-agent sdv-apps
rauc status; df -h /data; systemctl --failed; kanto-cm list
```
The 3.0.0 VM image from before the CRLF fix needs this once: `sed -i 's/\r$//' /usr/lib/sdv/rauc-systemd-boot-backend.sh`

## 6. Demos
- UC5 OS update with consent (from the Jetson, over the internet):
  `cd ~/sdv-platform/hub && ./scripts/release.sh --vid APM-DBW-01 --name leda-os --version 3.1.0 --os ~/sdv-releases/sdv-rauc-bundle-full-v3.1.0.raucb`
  Accept in the app/hub; the VM installs into the other slot and reboots; `rauc status` shows the new slot.
- UC6 rollback: same with `--version 3.1.1-broken --os ~/sdv-releases/sdv-rauc-bundle-full-v3.1.1-broken.raucb` -> health check fails -> back to the previous slot.
- UC4 app update without reboot (Eclipse Velocitas gateway 1.1.0):
  `./scripts/release.sh --vid APM-DBW-01 --name vehicle-gateway --version 1.1.0 --app ../vehicle/releases/vehicle-gateway-1.1.0/vehicle-gateway.json@1.1.0`
  or via Eclipse Symphony (desired state): `./scripts/symphony-deploy.sh APM-DBW-01 vehicle-gateway 1.1.0`
- Eclipse OpenSOVD: `./scripts/symphony-deploy.sh APM-DBW-01 opensovd 0.1.1` (or release.sh --app ../vehicle/releases/opensovd-0.1.1/opensovd.json@0.1.1),
  then hub API diag resource `sovd` with `?path=sovd/v1/components` (SOVD_URL=http://127.0.0.1:7690 is in the vehicle config).
- UC3 diagnostics / UC1 telemetry: hub API and mobile app at https://hub.example.com.

## Eclipse projects – role and status
| Project | Where | Status |
|---|---|---|
| Leda, Kanto, KUKSA databroker, Mosquitto, Paho, COVESA VSS | vehicle OS image | built, booting |
| hawkBit 1.2.1 (arm64 repack) | hub | running, consent OTA + app updates |
| Velocitas | vehicle app `vehicle-gateway` 1.1.0 (vehicle/apps/velocitas) | code done; image built by build-images.sh |
| OpenSOVD | vehicle app (upstream gateway, `--mock` data) + diag-agent pass-through | manifest + mirror script done |
| Symphony 0.49.4 | hub (standalone, memory state) + symphony-bridge -> hawkBit | tested end to end (offer created) |
| Mosquitto | hub + vehicle | running |
| LMOS | – | out of scope for now (needs an LLM API key) |
| openDuT | – | not done; failure scenarios to be run manually (CAN silent, low battery, hub restart, container crash, bad OTA = 3.1.1-broken) |

## Known limits
- Symphony state is in memory; the vehicle id is written into each solution version by symphony-setup.sh (one vehicle per setup run).
- OpenSOVD runs with mock data (no ECU/ODX yet).
- Tailscale is blocked on the college network.

## Fleet console (registry, software catalog, app and OS publishing)
```bash
cd ~/sdv-platform/hub/fleet-console && python3 server.py      # http://127.0.0.1:8890, hub admin login
python3 server.py --demo --port 8891                          # sample data, nothing is sent
```
Listens on this machine only. Editable registry data: `hub/fleet-console/data/registry.json`.
New app version: add `vehicle/releases/<app>-<version>/<app>.json` and push the image. New OS release: copy the signed
bundle to `~/sdv-releases/sdv-rauc-bundle-minimal-v<version>.raucb`.

## Invitation emails
Once: `cd ~/sdv-platform/hub && ./scripts/setup-email.sh` (Gmail needs an app password), then
`docker compose up -d --build api`. In the console, page *Owners*: **Invite owner** or **Email new code**.
Previous files: `~/sdv-platform-before-invites`.

## Vehicle owner accounts (app logins)
Apply the hub change once: `cd ~/sdv-platform/hub && docker compose up -d --build api && docker compose restart caddy`
(previous files: `~/sdv-platform-hub-api-before-owners`). Create owners in the fleet console, page **Owners**.
Owners use the public address and see only their vehicles. Hub accounts (admin, engineer, viewer) are accepted only
on this machine (`127.0.0.1:8003`). Everyone signs in again after the upgrade.
