#!/bin/bash
set -e
export LC_ALL=C.UTF-8
export LANG=C.UTF-8
export MACHINE=genericx86-64

cd /home/user/yocto_build/leda-distro
source poky/oe-init-build-env build

echo "=========================================================="
echo "  🚀 STARTING YOCTO BITBAKE RAUC BUNDLE BUILD (v3.0)"
echo "  Target Architecture: genericx86-64"
echo "  Target Bundle      : sdv-rauc-bundle-minimal"
echo "=========================================================="

bitbake sdv-rauc-bundle-minimal

echo "=========================================================="
echo "  ✔ BITBAKE BUILD COMPLETE!"
echo "=========================================================="
ls -lh tmp/deploy/images/genericx86-64/*.raucb
