IMAGE_INSTALL:append = " packagegroup-sdv-kle"
# Disk layout with real boot entries on the EFI partition (slot A via --configfile, slot B copied here).
WKS_FILE = "sdv-image-all-kle.wks"
IMAGE_EFI_BOOT_FILES:append = " boot-b.conf;loader/entries/boot-b.conf"
do_image_wic[depends] += "sdv-boot-entries:do_deploy"
