#!/bin/sh
set -eu
/bin/busybox --install -s /bin
export PATH=/bin
mount -t devtmpfs devtmpfs /dev
mount -t proc proc /proc
mount -t sysfs sysfs /sys
for module in virtio_pci virtio_blk virtio_net squashfs; do modprobe "$module"; done
count=0
until [ -b /dev/vda ] && [ -b /dev/vdb ]; do
    count=$((count + 1)); [ "$count" -lt 100 ] || exit 1
    sleep 0.1
done
mount -t squashfs -o ro /dev/vda /newroot
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /newroot/run
umask 077
cat /worker-key > /newroot/run/worker-key
rm /worker-key
for fs in dev proc sys; do mount --move "/$fs" "/newroot/$fs"; done
exec switch_root /newroot /sbin/aurora-guest-init
