#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 jeromykovatana (contributor; see NOTICE)
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# Build the ZV-E10 II 1.02 write libraries from the A7 IV helper's source (helper/readcheck.c), with this build's tables and constants
# (ZV-E10 II port, 2026-11-30; made from helper_a6700/build_a6700_write.sh). Run gen_zve10m2_write.py first.
# usage: build_zve10m2_write.sh        (writes libJit_zve10m2_<step>.so into this folder and prints SHA-256, size, step)
# Flags are those of helper/rebuild.sh. Differences from an A7 IV build: the headers of gen_zve10m2_write.py, the ZV-E10 II 1.02
# libsencore.so to link against, and these constants (modding/ZVE10M2_PORT_SENSOR.md, ZVE10M2_PORT_DMM_SIZE.md, ZVE10M2_PORT_ENCODER.md):
#   L13/L14  the DMM server's page of pointers 0x1638000: workspace +0x724, unit objects +0x278; the four words of dmmwb_zve10m2_v1
#   L5/L6    IMAGER 0x1459c00, drive-parameter pointer at control +0x69c, stored record 0x170 bytes. The header sets MULTI_REC: five stored
#            records (0x830, 0x890, 0x880, 0x8d0, 0x8c0: this body's names of the five 4K modes), each in an NTSC and a PAL variant.
#            ogsq_zve10m2_v1: the exact 3:2 window 5952 x 3968 from row 94 (the FX30 kit's window, which records on FX30s).
#   W5/W6    the same levels with ogsqa_zve10m2_v1: the A6700 contributor's window 5952 x 3876 from row 214, in L5's place
#   level 19/20 steps   av-cam.bin at physical 0x401000000 (kemco.txt: memrsv=0x01000000@0x401000000:ex)
# Steps: L = open gate (13/14 raw write buffer, 5/6 sensor side, 16/17 output size, 19/20 encoder side with the MP4 header heights);
# N19 = the encoder side without the heights (--no-meta; put back by L20); S16/S17 = the screen words (lcdfill_zve10m2_v1); K16/K17 and
# K19/K20 = the 5.76K coprocessor words (og57cp_zve10m2_v2) and encoder side (ogfile57r300m1_zve10m2_v4: 300 Mbps, no B frames); J19 = K19 without the nine MP4
# size sites (--no-meta; put back by K20). R16/R17 = keeprec_zve10m2_v1 (drvparam vtable +0x10 -> stock ret0 stub); P16/P17 =
# novdpanic_zve10m2_v1 (diagnostic-only CAM_VD_SEQUENCE .bss debug flag bit 6). The De-Squeeze menu (U37/U38) is built by helper_pp/build_pp.sh.
# UC16 (2026-12-23) = units0_zve10m2_v1, the saved unit-count setting 0x15ff090 from the 3 that K16 wrote until kit 0.4 back to the camera's own 0
# (level 16 only: a level 17 of it would write the 3).
set -e
H="$(cd "$(dirname "$0")" && pwd)"
ZIG_PYTHON="${ZIG_PYTHON:-../../../work/venv_zig/Scripts/python.exe}"
SEN="${SEN:-$H/../../../work/extracted/zve10m2_102/0700_part_image/dev/nflasha15/lib/libsencore.so}"
OUT="${OUT_DIR:-$H}"               # OUT_DIR / RC_DIR: build elsewhere from another copy of readcheck.c and the headers (the review rebuild)
cd "${RC_DIR:-$H/../helper}"
CC=("$ZIG_PYTHON" -m ziglang cc -target aarch64-linux-gnu -std=gnu11 -O1 -Wall -Wextra -Werror -fPIC -shared -nostdlib -ffreestanding
    -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables -Wl,-soname,libJit.so -Wl,--no-undefined -Wl,-z,now -g0 -s -Wl,-z,max-page-size=4096)
