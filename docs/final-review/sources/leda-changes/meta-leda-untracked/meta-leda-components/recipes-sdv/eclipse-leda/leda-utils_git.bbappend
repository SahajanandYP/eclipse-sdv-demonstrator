FILESEXTRAPATHS:prepend := "${THISDIR}/files/sdv-extra-utils:"

SRC_URI += " \
    file://sdv-vehicle-profile \
    file://sdv-vcan-fallback \
    file://sdv-vcan-fallback.service \
    file://apm-feeder.service \
    file://sdv-ota-agent.service \
    file://apm_can_feeder.py \
    file://auto_ota_agent.py \
    file://cockpit \
    file://sdv-summary \
"

inherit systemd

SYSTEMD_SERVICE:${PN} = "sdv-vcan-fallback.service apm-feeder.service sdv-ota-agent.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

do_install:append() {
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/sdv-vehicle-profile ${D}${bindir}/sdv-vehicle-profile
    install -m 0755 ${WORKDIR}/sdv-vcan-fallback ${D}${bindir}/sdv-vcan-fallback
    install -m 0755 ${WORKDIR}/cockpit ${D}${bindir}/cockpit
    install -m 0755 ${WORKDIR}/sdv-summary ${D}${bindir}/sdv-summary

    # Install apps to /data/var/app/
    install -d ${D}/data/var/app
    install -m 0755 ${WORKDIR}/apm_can_feeder.py ${D}/data/var/app/apm_can_feeder.py
    install -m 0755 ${WORKDIR}/auto_ota_agent.py ${D}/data/var/app/auto_ota_agent.py

    if ${@bb.utils.contains('DISTRO_FEATURES','systemd','true','false',d)}; then
        install -d ${D}${systemd_unitdir}/system
        install -m 0644 ${WORKDIR}/sdv-vcan-fallback.service ${D}${systemd_unitdir}/system/sdv-vcan-fallback.service
        install -m 0644 ${WORKDIR}/apm-feeder.service ${D}${systemd_unitdir}/system/apm-feeder.service
        install -m 0644 ${WORKDIR}/sdv-ota-agent.service ${D}${systemd_unitdir}/system/sdv-ota-agent.service
    fi
}

FILES:${PN} += " \
    ${bindir}/sdv-vehicle-profile \
    ${bindir}/sdv-vcan-fallback \
    ${bindir}/cockpit \
    ${bindir}/sdv-summary \
    /data/var/app/apm_can_feeder.py \
    /data/var/app/auto_ota_agent.py \
    ${systemd_unitdir}/system/sdv-vcan-fallback.service \
    ${systemd_unitdir}/system/apm-feeder.service \
    ${systemd_unitdir}/system/sdv-ota-agent.service \
"
