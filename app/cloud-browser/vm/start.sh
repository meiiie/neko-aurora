#!/bin/sh
set -eu
umask 077
die() { echo "$*" >&2; exit 1; }
mountpoint -q /data || die 'Mount the persistent browser volume at /data.'
uuid=${AURORA_BROWSER_DISK_UUID:-}
printf '%s\n' "$uuid" | grep -Eq '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$' || die 'Set the expected filesystem UUID.'
[ "$uuid" != 00000000-0000-0000-0000-000000000000 ] || die 'The disk UUID must be nonzero.'
disk=/data/aurora-browser.ext4
exec 9</data
flock -n 9 || die 'The browser volume already has a writer.'
test ! -L "$disk" || die 'Unexpected symbolic link for the browser disk.'
check_disk() {
    [ -f "$disk" ] && [ "$(blkid -p -s TYPE -o value "$disk")" = ext4 ] &&
        [ "$(blkid -p -s UUID -o value "$disk")" = "$uuid" ] || die 'Expected browser disk is missing or has a different identity.'
}
initialize() {
    if [ -e "$disk" ]; then check_disk; return; fi
    scratch=.aurora-browser-$uuid.initializing
    [ -z "$(find /data -mindepth 1 -maxdepth 1 ! -name lost+found ! -name "$scratch" -print -quit)" ] || die 'Initialization requires an empty browser volume.'
    mib=${AURORA_BROWSER_DISK_MIB:-384}
    case "$mib" in ''|*[!0-9]*) die 'Invalid disk size in MiB.';; esac
    [ "$mib" -ge 64 ] && [ "$mib" -le 65536 ] || die 'Disk size must be 64 to 65536 MiB.'
    new=/data/$scratch
    if [ -e "$new" ] || [ -L "$new" ]; then
        [ ! -L "$new" ] && [ -f "$new" ] && [ "$(stat -c '%h:%u' "$new")" = 1:0 ] || die 'Unrecognized initialization file.'
        rm "$new"
    fi
    (set -C; : > "$new")
    trap 'rm -f "$new"' EXIT
    fallocate -l "${mib}M" "$new"
    mkfs.ext4 -q -F -m 1 -L aurora-browser -U "$uuid" "$new"
    sync -f "$new"
    mv -nT "$new" "$disk"
    [ ! -e "$new" ] || die 'The browser disk was created by another writer.'
    trap - EXIT
    sync -f /data
    check_disk
}
case "${1:-run}" in
init) initialize; exit 0;;
init-and-run) initialize;;
run) check_disk;;
*) die 'Expected init, init-and-run or run.';;
esac

port=${PORT:-8080}
case "$port" in ''|*[!0-9]*) die 'Invalid worker port.';; esac
[ "$port" -ge 1024 ] && [ "$port" -le 65535 ] || die 'Invalid worker port.'
relay=18081
[ "$port" != "$relay" ] || relay=18082
key=${AURORA_CLOUD_BROWSER_KEY:-}
[ "${#key}" -ge 32 ] && [ "${#key}" -le 4096 ] || die 'Set the worker signing key.'
test "$(findmnt -n -o FSTYPE -T /dev/shm)" = tmpfs || die 'Temporary key storage requires tmpfs.'
run=$(mktemp -d /dev/shm/aurora-vm-XXXXXX)
trap 'rm -f "$run/worker-key" "$run/initrd" "$run/control"; rmdir "$run"' EXIT
printf '%s' "$key" > "$run/worker-key"
unset key AURORA_CLOUD_BROWSER_KEY
cat /opt/aurora-vm/initrd > "$run/initrd"
(cd "$run" && printf 'worker-key\n' | cpio -o -H newc --quiet) >> "$run/initrd"
rm "$run/worker-key"
chown 10001:10001 "$run" "$run/initrd"
exec 7<"$disk" 8<>"$disk"
stopping=0
request_stop() {
    stopping=1
    if [ -S "$run/control" ]; then
        printf 'stop\n' | socat -u - "UNIX-CONNECT:$run/control" || true
    fi
}
trap request_stop TERM INT
# The only inbound route is the signed worker API. No host directory is shared
# with the guest. QEMU receives only the opened disk, clean OS and one boot key.
setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs env -i PATH=/usr/bin:/bin HOME="$run" \
    qemu-system-x86_64 -nodefaults -no-reboot -display none -monitor none \
    -machine q35,accel=tcg -cpu max -smp 2 -m 1024 -uuid "$uuid" \
    -kernel /opt/aurora-vm/kernel -initrd "$run/initrd" -append 'console=ttyS0 quiet panic=1 net.ifnames=0' \
    -add-fd fd=7,set=1 -add-fd fd=8,set=1 -drive file=/opt/aurora-vm/root.squashfs,format=raw,if=virtio,readonly=on \
    -drive file=/dev/fdset/1,format=raw,if=virtio,cache=writeback \
    -nic "user,model=virtio-net-pci,ipv6=off,hostfwd=tcp:127.0.0.1:$relay-10.0.2.15:8080" \
    -serial stdio -chardev "socket,id=power,path=$run/control,server=on,wait=off" -serial chardev:power 9<&- &
vm=$!
exec 7<&- 8>&-
setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs \
    socat "TCP6-LISTEN:$port,ipv6only=0,reuseaddr,fork" "TCP4:127.0.0.1:$relay" 9<&- &
proxy=$!
while kill -0 "$vm" 2>/dev/null; do wait "$vm" || true; done
kill "$proxy" 2>/dev/null || true
wait "$proxy" 2>/dev/null || true
[ "$stopping" = 1 ] || die 'The browser VM stopped unexpectedly.'