AV=-DAVCAM_PHYS=0x401000000UL
ALL_STEPS="L13 L14 L5 L6 W5 W6 L16 L17 S16 S17 K16 K17 UC16 R16 R17 P16 P17 L19 L20 N19 K19 K20 J19"
STEPS="${ONLY_STEPS:-$ALL_STEPS}"
want_step() {
  [ -z "${ONLY_STEPS:-}" ] || [[ " $ONLY_STEPS " == *" $1 "* ]]
}
for L in 13 14; do
  if want_step "L$L"; then
    "${CC[@]}" -DLEVEL=$L '-DDMM_SITES_H="expected_dmm_dmmwb_zve10m2_v1.h"' -DDMM_GLOBALS=0x01638000UL -DG_WORKSPACE=0x724U -DG_UNITS=0x278U \
      '-DDMM_WORDS_TEXT="the four memory-manager words (the movie raw write buffer size in both layouts)"' '-DDMM_DONE_TEXT="all four sites hold"' \
      '-DDMM_RECS_TEXT="the four records and the parents'"'"' are as in the file; three units of the new size fit"' \
      '-DDMM_NOFIT_TEXT="three units of the new size do not fit the parent"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_L$L.so"
  fi
done
for L in 5 6; do
  if want_step "L$L"; then
    "${CC[@]}" -DLEVEL=$L '-DSITES_H="expected_sites_ogsq_zve10m2_v1.h"' '-DDESIGN_LABEL="ogsq_zve10m2_v1"' -DIMAGER=0x1459c00UL -DCTRL_DRVPARAM=0x69cU -DREC=0x170U \
      readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_L$L.so"
  fi
  if want_step "W$L"; then
    "${CC[@]}" -DLEVEL=$L '-DSITES_H="expected_sites_ogsqa_zve10m2_v1.h"' '-DDESIGN_LABEL="ogsqa_zve10m2_v1"' -DIMAGER=0x1459c00UL -DCTRL_DRVPARAM=0x69cU -DREC=0x170U \
      readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_W$L.so"
  fi
done
for L in 16 17; do
  if want_step "L$L"; then
    "${CC[@]}" -DLEVEL=$L '-DWORDS_H="expected_words_outsz2560_zve10m2_v1.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_L$L.so"
  fi
  if want_step "K$L"; then
    "${CC[@]}" -DLEVEL=$L '-DWORDS_H="expected_words_og57cp_zve10m2_v2.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_K$L.so"
  fi
  if want_step "S$L"; then
    "${CC[@]}" -DLEVEL=$L '-DWORDS_H="expected_words_lcdfill_zve10m2_v1.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_S$L.so"
  fi
  if want_step "R$L"; then
    "${CC[@]}" -DLEVEL=$L '-DWORDS_H="expected_words_keeprec_zve10m2_v1.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_R$L.so"
  fi
  if want_step "P$L"; then
    "${CC[@]}" -DLEVEL=$L '-DWORDS_H="expected_words_novdpanic_zve10m2_v1.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_P$L.so"
  fi
done
if want_step "UC16"; then
  "${CC[@]}" -DLEVEL=16 '-DWORDS_H="expected_words_units0_zve10m2_v1.h"' readcheck.c "$SEN" -o "$OUT/libJit_zve10m2_UC16.so"
fi
for L in 19 20; do
  if want_step "L$L"; then
    "${CC[@]}" -DLEVEL=$L '-DMP_H="expected_mp_ogfile2560_hs_s_zve10m2_v2.h"' $AV readcheck.c -o "$OUT/libJit_zve10m2_L$L.so"
  fi
  if want_step "K$L"; then
    "${CC[@]}" -DLEVEL=$L '-DMP_H="expected_mp_ogfile57r300m1_zve10m2_v4.h"' $AV readcheck.c -o "$OUT/libJit_zve10m2_K$L.so"
  fi
done
if want_step "N19"; then
  "${CC[@]}" -DLEVEL=19 '-DMP_H="expected_mp_ogfile2560_hs_s_zve10m2_v1.h"' $AV readcheck.c -o "$OUT/libJit_zve10m2_N19.so"
fi
if want_step "J19"; then
  "${CC[@]}" -DLEVEL=19 '-DMP_H="expected_mp_ogfile57r300m1_zve10m2_v3.h"' $AV readcheck.c -o "$OUT/libJit_zve10m2_J19.so"
fi
cd "$OUT"
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  else
    shasum -a 256 "$1" | cut -d' ' -f1
  fi
}
for N in $STEPS; do
  F="libJit_zve10m2_$N.so"
  echo "$(sha256_of "$F") $(wc -c < "$F" | tr -d ' ') $N"
done
