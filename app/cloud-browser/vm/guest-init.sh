#!/bin/sh
set -eu
export PATH=/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
bb=/bin/busybox
"$bb" hostname aurora-browser
tr -d '-' < /sys/class/dmi/id/product_uuid | tr 'A-F' 'a-f' > /run/machine-id
chmod 0444 /run/machine-id
mount --bind /run/machine-id /etc/machine-id
mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /tmp
mkdir -p /dev/shm
mount -t tmpfs -o mode=1777,nosuid,nodev,size=256m tmpfs /dev/shm
mount -t ext4 -o nosuid,nodev,noexec,errors=remount-ro /dev/vdb /data
chown 10001:10001 /data
chmod 0700 /data
# This is a fresh kernel and the outer volume lock already excludes every
# other VM. A power cut can leave even a partially written process lock.
rm -f /data/worker.lock
"$bb" ip link set lo up
"$bb" ip link set eth0 up
"$bb" ip addr add 10.0.2.15/24 dev eth0
"$bb" ip route add default via 10.0.2.2
AURORA_CLOUD_BROWSER_KEY=$(cat /run/worker-key)
rm /run/worker-key
export AURORA_CLOUD_BROWSER_KEY
export DATA_DIR=/data PORT=8080 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright HOME=/home/aurora LANG=C.UTF-8
cd /app
child=
stop() { if [ -n "$child" ]; then kill -TERM "$child" 2>/dev/null || true; fi; }
trap stop TERM INT
gosu aurora /usr/bin/tini -s -- /usr/local/bin/node /app/server.mjs &
child=$!
unset AURORA_CLOUD_BROWSER_KEY
(
    stty -F /dev/ttyS1 -echo
    if IFS= read -r command </dev/ttyS1 && [ "$command" = stop ]; then kill -TERM 1; fi
) &
# A trapped shutdown interrupts wait. Keep the disk mounted until the worker exits.
while kill -0 "$child" 2>/dev/null; do wait "$child" || true; done
sync -f /data
umount /data
"$bb" poweroff -f
