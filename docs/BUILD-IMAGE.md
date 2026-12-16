# Building the KLE SDV Leda image v3 on the Jetson

The build reuses the existing Yocto tree and its sstate cache on the Seagate drive
(`yocto_build_disk.img`, Yocto kirkstone, MACHINE genericx86-64). Only what changed is rebuilt.

## 0. Copy this repository to the Jetson (from the laptop, PowerShell)

```powershell
scp -r C:\Users\user\Desktop\sdv\sdv-platform user@192.0.2.251:~/
```

## 1. Mount the build disk where it was built (Jetson, needs sudo)

The cache only matches if the tree sits at the original path `/home/user/yocto_build/leda-distro`.
Mounting read-write replays the ext4 journal; that is normal.

```bash
sudo mkdir -p /home/user/yocto_build
sudo mount -o loop "/media/nvidia/Seagate Expansion Drive/yocto_build_disk.img" /home/user/yocto_build
cd /home/user/yocto_build/leda-distro
```

Back up the team's uncommitted meta-leda changes first (small, quick):

```bash
git -C meta-leda diff > ~/meta-leda-team-changes.patch
git -C meta-leda status --porcelain | awk '$1=="??"{print $2}' | tar -C meta-leda -czf ~/meta-leda-team-untracked.tgz -T -
```

## 2. Add the layer

```bash
cp -r ~/sdv-platform/yocto/meta-sdv-kle .
(cd ~/sdv-platform && ./yocto/sync-layer.sh) && cp -r ~/sdv-platform/yocto/meta-sdv-kle/recipes-sdv/sdv-platform/files meta-sdv-kle/recipes-sdv/sdv-platform/
source poky/oe-init-build-env build
bitbake-layers add-layer ../meta-sdv-kle
```

## 3. Project signing keys (replace the public Leda example keys)

The current images trust `examples/example-ca`, whose private key is public on GitHub: anyone could sign
a bundle that these vehicles would install. v3 uses our own CA. Keys stay on the Jetson, never in git.

```bash
mkdir -p ~/sdv-keys && cd ~/sdv-keys
openssl req -x509 -newkey rsa:4096 -nodes -keyout ca.key.pem -out ca.cert.pem -days 3650 -subj "/O=KLE SDV/CN=KLE SDV Root CA"
openssl req -newkey rsa:4096 -nodes -keyout signing.key.pem -out signing.csr.pem -subj "/O=KLE SDV/CN=KLE SDV Release Signing"
openssl x509 -req -in signing.csr.pem -CA ca.cert.pem -CAkey ca.key.pem -CAcreateserial -out signing.cert.pem -days 1825
chmod 600 *.key.pem
cd - >/dev/null
```

## 4. local.conf additions (append to build/conf/local.conf)

```
# ---- KLE SDV v3 ----
SDV_VERSION = "3.0.0"
RAUC_KEYRING_URI = "file:///home/user/sdv-keys/ca.cert.pem"
RAUC_KEYRING_FILE = "/home/user/sdv-keys/ca.cert.pem"
RAUC_KEY_FILE = "/home/user/sdv-keys/signing.key.pem"
RAUC_CERT_FILE = "/home/user/sdv-keys/signing.cert.pem"
# No empty root password: set a real one (hash generated below)
IMAGE_FEATURES:remove = "empty-root-password allow-empty-password"
INHERIT += "extrausers"
EXTRA_USERS_PARAMS = "usermod -p '<ESCAPED_HASH>' root;"
```

Generate the root password hash and insert it with `$` escaped for BitBake:

```bash
HASH=$(openssl passwd -6)          # type the root password you want for the VM
sed -i "s|<ESCAPED_HASH>|$(printf '%s' "$HASH" | sed 's/\$/\\\\$/g')|" conf/local.conf
```

## 5. Build

```bash
bitbake sdv-image-all            # VMware disk: tmp/deploy/images/genericx86-64/sdv-image-all-*.wic.vmdk
bitbake sdv-rauc-bundle-full     # v3.0.0 bundle (not needed for the demo, but confirms bundle signing)
```

Then the OTA demo releases (each takes minutes thanks to the cache):

```bash
sed -i 's/^SDV_VERSION = .*/SDV_VERSION = "3.1.0"/' conf/local.conf && bitbake sdv-rauc-bundle-full
echo 'SDV_FAULT_INJECT = "1"' >> conf/local.conf
sed -i 's/^SDV_VERSION = .*/SDV_VERSION = "3.1.1-broken"/' conf/local.conf && bitbake sdv-rauc-bundle-full
sed -i '/^SDV_FAULT_INJECT/d; s/^SDV_VERSION = .*/SDV_VERSION = "3.0.0"/' conf/local.conf
```

Copy outputs off the build disk:

```bash
mkdir -p ~/sdv-releases && cp tmp/deploy/images/genericx86-64/sdv-image-all-genericx86-64.wic.vmdk \
   tmp/deploy/images/genericx86-64/sdv-rauc-bundle-full-genericx86-64*.raucb ~/sdv-releases/
```

## What the layer changes

| Change | Why |
|---|---|
| `sdv-platform` package: uplink, OTA agent, diagnostics, health check, CAN setup, app manager | Internet-only fleet link, consent-based OTA via hawkBit, remote diagnostics |
| RAUC `system.conf`: `bootloader=custom` + systemd-boot trial-boot backend, new `compatible` | v2 used `bootloader=noop`, so updates never switched slots; trial boots give automatic rollback |
| Loader entries carry `rauc.slot=A/B` | RAUC reliably knows the booted slot |
| Removes prototype services (apm-feeder stub, auto_ota_agent, cockpit stub, vcan-fallback, telemetry container) | Dead tunnel URL, forced install-and-reboot loop, placeholders |
| Own signing CA; root password required | Public example key and empty root password are not acceptable for a shared demo |
| `SDV_VERSION`, `SDV_FAULT_INJECT` | Version shown in hawkBit/app; a deliberately broken release to demonstrate rollback |
