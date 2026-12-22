#!/bin/bash
set -eu
lib="${1:?Pass the staged Alpine root directory}/usr/lib"
mkdir -p out
"${ZIG:-zig}" cc -target aarch64-linux-musl -Wall -Werror -Os -s -DGREEN_V4 desktop/bridge.c \
 "$lib/libX11.so.6" "$lib/libXtst.so.6" "$lib/libz.so.1" -Wl,--allow-shlib-undefined -o out/bridge4
"${ZIG:-zig}" cc -target aarch64-linux-musl -static -Os -s -Wall -Werror live/run.c -o out/green-run4
