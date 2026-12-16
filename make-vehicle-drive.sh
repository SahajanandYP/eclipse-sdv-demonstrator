#!/usr/bin/env bash
# Builds the latest KLE SDV vehicle image and puts it on the external hard disk for the vehicle computer.
#   ~/sdv-platform/make-vehicle-drive.sh            (version 3.2.0)
#   ~/sdv-platform/make-vehicle-drive.sh 3.2.1
# Needs the build disk mounted at /home/user/yocto_build. Contains no secrets.
set -eo pipefail
VERSION="${1:-3.2.0}"
LEDA=/home/user/yocto_build/leda-distro
DRIVE="/media/nvidia/Seagate Expansion Drive"
OUT="$DRIVE/SDV-Vehicle-1"
D=$LEDA/build/tmp/deploy/images/genericx86-64
fail() { echo "ERROR: $*" >&2; exit 1; }
[ -f "$LEDA/build/conf/local.conf" ] || fail "build disk not mounted (see sudo mount command)"
[ -d "$DRIVE" ] || fail "hard disk not found at $DRIVE"

echo "== 0/4 build the updated app containers (needs internet and the hub registry)"
APPS="$HOME/sdv-platform/vehicle/apps"
cp "$HOME/sdv-platform/vehicle/services/sdvcommon.py" "$APPS/"
for spec in can_feeder:sdv-can-feeder:1.0.1 can_sim:sdv-can-sim:1.0.1; do
    IFS=: read -r app name ver <<< "$spec"
    docker buildx build --platform linux/amd64 --build-arg APP="$app" -t "localhost:5000/sdv/$name:$ver" --push "$APPS"
done
rm -f "$APPS/sdvcommon.py"
docker buildx build --platform linux/amd64 -t localhost:5000/sdv/sdv-cockpit:1.0.4 --push "$APPS/cockpit"
for ref in sdv-can-feeder:1.0.1 sdv-can-sim:1.0.1 sdv-cockpit:1.0.4 sdv-vehicle-gateway:1.1.0 opensovd:0.1.1; do
    curl -fsS "http://127.0.0.1:5000/v2/sdv/${ref%:*}/tags/list" | grep -qF "\"${ref#*:}\"" || fail "app image $ref is not in the hub registry"
done

echo "== 1/4 sync layer"
rsync -a --exclude=__pycache__ "$HOME/sdv-platform/yocto/meta-sdv-kle/" "$LEDA/meta-sdv-kle/"

echo "== 2/4 build $VERSION (full disk image + minimal update bundle)"
export LC_ALL=C.UTF-8 LANG=C.UTF-8
cd "$LEDA"
set +e; source poky/oe-init-build-env build >/dev/null; set -e
restore() { sed -i 's/^SDV_VERSION = .*/SDV_VERSION = "3.0.0"/' "$LEDA/build/conf/local.conf"; }
trap restore EXIT
sed -i "/^SDV_FAULT_INJECT/d; s/^SDV_VERSION = .*/SDV_VERSION = \"$VERSION\"/" conf/local.conf
# a second attempt covers the known "du: cannot access" race while images are assembled
bitbake sdv-image-all sdv-rauc-bundle-minimal || bitbake sdv-image-all sdv-rauc-bundle-minimal

echo "== 3/4 check the image contents"
for img in full minimal; do
    F=$D/sdv-image-$img-genericx86-64.ext4
    has() { local c; c=$(debugfs -R "cat $1" "$F" 2>/dev/null); [[ "$c" == *"$2"* ]] || fail "$img image: $3 missing"; }
    has /etc/sdv-release "VERSION=\"$VERSION\"" "version $VERSION"
    has /usr/lib/sdv/rauc-systemd-boot-backend.sh efivars_mount "boot-switch fix"
    has /usr/lib/sdv/sdv_ota_agent.py FETCH_ATTEMPTS "resumable download"
    has /usr/lib/sdv/sdvcommon.py '"--e"' "container fix"
    has /usr/bin/kanto-cleanup-snapshots "delete nothing" "safe snapshot cleanup"
    has /usr/lib/sdv/sdvcommon.py kanto_remove_all "duplicate container fix"
    has /usr/lib/sdv/sdv_apps.py "not ready yet" "wait for container management"
    has /usr/lib/sdv/sdv_health_check.py "must not cause a rollback" "health check fix"
    has /etc/sdv/apps/can-feeder.json "sdv-can-feeder:1.0.1" "new CAN feeder"
    has /etc/sdv/apps/cockpit.json "sdv-cockpit:1.0.4" "cockpit"
    has /etc/rauc/system.conf "bootloader=custom" "RAUC configuration"
    has /lib/systemd/system/data.mount "/dev/disk/by-label/data" "data partition mount"
    has "/lib/modules/5.15.150-yocto-standard/modules.dep" "peak_usb" "PEAK USB CAN driver"
    echo "  $img image: all fixes present"
done
SIZE=$(stat -Lc %s "$D/sdv-image-minimal-genericx86-64.ext4")
echo "  minimal image $SIZE bytes"

echo "== 4/4 copy to the hard disk"
mkdir -p "$OUT"
VMDK=$(ls -t "$D"/sdv-image-all-genericx86-64-*.rootfs.wic.vmdk | head -1)
BUNDLE=$(ls -t "$D"/sdv-rauc-bundle-minimal-genericx86-64-*.raucb | head -1)
cp "$VMDK" "$OUT/sdv-vehicle1-v$VERSION.vmdk"
cp "$BUNDLE" "$OUT/sdv-rauc-bundle-minimal-v$VERSION.raucb"
cp "$BUNDLE" "$HOME/sdv-releases/sdv-rauc-bundle-minimal-v$VERSION.raucb"
cp "$HOME/sdv-platform/docs/VEHICLE-1-SETUP.md" "$OUT/"
HEAD=$(mktemp)
qemu-img dd -O raw bs=1M count=40 if="$VMDK" of="$HEAD"
# read the GPT directly: sfdisk refuses a disk image that is only partly extracted
python3 - "$HEAD" <<'PY' || fail "root_a or root_b is not 1.5 GiB"
import struct, sys
d = open(sys.argv[1], "rb").read()
lba, n, size = struct.unpack_from("<QII", d, 512 + 72)
parts = {}
for i in range(n):
    e = d[lba * 512 + i * size: lba * 512 + (i + 1) * size]
    if e[:16] != bytes(16):
        first, last = struct.unpack_from("<QQ", e, 32)
        parts[e[56:128].decode("utf-16le").rstrip("\0")] = last - first + 1
sys.exit(0 if parts.get("root_a") == parts.get("root_b") == 3145728 else 1)
PY
for s in a b; do strings "$HEAD" | grep -qF "root=PARTLABEL=root_$s rootwait rw rauc.slot=${s^^}" || fail "boot entry for slot ${s^^} missing"; done
rm -f "$HEAD"
echo "  disk: both slots 1.5 GiB, both boot entries present"
(cd "$OUT" && sha256sum *.vmdk *.raucb > SHA256SUMS && sha256sum -c SHA256SUMS)
sync
ls -la "$OUT"
echo "DONE. Files are in: $OUT"
