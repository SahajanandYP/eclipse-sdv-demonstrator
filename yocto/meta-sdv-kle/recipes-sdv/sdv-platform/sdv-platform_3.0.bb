SUMMARY = "KLE SDV platform services: uplink, OTA agent (hawkBit + consent), diagnostics, health check, CAN setup"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

# Files are copied in from sdv-platform/vehicle by yocto/sync-layer.sh
SRC_URI = " \
    file://sdvcommon.py file://sdv_uplink.py file://sdv_ota_agent.py file://sdv_diag_agent.py \
    file://sdv_health_check.py file://sdv_apps.py file://sdv-can-setup.sh \
    file://rauc-systemd-boot-backend.sh \
    file://sdv-uplink.service file://sdv-ota-agent.service file://sdv-diag-agent.service \
    file://sdv-health-check.service file://sdv-apps.service file://sdv-can-setup.service file://data.mount \
    file://80-sdv-can.rules file://sdv.conf \
    file://can-feeder.json file://vehicle-gateway.json file://cockpit.json file://opensovd.json \
"
S = "${WORKDIR}"
# Platform version reported to hawkBit and the app; set SDV_VERSION in local.conf for each release.
SDV_VERSION ??= "3.0.0"
SDV_FAULT_INJECT ??= "0"
PR = "r${SDV_VERSION}"
do_install[vardeps] += "SDV_VERSION SDV_FAULT_INJECT"

inherit systemd
SYSTEMD_SERVICE:${PN} = "data.mount sdv-can-setup.service sdv-apps.service sdv-uplink.service sdv-ota-agent.service \
                         sdv-diag-agent.service sdv-health-check.service"
SYSTEMD_AUTO_ENABLE = "enable"

RDEPENDS:${PN} = "python3-core python3-json python3-logging python3-requests python3-paho-mqtt \
                  iproute2 iproute2-ip can-utils rauc"
# vcan may be built into the kernel instead of a module, so only recommend the module package.
RRECOMMENDS:${PN} = "kernel-module-vcan kernel-module-peak-usb"

do_install() {
    install -d ${D}/usr/lib/sdv ${D}${bindir} ${D}${systemd_system_unitdir} ${D}${sysconfdir}/sdv/apps \
               ${D}${nonarch_base_libdir}/udev/rules.d
    for f in sdvcommon.py sdv_uplink.py sdv_ota_agent.py sdv_diag_agent.py sdv_health_check.py sdv_apps.py; do
        install -m 0644 ${WORKDIR}/$f ${D}/usr/lib/sdv/
    done
    install -m 0755 ${WORKDIR}/rauc-systemd-boot-backend.sh ${D}/usr/lib/sdv/
    install -m 0755 ${WORKDIR}/sdv-can-setup.sh ${D}${bindir}/
    for u in sdv-uplink sdv-ota-agent sdv-diag-agent sdv-health-check sdv-apps sdv-can-setup; do
        install -m 0644 ${WORKDIR}/$u.service ${D}${systemd_system_unitdir}/
    done
    install -m 0644 ${WORKDIR}/data.mount ${D}${systemd_system_unitdir}/
    install -m 0644 ${WORKDIR}/80-sdv-can.rules ${D}${nonarch_base_libdir}/udev/rules.d/
    install -m 0644 ${WORKDIR}/sdv.conf ${D}${sysconfdir}/sdv/
    # SDV_FAULT_INJECT = "1" builds a deliberately unhealthy release, used to demonstrate automatic rollback.
    if [ "${SDV_FAULT_INJECT}" = "1" ]; then touch ${D}${sysconfdir}/sdv/fault-inject-unhealthy; fi
    printf 'VERSION="%s"
NAME="KLE SDV Leda platform"
' "${SDV_VERSION}" > ${D}${sysconfdir}/sdv-release
    for a in can-feeder vehicle-gateway cockpit opensovd; do
        install -m 0644 ${WORKDIR}/$a.json ${D}${sysconfdir}/sdv/apps/
    done
}

FILES:${PN} += "/usr/lib/sdv ${nonarch_base_libdir}/udev/rules.d ${sysconfdir}/sdv ${sysconfdir}/sdv-release"
CONFFILES:${PN} = "${sysconfdir}/sdv/sdv.conf"
