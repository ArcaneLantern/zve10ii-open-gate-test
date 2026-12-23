# ZV-E10 II 1.02 port notes (kit 0.2)

Build `zve10m2_102`: ZV-E10M2 firmware 1.02 (`BODYDATA.DAT`, SHA-256 32002491f873f6e4…), decrypted with the same reader as the A6700
2.00; `version.txt` 33002_03.2025101101. **Nothing here has run on a ZV-E10 II.**

## What the ZV-E10 II is

| Part | What it is on this body |
|---|---|
| USB service route | the A6700's: the same three login keys in `libsencore.so`, `libJiritsu.so` loader, `usbg_sen.ko` byte for byte, av-cam reserved at 0x401000000 |
| Sensor tables (cpapp-b.bin) | the A6700's / FX30's 31 drive modes; crop, stream-0, stream-1 and read-out tables equal the A6700's by index. Mode ids at indices 2-7 are swapped in pairs: here 0x830, 0x880, 0x890, 0x8c0, 0x8d0 are the five 4K modes that share register-matrix column 1 and picture-record pair 0xcca5b0 / 0xccb168; 0x820 is the 5612-wide crop mode |
| Register matrix | 0x105c060, 154 rows of 20 bytes, column map 0x105cc7c (found from the copy routine 0x920eda, not by bytes); the window rows hold the window as on the A6700 |
| Control object | drive-parameter pointer at control +0x69c, stored records 0x170 bytes from 0x21a7e44 |
| Memory manager | raw write buffer unit 6016 x 3356 in groups 0x88 / 0x8c (parents 0x6fa / 0x74d); 3,980 rows fit three units per parent |
| Size table | the long set-up form (0x4798d8), table 0x15fee5c; its 16 entries equal the A6700's |
| Encoder (av-cam.bin, libmpr.so) | the ZV-E1's compile: 644 descriptors of 0x88 bytes, g_videoParamComb with 14 rows, the ZV-E1's MP4 writer moved |
| Rear screen | the A7C II's display code moved: fit function 0x1e03fc, two frame tables; panel type byte 0x16d7b48 |
| Menu (appFw.so) | no De-Squeeze Display item (texts only); util_instance 341 slots, 0xb0-byte rows: another menu branch than the A7C II / FX2 |

## Steps

