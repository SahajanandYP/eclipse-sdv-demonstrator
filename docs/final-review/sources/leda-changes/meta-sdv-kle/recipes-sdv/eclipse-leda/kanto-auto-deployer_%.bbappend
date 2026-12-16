# Replace the team's snapshot cleanup (it deleted the databroker snapshot at every boot) with a safe one that
# only removes leftovers from the other OS slot. This layer's priority is higher, so this append runs last.
FILESEXTRAPATHS:prepend := "${THISDIR}/files-kad:"
SRC_URI += "file://sdv-cleanup-snapshots.sh"
do_install:append() {
    install -m 0755 ${WORKDIR}/sdv-cleanup-snapshots.sh ${D}${bindir}/kanto-cleanup-snapshots
}
