#!/bin/sh
set -eu
# Inputs are a staging directory and generated artwork. Output is always a new regular file.
[ -n "$1" ] && [ -f "$1/etc/alpine-release" ]
target=out/green-desktops.ext4
if [ -e "$target" ] || [ -L "$target" ]; then echo "Use a clean output directory"; exit 1; fi
chmod u+r "$1/bin/bbsuid"
tar --owner=0 --group=0 --numeric-owner --mode='u-s,g-s' -cf out/root.tar -C "$1" .
truncate -s 1344M "$target"
mke2fs -q -t ext4 -b 4096 -m 0 -L GREENLINUX -O ^metadata_csum_seed,^orphan_file,^64bit -d out/root.tar "$target"
e2fsck -fn "$target"
python -c 'from pathlib import Path; Path("out/root.tar").unlink()'
zstd -q -T2 -6 "$target"
