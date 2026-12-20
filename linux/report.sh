#!/bin/sh
# Runs inside Alpine, or manually via "adb shell sh" in an existing recovery.
# Reads only a fixed set of fields. No serials, MACs, IMEI or partition contents.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/system/bin
readval() {
    if [ -r "$2" ]; then
        printf '%s  ' "$1"
        head -c 100 "$2" | tr '\000\n' ' '
        echo
    fi
}
echo 'SYSTEM'
if [ -e /etc/alpine-release ]; then
    readval Alpine /etc/alpine-release
else
    if command -v getprop >/dev/null; then
        echo "Recovery profile  $(getprop ro.product.device)"
    fi
fi
echo "CPU  $(uname -m)"
echo "Kernel  $(uname -r)"
readval Board /proc/device-tree/model
readval 'Online cores' /sys/devices/system/cpu/online
grep -E '^(MemTotal|MemAvailable):' /proc/meminfo
readval 'Battery (%)' /sys/class/power_supply/battery/capacity
readval 'Power' /sys/class/power_supply/battery/status
echo 'DISPLAY AND INPUT'
readval 'Framebuffer' /sys/class/graphics/fb0/name
readval 'Virtual size' /sys/class/graphics/fb0/virtual_size
readval 'Pixel depth' /sys/class/graphics/fb0/bits_per_pixel
for f in /sys/class/input/event*/device/name; do
    item=${f%/device/name}
    readval "${item##*/}" "$f"
done
echo 'STORAGE'
for dev in /sys/block/mmcblk0 /sys/block/mmcblk0/mmcblk0p*; do
    [ -r "$dev/size" ] || continue
    size=$(cat "$dev/size")
    name=$(sed -n 's/^PARTNAME=//p' "$dev/uevent")
    echo "${dev##*/}  $name  $((size/2048)) MiB"
done
echo 'END'
