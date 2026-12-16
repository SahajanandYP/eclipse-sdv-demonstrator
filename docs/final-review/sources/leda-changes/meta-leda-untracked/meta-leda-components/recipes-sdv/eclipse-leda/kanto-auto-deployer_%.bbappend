FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += "file://kanto-cleanup-snapshots.sh"

do_install:append() {
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/kanto-cleanup-snapshots.sh ${D}${bindir}/kanto-cleanup-snapshots

    install -d ${D}${systemd_unitdir}/system/kanto-auto-deployer.service.d
    cat << 'OVERRIDE' > ${D}${systemd_unitdir}/system/kanto-auto-deployer.service.d/override.conf
[Service]
ExecStartPre=-/usr/bin/kanto-cleanup-snapshots
OVERRIDE
}

FILES:${PN} += " \
    ${bindir}/kanto-cleanup-snapshots \
    ${systemd_unitdir}/system/kanto-auto-deployer.service.d/override.conf \
"
