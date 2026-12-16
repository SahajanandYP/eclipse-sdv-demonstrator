#!/bin/bash
set -e

DRIVE_PATH="/media/nvidia/Seagate Expansion Drive"
IMG_NAME="yocto_build_disk.img"
MOUNT_POINT="/home/user/Desktop/Eclipse SDV/yocto_build"

echo "=== 1. Creating 150GB Virtual Disk on Seagate Drive (This will take a few minutes) ==="
# Using fallocate is instant if NTFS-3g supports it, otherwise it writes zeros.
# We'll use truncate which is instantly sparse, and mkfs will handle it.
truncate -s 150G "${DRIVE_PATH}/${IMG_NAME}"

echo "=== 2. Formatting the virtual disk as ext4 ==="
mkfs.ext4 -F "${DRIVE_PATH}/${IMG_NAME}"

echo "=== 3. Mounting the virtual disk ==="
mkdir -p "${MOUNT_POINT}"
sudo mount -o loop "${DRIVE_PATH}/${IMG_NAME}" "${MOUNT_POINT}"
sudo chown -R $(id -u):$(id -g) "${MOUNT_POINT}"

echo "=== 4. Setting up Leda Yocto Build ==="
cd "${MOUNT_POINT}"

# Install kas if not present
if ! command -v kas &> /dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3-pip
    pip3 install --user kas
    export PATH=~/.local/bin:$PATH
fi

if [ ! -d "leda-distro" ]; then
    git clone https://github.com/eclipse-leda/leda-distro.git
fi

cd leda-distro

echo "=== 5. STARTING THE OVERNIGHT BUILD ==="
echo "Building the x86-64 image for your validation laptop..."
# Run the build. 
kas build kas/leda-qemux86-64.yaml

echo "=== BUILD COMPLETE! ==="