| Step | Level | Design | What |
|---|---|---|---|
| L13 / L14 | 13 / 14 | `dmmwb_zve10m2_v1` | raw write buffer 6016 x 3356 -> 6016 x 3980 (4 words) |
| L5 / L6 | 5 / 6 (MULTI_REC) | `ogsq_zve10m2_v1` | window 5952 x 3968 from row 94, 82 phase-detect blocks, f2 48, read-out 2014, ratio 27/32: 52 cells, 2 picture records, 5 stored records x NTSC/PAL |
| W5 / W6 | 5 / 6 (MULTI_REC) | `ogsqa_zve10m2_v1` | the A6700 contributor's window 5952 x 3876 from row 214, ratio 165/191 (in L5's place) |
| L16 / L17 | 16 / 17 | `outsz2560_zve10m2_v1` | size word 0x15feea4: 3840 x 2560 |
| S16 / S17 | 16 / 17 | `lcdfill_zve10m2_v1` | fit word 0x1e0450 3 -> 0 and four frame-table words (5 words, 13 guards) |
| L19 / L20, N19 | 19 / 20 | `ogfile2560_hs_s_zve10m2_v2` / `_v1` | 101 av-cam.bin sites + 6 / 4 libmpr.so sites (v2: MP4 headers 3840 x 2560); the ZV-E1 kit's bytes |
| K16 / K17 | 16 / 17 | `og57cp_zve10m2_v2` | 5.76K: one instruction of the scaler-unit rule (`0x48399c` `0221002c` -> `0421002c`), id row, size word (5 words, 7 guards). Until kit 0.4 (`og57cp_zve10m2_v1`) the unit-count setting `0x15ff090` was set to 3 instead; the camera saves that byte (item 0x30072), so it outlived a battery pull. The cause (fx30-open-gate-test issue 31) and this one-instruction form (pull request 15) are jeromykovatana's |
| UC16 | 16 | `units0_zve10m2_v1` | the unit-count setting `0x15ff090` back to 0, only if it reads 3 (1 word, 5 guards): the last step of `putback57`, and `clear_5.7k_setting` alone. No UC17 |
| K19 / K20, J19 | 19 / 20 | `ogfile57r300m1_zve10m2_v4` / `_v3` | 5760 x 3840, 300 Mbps, Level 6.1, no B frames: 296 av-cam.bin + 14 / 5 libmpr.so sites |
| R16 / R17 | 16 / 17 | `keeprec_zve10m2_v1` | `--keep-records`: drvparam vtable slot `+0x10` (`0x00d5ce68`) `0x009226f1` -> stock `movs r0, #0; bx lr` (`0x00136295` at `0x00136294`) so mode switches keep L5 / W5 stored records (data-only write, I-cache safe) |
| P16 / P17 | 16 / 17 | `novdpanic_zve10m2_v1` | `--no-vdseq-panic` (diagnostic-only): sets bit 6 (`0x40`) of `.bss` debug flag `0x015ff16e` (`0x015ff16c` `00000000` -> `00004000`) to skip `CAM_VD_SEQUENCE` intentional fault at `0x00481c16` |
| U37 / U38 | 37 / 38 | `dsqmenu_zve10m2_v1` | kit 0.2: De-Squeeze Display as a new item: hidden leaf 969 (Viewfinder Magnifi.) shown in column 3 with nine rows (its own two + seven of two other hidden viewfinder items), 22 row sites, 4 leaf sites, 12 label slots, 21 pointers, 7 tree values, a 5,600-byte block (DSQZ) that sets the preview lines; after S16 |

Read helper `zve10m2read_v1` (check 45,576 bytes, dump 49,424; the upload bound is 65,520; dump also reads five `CAM_VD_SEQUENCE` diagnostic pages: code `0x00481000..0x00482fff`, data `0x01615000..0x01616fff`, and context `0x01325000..0x01325fff`). Every library rebuilds byte for byte
from the public `helper/readcheck.c` in this repository (d1d58b76, the A7C II / FX2 repositories' copy: 21 of 21).

## Checks (all offline)

- Designs: every byte asserted against the 1.02 files; sensor designs set against the A6700's (every cell equal; picture records differ
  only in six pointer words; stored records equal but for the mode id); stored records from the firmware's own calculator (emulated, all
  31 modes); resize fit 6 cases; memory-manager allocator runs; size-table set-up emulated.
- Encoder: 4K and 5.7K requests through the ZV-E10 II's own matcher, memory and MP4 writer code (36 of 36); MP4 headers 520 requests;
  HEVC edit list 336 cases.
- Screen: 13 cases on the display code.
- De-Squeeze menu: menu machine of this body's appFw (stand-in 29, real design 30 checks), the block on this body's fit / ratio code
  (238 cases: the rectangles equal the A7 IV menu's), library checks (U37 27, U38 26), the helper's model of im.elf (84).
- Libraries: the write libraries in Unicorn against a model camera, 170 cases (apply, again, put back, foreign bytes, lost writes,
  guards, the steps refusing each other, other kits' libraries writing nothing here); the read helper, 48 cases (incl. 12 other kits'
  checks refusing this camera and four other bodies' images refused by this one).

## Unknown

The menu column of this body (3, inferred from the feature tables: product model NE); the sensor's acceptance of a first-row register of 175 on this body; which menu setting selects which 4K mode; the rear panel type byte
on a real camera; whether the power switch clears the patch; that the unit-count setting is zero on a stock camera (assumed; UC16 writes only over 3); 5.7K
on this body; in-camera playback (not set up).
