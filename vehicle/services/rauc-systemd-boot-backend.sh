#!/bin/sh
# RAUC custom bootloader backend for systemd-boot with SAFE TRIAL BOOTS.
#
# Slots:  A -> loader entry boot.conf (root_a)      B -> loader entry boot-b.conf (root_b)
#
#   set-primary X   if X is the permanent default: cancel any pending trial.
#                   otherwise: ONE-SHOT boot into X on the next reboot only (EFI variable LoaderEntryOneShot).
#   set-state X good|bad   recorded in /data/rauc/sdv-slot-state; "good" for the booted slot X
#                   makes X the permanent default in loader.conf (the update is confirmed).
#   get-primary     pending one-shot entry if set, else the loader.conf default.
#   get-state X     good|bad from the state file (default good).
#
# Result: an update only becomes permanent after sdv-health-check marks it good. If the trial boot
# fails, hangs or is unhealthy, the next reset goes back to the previous slot.
set -eu

STATE=${SDV_SLOT_STATE:-/data/rauc/sdv-slot-state}
EFIVAR=${SDV_EFIVAR:-/sys/firmware/efi/efivars/LoaderEntryOneShot-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f}
MNT=${SDV_ESP:-/run/sdv-esp}
CMDLINE=${SDV_CMDLINE:-/proc/cmdline}

entry_of() { case "$1" in A) echo boot.conf ;; B) echo boot-b.conf ;; *) echo "unknown slot $1" >&2; exit 1 ;; esac; }
slot_of() { case "$1" in boot|boot.conf) echo A ;; boot-b|boot-b.conf) echo B ;; *) echo "" ;; esac; }

esp() {
    # Use /boot only if the EFI partition is really mounted there; the root filesystem also has a
    # /boot/loader/loader.conf (from systemd-bootconf) that the firmware never reads.
    if [ -z "${SDV_ESP:-}" ] && grep -qE '^[^ ]+ /boot (vfat|msdos) ' /proc/mounts && [ -f /boot/loader/loader.conf ]; then
        echo /boot; return
    fi
    if [ ! -f "$MNT/loader/loader.conf" ]; then
        mkdir -p "$MNT"
        dev=/dev/disk/by-label/BOOT; [ -e "$dev" ] || dev=/dev/sda1
        mount "$dev" "$MNT"
    fi
    echo "$MNT"
}

default_slot() {
    d=$(sed -n 's/^default[[:space:]]\+//p' "$(esp)/loader/loader.conf" | head -n1)
    slot_of "$d"
}

efivars_mount() {   # this image does not mount efivarfs by itself
    [ -z "${SDV_EFIVAR:-}" ] || return 0
    dir=${EFIVAR%/*}
    grep -q " $dir efivarfs " /proc/mounts || mount -t efivarfs efivarfs "$dir"
}

oneshot_get() {   # EFI variable: 4 attribute bytes + UTF-16LE string
    efivars_mount
    [ -f "$EFIVAR" ] || return 0
    tail -c +5 "$EFIVAR" | tr -d '\000'
}

oneshot_set() {   # $1 = entry name, or empty to clear
    efivars_mount
    if [ -z "${SDV_EFIVAR:-}" ] && command -v bootctl >/dev/null 2>&1 && bootctl set-oneshot "${1:-}" >/dev/null 2>&1; then
        [ -n "${1:-}" ] || rm -f "$EFIVAR" 2>/dev/null || true
        return 0
    fi
    [ -e "$EFIVAR" ] && chattr -i "$EFIVAR" 2>/dev/null || true
    if [ -z "${1:-}" ]; then rm -f "$EFIVAR"; return 0; fi
    # efivarfs takes attributes + data in ONE write() call, so assemble the value in a file first.
    tmp=$(mktemp)
    { printf '\007\000\000\000'; printf '%s' "$1" | sed 's/./&\n/g' | while IFS= read -r c; do
        [ -z "$c" ] || printf '%s\000' "$c"; done; printf '\000\000'; } > "$tmp"
    rc=0; dd if="$tmp" of="$EFIVAR" bs=4096 2>/dev/null || rc=1
    rm -f "$tmp"
    return $rc
}

set_default() {
    conf="$(esp)/loader/loader.conf"
    entry=$(entry_of "$1"); entry=${entry%.conf}
    sed -i "s/^default[[:space:]].*/default $entry/" "$conf"
    sync
}

state_get() { [ -f "$STATE" ] && sed -n "s/^$1=//p" "$STATE" | tail -n1 || true; }
state_set() {
    mkdir -p "$(dirname "$STATE")"
    { [ -f "$STATE" ] && grep -v "^$1=" "$STATE" || true; echo "$1=$2"; } > "$STATE.tmp"
    mv "$STATE.tmp" "$STATE"; sync
}

booted_slot() { sed -n 's/.*rauc\.slot=\([AB]\).*/\1/p' "$CMDLINE"; }

case "${1:-}" in
    get-primary)
        os=$(slot_of "$(oneshot_get)")
        if [ -n "$os" ]; then echo "$os"; else default_slot; fi ;;
    set-primary)
        if [ "$2" = "$(default_slot)" ]; then oneshot_set ""; else oneshot_set "$(entry_of "$2")"; fi ;;
    get-state)
        s=$(state_get "$2"); echo "${s:-good}" ;;
    set-state)
        state_set "$2" "$3"
        if [ "$3" = good ] && [ "$2" = "$(booted_slot)" ] && [ "$2" != "$(default_slot)" ]; then
            set_default "$2"; oneshot_set ""
        fi ;;
    get-current)
        booted_slot ;;
    *)
        echo "usage: $0 get-primary|set-primary <A|B>|get-state <A|B>|set-state <A|B> <good|bad>|get-current" >&2
        exit 1 ;;
esac
