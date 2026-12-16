#!/bin/bash
set -e

DRIVE_PATH="/media/nvidia/Seagate Expansion Drive"
IMG_NAME="yocto_virtual_disk.img"
MOUNT_POINT="/home/user/Desktop/Eclipse SDV/yocto_build"

echo "=== 1. Creating a 1GB test virtual disk on the Seagate drive ==="
# Using dd to write 1GB. This takes a few seconds over USB.
dd if=/dev/zero of="${DRIVE_PATH}/${IMG_NAME}" bs=1M count=1000 status=progress

echo "=== 2. Formatting the virtual disk as ext4 (Linux format) ==="
mkfs.ext4 -F "${DRIVE_PATH}/${IMG_NAME}"

echo "=== 3. Creating mount point on Desktop ==="
mkdir -p "${MOUNT_POINT}"

echo "=== 4. Mounting the virtual disk (requires sudo) ==="
sudo mount -o loop "${DRIVE_PATH}/${IMG_NAME}" "${MOUNT_POINT}"

echo "=== 5. Taking ownership of the disk ==="
sudo chown -R $(id -u):$(id -g) "${MOUNT_POINT}"

echo "=== 6. Testing Linux-specific operations (Symlinks & Permissions) ==="
cd "${MOUNT_POINT}"
touch test_file.txt
ln -s test_file.txt symlink.txt
chmod 777 test_file.txt

echo "Test successful! Check ${MOUNT_POINT} to see the symlink working on an NTFS drive!"
