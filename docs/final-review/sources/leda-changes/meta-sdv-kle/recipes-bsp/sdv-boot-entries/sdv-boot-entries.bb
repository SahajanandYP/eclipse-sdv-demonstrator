SUMMARY = "systemd-boot entry for RAUC slot B, placed on the EFI partition by wic"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"
SRC_URI = "file://boot-b.conf"
S = "${WORKDIR}"
inherit deploy nopackages
do_deploy() {
    install -m 0644 ${WORKDIR}/boot-b.conf ${DEPLOYDIR}/boot-b.conf
}
addtask deploy after do_install before do_build
