# Remove the earlier prototype services that v3 replaces (they used a dead tunnel URL, auto-installed
# OTA updates with forced reboots, and the feeder/cockpit were placeholders). sdv-vehicle-profile and
# sdv-summary stay. This layer's priority is higher, so this do_install:append runs after the team's.
SYSTEMD_SERVICE:${PN}:remove = "sdv-vcan-fallback.service apm-feeder.service sdv-ota-agent.service"
do_install:append() {
    rm -f ${D}${systemd_unitdir}/system/apm-feeder.service \
          ${D}${systemd_unitdir}/system/sdv-ota-agent.service \
          ${D}${systemd_unitdir}/system/sdv-vcan-fallback.service \
          ${D}/data/var/app/apm_can_feeder.py ${D}/data/var/app/auto_ota_agent.py \
          ${D}${bindir}/cockpit ${D}${bindir}/sdv-vcan-fallback
    # Remove directories left empty by the deletions above (otherwise QA "installed-vs-shipped" fails).
    rmdir --ignore-fail-on-non-empty ${D}/data/var/app ${D}/data/var ${D}/data \
          ${D}${systemd_unitdir}/system ${D}${systemd_unitdir} ${D}/lib 2>/dev/null || true
}
