# ZV-E10 II 1.02 port notes (kit 0.6)

Build `zve10m2_102`: ZV-E10M2 firmware 1.02 (`BODYDATA.DAT`, SHA-256 32002491f873f6e4…), decrypted with the same reader as the A6700
2.00; `version.txt` 33002_03.2025101101. What ran on testers' cameras is under "On real cameras"; everything else was checked offline only.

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
| R16 / R17 | 16 / 17 | `keeprec_zve10m2_v1` | `--keep-records`: drvparam vtable slot `+0x10` (`0x00d5ce68`) `0x009226f1` -> stock `movs r0, #0; bx lr` (`0x00136295` at `0x00136294`) so mode switches keep L5 / W5 stored records (data-only write, I-cache safe). Testers saw no effect on the restarts (issues 3, 7, 14) |
| P16 / P17 | 16 / 17 | `novdpanic_zve10m2_v1` | **P16 withdrawn in kit 0.5** (`--no-vdseq-panic` of kits 0.2 to 0.4): it set bit 6 (`0x40`) of the debug flag `0x015ff16e` (`0x015ff16c` `00000000` -> `00004000`) to skip `CAM_VD_SEQUENCE` intentional fault at `0x00481c16`. Testers' cameras froze instead of restarting (issues 3, 14), and the flag lies in the block the camera saves (`0x15ff080`..`0x15ff17f`, item 0x30072) and survived a battery pull on one camera (issue 7). No script sends P16 any more; its library stays for the tests. P17 clears the flag: `putback --no-vdseq-panic` |
| U37 / U38 | 37 / 38 | `dsqmenu_zve10m2_v1` | kit 0.2: De-Squeeze Display as a new item: hidden leaf 969 (Viewfinder Magnifi.) shown in column 3 with nine rows (its own two + seven of two other hidden viewfinder items), 22 row sites, 4 leaf sites, 12 label slots, 21 pointers, 7 tree values, a 5,600-byte block (DSQZ) that sets the preview lines; after S16. Works on a tester's camera (issue 14) |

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

## The closing session waits for a real unplug (kit 0.6, 25 December 2026)

When a service session ends, the camera leaves USB by itself and comes back as a drive. The kernel logs in testers' dumps show how long that
takes on three other bodies: 0.8 to 3.1 seconds on the A1, A1 II and A9 III (66 session ends). No dump of a ZV-E10 II holds that log yet. Kits up
to 0.5 took any moment without the camera for the unplug, so the closing session of `test1` and `test2` could read the camera before the tester
had looked at the screen or recorded. `wait_for_replug` in `zve10m2_apply.py` now wants a cable that was out for 8 seconds in a row (`GONE`), as
in the A1 and A1 II kits. A camera that restarts by itself can be away for longer than that: the session then goes on before anybody has
unplugged the cable, and the dump says that the camera restarted.

Every self-test and dry run with a closing session plays the wait against a made-up USB bus (`replug_selftest`): a gap of 3 seconds does not
count, a longer one does. No step, design or helper library changed. Not run on a camera.

## On real cameras (testers' reports up to 24 December 2026)

Two cameras record (issues 6 and 14: kit 0.2, NTSC, 24p, 4K and 5.7K). Eight restart by themselves (issues 2, 3 (three cameras), 4, 7, 9 and
17). The read-me's "What testers found" has the table; this is the technical side.

- **The picture.** Only giovaaaaar has measured it (issue 14): with W5 the ordinary 16:9 picture fits 1:1 inside the 3:2 one (correlation 0.982,
  against 0.925 for a stretch). With L5 the same camera gave the 16:9 picture stretched, so the window was not in use there. The clips of issue 6
  (L5) have not been compared. VariadAgency's own port records the whole 3:2 frame with L5's window (a6700-open-gate-test issue 13).

- **The stop.** Every crash log sent holds the same record (issues 3, 4, 6, 7, 9 and 17): task `CAM_VD_SEQUENCE`, data abort, DFSR `0x807`,
  DFAR 0, pc `0x00481c16`, lr `0x00481c09`. It is no stray pointer: the task counts frames that did not finish (`0x01615ab0`) and at 11 writes
  to address 0 on purpose ("FW: S-Ele Refresh ng force exception"). Worked out by jeromykovatana (issues 3, 4 and 6), and by preston-inter from
  their own camera's dump (issue 9).
