#!/bin/sh
# Brings up vehicle CAN interfaces.
#   sdv-can-setup.sh            -> create vcan0 (simulator) and configure the real interface if present
#   sdv-can-setup.sh <iface>    -> configure one real interface (called by udev when the PCAN-USB is plugged in)
# The real interface is LISTEN-ONLY: this platform must never transmit on a vehicle bus it does not own.
set -u
CONF=/data/etc/sdv/sdv.conf; [ -f "$CONF" ] || CONF=/etc/sdv/sdv.conf
CAN_REAL=can0; CAN_SIM=vcan0; CAN_BITRATE=500000; CAN_LISTEN_ONLY=on
# shellcheck disable=SC1090
[ -f "$CONF" ] && . "$CONF"

setup_real() {
  ip link set "$1" down 2>/dev/null
  ip link set "$1" type can bitrate "$CAN_BITRATE" listen-only "$CAN_LISTEN_ONLY" restart-ms 1000 \
    && ip link set "$1" up && echo "configured $1 at $CAN_BITRATE bit/s (listen-only $CAN_LISTEN_ONLY)"
}

if [ $# -ge 1 ]; then setup_real "$1"; exit 0; fi
modprobe vcan 2>/dev/null
ip link show "$CAN_SIM" >/dev/null 2>&1 || ip link add dev "$CAN_SIM" type vcan
ip link set "$CAN_SIM" up && echo "$CAN_SIM up"
for i in /sys/class/net/can*; do [ -e "$i" ] && setup_real "$(basename "$i")"; done
exit 0
