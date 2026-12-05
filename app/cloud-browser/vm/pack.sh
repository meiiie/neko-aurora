#!/bin/sh
set -eu
set -- /lib/modules/*
test "$#" -eq 1
version=${1##*/}
mkdir -p /out /initrd/bin /initrd/dev /initrd/proc /initrd/sys /initrd/newroot
cp /bin/busybox /initrd/bin/
ln -s busybox /initrd/bin/sh
install -m 0755 /build/early-init.sh /initrd/init
cp "/boot/vmlinuz-$version" /out/kernel
chmod 0644 /out/kernel
for module in virtio_pci virtio_blk virtio_net squashfs ext4; do
    modprobe --show-depends --set-version "$version" "$module" > /tmp/aurora-module-list
    while read -r action file rest; do
        if [ "$action" = insmod ]; then cp --parents "$file" /initrd; fi
    done < /tmp/aurora-module-list
done
mkdir -p "/initrd/lib/modules/$version"
cp "/lib/modules/$version/modules.builtin" "/initrd/lib/modules/$version/"
depmod -b /initrd "$version"
(cd /initrd && find . -print0 | cpio --null -o -H newc --quiet) > /out/initrd

install -m 0755 /bin/busybox /guest/bin/busybox
install -m 0755 /build/guest-init.sh /guest/sbin/aurora-guest-init
mkdir -p /guest/run /guest/tmp /guest/data /guest/dev /guest/proc /guest/sys
printf 'nameserver 10.0.2.3\n' > /guest/etc/resolv.conf
: > /guest/etc/machine-id
# Playwright selects chromium_headless_shell for this worker.
rm -rf /guest/ms-playwright/chromium-[0-9]* /guest/app/tests
mksquashfs /guest /out/root.squashfs -noappend -processors 2 -comp lz4 -no-progress
