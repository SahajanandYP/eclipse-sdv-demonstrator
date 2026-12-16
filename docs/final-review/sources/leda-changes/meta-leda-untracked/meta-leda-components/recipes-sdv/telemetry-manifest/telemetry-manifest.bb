SUMMARY = "Installs the Telemetry App Kanto Manifest and CAN mappings"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://telemetry.json \
           file://Model3CAN.dbc \
           file://mapping.yml"

S = "${WORKDIR}"

do_install() {
    install -d ${D}/var/containers/manifests
    install -m 0644 ${WORKDIR}/telemetry.json ${D}/var/containers/manifests/
    install -m 0644 ${WORKDIR}/Model3CAN.dbc ${D}/var/containers/manifests/
    install -m 0644 ${WORKDIR}/mapping.yml ${D}/var/containers/manifests/
}

FILES:${PN} += "/var/containers/manifests/telemetry.json /var/containers/manifests/Model3CAN.dbc /var/containers/manifests/mapping.yml"
