#!/bin/sh
# Called by PID 1 once per boot. Accept only the dedicated internal partition.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
case "$1" in xfce|gnome|openbox) ;; *) exit 2;; esac
dev=
for part in /sys/block/mmcblk0/mmcblk0p*; do
    [ -r "$part/uevent" ] || continue
    grep -qx 'PARTNAME=GREENLINUX' "$part/uevent" || continue
    [ -z "$dev" ] || exit 3
    dev=/dev/${part##*/}
    [ -b "$dev" ] || dev=/dev/block/${part##*/}
done
[ -b "$dev" ] || exit 4
read -r blocks expected </desktop.digest
actual=$(dd if="$dev" bs=1048576 count="$blocks" 2>/dev/null | sha256sum)
[ "${actual%% *}" = "$expected" ] || exit 5
base=/run/root
mkdir "$base"
mount -t ext4 -o ro,noload,nosuid,nodev "$dev" "$base"
for f in proc sys dev dev/pts; do mount -o bind "/$f" "$base/$f"; done
mount -t tmpfs -o mode=755,nosuid,nodev,size=64m tmpfs "$base/run"
mount -t tmpfs -o mode=1777,nosuid,nodev,size=96m tmpfs "$base/tmp"
mount -t tmpfs -o mode=755,nosuid,nodev,size=128m tmpfs "$base/home"
mkdir -p /dev/shm
mount -t tmpfs -o mode=1777,nosuid,nodev,size=96m tmpfs "$base/dev/shm"
for node in /dev/graphics/fb0 /dev/fb0 /dev/input/event*; do
    [ -c "$node" ] || continue
    chgrp 1000 "$node"
    case "$node" in */event*) chmod 640 "$node";; *) chmod 660 "$node";; esac
done
exec chroot "$base" /bin/sh /opt/green/system.sh "$1"
