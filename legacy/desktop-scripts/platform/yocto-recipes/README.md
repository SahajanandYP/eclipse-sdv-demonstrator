# Eclipse Leda Yocto Recipe Overlays & Fixes

When rebuilding with `kas build kas/leda-genericx86-64.yaml`, the following recipes incorporate these fixes:
1. `systemd_%.bbappend`: Installs `80-wired.network` to `/etc/systemd/network/`
2. `rauc_%.bbappend`: Configures `bootloader=efi` in `/etc/rauc/system.conf`
3. `sdv-core-containers.bbappend`: Installs `Model3CAN.dbc`, `mapping.yml`, `databroker.json`, `feedercan.json`, and `telemetry.json` (:v4) into `/data/var/containers/manifests/`
4. `kanto-auto-deployer_%.bbappend`: Creates `/data/var/lib/kanto-auto-deployer/KAD.enabled`
