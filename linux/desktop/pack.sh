#!/bin/bash
set -euo pipefail
# Stream the staging tree to avoid a second 1 GiB temporary file.
[ -f "$1/etc/alpine-release" ]
target=out/${2:-green-desktops.ext4}
if [ -e "$target" ] || [ -L "$target" ]; then echo "Use a clean output directory"; exit 1; fi
chmod u+r "$1/bin/bbsuid"
truncate -s 1344M "$target"
tar --owner=0 --group=0 --numeric-owner --mode='u-s,g-s' -cf - -C "$1" . |
  mke2fs -q -t ext4 -b 4096 -m 0 -L GREENLINUX -O ^metadata_csum_seed,^orphan_file,^64bit -d - "$target"
e2fsck -fn "$target"
[ "$target" = out/green-desktops.ext4 ] || exit 0
zstd -q -T2 -6 "$target"
