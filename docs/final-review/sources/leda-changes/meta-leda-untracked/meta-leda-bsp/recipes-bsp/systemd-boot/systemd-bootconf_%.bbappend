do_install:append() {
    install -d ${D}/boot/loader/entries

    cat << 'ENTRY_A' > ${D}/boot/loader/entries/boot.conf
title Eclipse Leda (Slot A)
linux /bzImage
options root=PARTLABEL=root_a rootwait rw console=tty0 console=ttyS0,115200
ENTRY_A

    cat << 'ENTRY_B' > ${D}/boot/loader/entries/boot-b.conf
title Eclipse Leda (Slot B)
linux /bzImage
options root=PARTLABEL=root_b rootwait rw console=tty0 console=ttyS0,115200
ENTRY_B

    cat << 'LOADER_CONF' > ${D}/boot/loader/loader.conf
default boot
timeout 3
console-mode max
LOADER_CONF
}
