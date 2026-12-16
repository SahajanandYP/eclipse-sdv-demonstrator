# A/B loader entries with rauc.slot= so RAUC always knows which slot is booted.
# Runs after the team's meta-leda bbappend (this layer has higher priority) and replaces its entries.
do_install:append() {
    install -d ${D}/boot/loader/entries
    cat > ${D}/boot/loader/entries/boot.conf <<EOT
title KLE SDV Leda (slot A)
linux /bzImage
options root=PARTLABEL=root_a rootwait rw rauc.slot=A console=tty0 quiet loglevel=3
EOT
    cat > ${D}/boot/loader/entries/boot-b.conf <<EOT
title KLE SDV Leda (slot B)
linux /bzImage
options root=PARTLABEL=root_b rootwait rw rauc.slot=B console=tty0 quiet loglevel=3
EOT
    cat > ${D}/boot/loader/loader.conf <<EOT
default boot
timeout 1
console-mode max
EOT
}
