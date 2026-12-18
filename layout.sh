#!/sbin/sh
# Build a GPT backup in RAM only. Never accept device paths.
set -eu
umask 077
case "$1:$2" in
 linux:16|linux:24|linux:32|windows:32|windows:40|windows:48) ;;
 *) exit 2;;
esac
case "$3" in 256|512|1024) ;; *) exit 2;; esac
work=$(mktemp -d /tmp/green.XXXXXX)
trap 'rm -f "$work/disk" "$work/table"; rmdir "$work"' EXIT
disk=$work/disk
truncate -s "$(($2 * 1073741824))" "$disk"
last=$(($2 * 2097152 - 2049))
if [ "$1" = linux ]; then
 sgdisk -o -n 1:2048:+"$3"M -t 1:ef00 -c 1:EFI -n 2:0:"$last" -t 2:8300 -c 2:rootfs "$disk"
else
 sgdisk -o -n 1:2048:+"$3"M -t 1:ef00 -c 1:EFI -n 2:0:+16M -t 2:0c01 -c 2:MSR -n 3:0:"$last" -t 3:0700 -c 3:Windows "$disk"
fi
sgdisk -v "$disk"
sgdisk -b "$work/table" "$disk"
test -s "$work/table"
mv "$work/table" "/tmp/green-$1.gpt"
