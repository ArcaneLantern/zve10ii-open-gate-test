#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# Build the ZV-E10 II read-only helper. usage: build_zve10m2.sh check|dump <out file>
# Same pinned flags as helper_a6700/build_a6700.sh (helper/rebuild.sh); linked against the ZV-E10 II 1.02 libsencore.so for its three imports.
set -e
H="$(cd "$(dirname "$0")" && pwd)"
SEN="$H/../../../work/extracted/zve10m2_102/0700_part_image/dev/nflasha15/lib/libsencore.so"
cd "$H"
case "$1" in
  check) D=0 ;;
  dump) D=1 ;;
  *) echo "usage: build_zve10m2.sh check|dump <out>"; exit 2 ;;
esac
../../../work/venv_zig/Scripts/python.exe -m ziglang cc -target aarch64-linux-gnu -std=gnu11 -O1 -Wall -Wextra -Werror -fPIC -shared -nostdlib -ffreestanding \
  -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables -Wl,-soname,libJit.so -Wl,--no-undefined -Wl,-z,now -g0 -s -Wl,-z,max-page-size=4096 \
  -DDUMP=$D zve10m2read.c "$SEN" -o "$2"
echo "$(sha256sum "$2" | cut -d' ' -f1) $(stat -c %s "$2") $1"