- **What sets it off.** L13 with L5, or L13 with W5 (`test1`: issues 4, 7, 9 and 17). L13 alone is stable, and so is the stock-height window at
  another place (3348 rows from row 358); 3388 and 3420 rows fail (issue 7, the tester's own builds). W5 keeps the first-row register in
  the stock range and fails on the same cameras, so L5's register value of 175 is not the reason by itself.
- **When.** The crash record tells it. In the task's code (`0x4a172c`) `r9` is the last frame's time stamp, 2 MHz from the coprocessor's start
  (it wraps after 35.8 minutes), and `fp` the number of frames since. In issue 17 two of the three stops fit 0.75 s after the 24p view began
  (13,169 frames in 219.9 s and 5,839 in 97.6 s, all but the last 0.75 s at 59.94 a second). In the third (8,869 frames in 184.2 s) the 24p view
  had run for three minutes, and the stop came as the USB session ended, when the camera starts its picture path again. This takes for granted
  that only two rates occurred: 59.94 a second, and 47.95 in the 24p view (two for each picture). Since kit 0.5
  `dump_info` prints the time and the average rate.
- **After a restart** both sides are at stock (issue 17: all 71 places on the camera core and every encoder span). The record stays in the log at
  `0xe0000` until the battery comes out.
- **The power switch** resets the camera core only. After 5.7K the encoder side (K19) stayed, and clips were 3840 x 3840; after 4K it was cleared
  too (issue 6). Taking the battery out with USB still plugged in also leaves the encoder side.
- **The saved block.** The unit count `0x15ff090` reads 0 on cameras that never had the 5.7K step of a kit before 0.4 (issues 9 and 17) and 3
  after it (issue 6).
- **The drive mode** at 24p on Movie (word `0x01615acc`): `0x8c0` on the camera of issue 17, one of the five the kit changes. On the camera of
  issue 7, set to NTSC, it was `0x820`, the crop mode, which the kit does not change: the file was 3840 x 2560 with a 16:9 picture between bars.
- **Rear panel** type 3 on every camera that reported it. With S16 one tester sees a black bar at the bottom only (issue 6). The De-Squeeze item
  is at Setup, Finder/Monitor (issue 14).
- **HDMI.** With an external monitor connected and two steps of an open pull request that this kit does not have (`--hdmi32`, `--hdmi32-pro`),
  changes of mode no longer crashed the camera of issue 14.

## Unknown

**Why the taller window holds on some cameras only.** Nobody knows. Three leads, each with a report against it:

- *The time per frame* (the lines per frame of each mode were first posted by jeromykovatana, issue 3). At 24p this body has two rows: `0x8c0`
  with 4,170 lines of 360 clocks, and `0x8d0` with 4,410 of 340. (The A6700 and FX30 have the same rows with the two names swapped.) L5 reads
  4,028 lines (2 x 2,014): 142 to spare in the first, 382 in the second. The camera of issue 17 runs the first. Against it: on the camera of
  issue 7 a window of only 3,388 rows fails at 25p, where a frame has 4,000 lines or more (santiagoospy's own build and reading). And by this
  count even the stock read-out (2 x 1,707) would not fit into `0x880` at 30p (3,332 lines), so the count misses something.
- *The scaler-unit count* `0x15ff090` (pull request 15). It read 3 on the camera of issue 6, which records, and 0 on cameras of issues 3, 9 and
  17, which restart. Against it: the camera of issue 3 also restarted in two 5.7K runs of kit 0.2, whose step sets it to 3; and a third ZV-E10 II
  records at 24p with its owner's own port of the same window, which has no step for it (a6700-open-gate-test issue 13).
- *A buffer or size that stays at the stock height.* On the camera of issue 7 even 40 more rows fail, and the stock height at another place
  holds. Against it: the same firmware records on other cameras.

What would help most: which drive mode is live on the cameras that record (santiagoospy's question in issue 7), and their unit count. One
`dump_info` of kit 0.5 or later, taken on Movie at 24p, prints both.

Also unknown: PAL; `og57cp_zve10m2_v2` and UC16 on a camera. In-camera playback is not set up (4K clips play and 5.7K clips freeze the camera,
issue 14).
