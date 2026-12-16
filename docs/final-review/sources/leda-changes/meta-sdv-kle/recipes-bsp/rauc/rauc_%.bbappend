# Our system.conf must win over meta-leda's machine-specific copy. FILESPATH searches the machine
# override directory (files/genericx86-64/) of every layer before plain paths, so ours has to sit at
# the same level: base "files", file in files/genericx86-64/system.conf. This layer is prepended, so it wins.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
