#!/usr/bin/env bash
# Copies the vehicle service files into the layer's recipe files directory. Run before every build.
set -euo pipefail
cd "$(dirname "$0")/.."
F=yocto/meta-sdv-kle/recipes-sdv/sdv-platform/files
mkdir -p "$F"
cp vehicle/services/*.py vehicle/services/*.sh vehicle/systemd/*.service vehicle/systemd/*.mount vehicle/udev/*.rules "$F/"
cp vehicle/etc/sdv/sdv.conf vehicle/etc/sdv/apps/*.json "$F/"
echo "Synced $(ls "$F" | wc -l) files into $F"
