#!/bin/sh
# Containerd snapshots live on /data (shared by both OS slots) but Kanto's container list lives on each slot.
# After an OS update the new slot finds the old slot's snapshot and cannot create the container.
# Remove such a leftover ONLY when this system has no container of that name (never on a normal reboot).
command -v ctr >/dev/null 2>&1 || exit 0
list=$(kanto-cm list 2>/dev/null) || exit 0   # container list unknown: delete nothing
names=$(printf '%s\n' "$list" | awk -F'|' 'NF>2 { for (i = 1; i <= 2; i++) { n = $i; gsub(/[ \t]/, "", n); print n } }')   # IDs and names
for snap in $(ctr -n kanto-cm snapshots ls 2>/dev/null | awk 'NR>1 { print $1 }' | grep -- '-snapshot$'); do
    name=${snap%-snapshot}
    printf '%s\n' "$names" | grep -qxF -- "$name" && continue
    ctr -n kanto-cm snapshots rm "$snap" >/dev/null 2>&1 && echo "removed leftover snapshot $snap"
done
exit 0
