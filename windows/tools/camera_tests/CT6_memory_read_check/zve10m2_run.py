# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 jeromykovatana (contributor; see NOTICE)
# The saved 5.7K setting (kit 0.4): its cause was found by jeromykovatana (https://github.com/jeromykovatana; fx30-open-gate-test issue 31; see NOTICE).
# Their zve10ii-open-gate-test pull request 15 has the same one-instruction form, for that camera.
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II (ZV-E10M2) firmware 1.02: run one of the two READ-ONLY helper libraries, or one write step, and save what it reports.

  python zve10m2_run.py check --dry-run | --selftest
  python zve10m2_run.py dump  --dry-run | --selftest
  python zve10m2_run.py check --go --firmware-shown 1.02
  python zve10m2_run.py dump  --go --firmware-shown 1.02 [--clear-result SHA256] [--remove-library SHA256]
  python zve10m2_run.py <write step> --go --writes-memory --firmware-shown 1.02      (zve10m2_apply.py runs these)

  check   identity of the camera's software and what every site of the open-gate designs holds now: READY / NOT READY, and the two
          panel-type bytes (the screen step is sent only for rear panel type 3, 3:2)
          (the stored records, the output-size and 5.76K words and the screen words are reported as well, not counted)
  dump    the same, plus kernel and memory facts, the coprocessor's logs and some of its tables (sensor registers, stored records with
          the window they program, the movie size table, the memory manager's records, the display: panel type, fit words, frame tables)

Both read-only libraries only read. Each creates one file, its result, on the camera's RAM disk; this script fetches it. The
library is written to the camera's service partition, loaded once, and deleted again in the same session.

The ZV-E10 II counterpart of a6700_run.py (ZV-E10 II port, 2026-11-30; modding/ZVE10M2_PORT*.md): the same sensor family and table
layout, the A6700's coprocessor tables with three pairs of drive-mode names swapped, the ZV-E1's encoder compile. Nothing here can send a
memory write unless a write step is named with --writes-memory. The read-only libraries and the steps of the 4K state have run on testers'
ZV-E10 IIs (README, What testers found); the changed 5.76K step of kit 0.4 (K16) and UC16 are emulated only.

Kit 0.5 (2026-12-24, issue 17): check and dump say in plain words whether the open gate is in place, and the dump reads the camera's own crash
record: a step's DONE holds only until the camera restarts, and on several ZV-E10 IIs it restarts by itself. No library changed.
"""
import argparse
import json
import platform
import re
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "helper"))
sys.path.insert(0, str(HERE / "helper_zve10m2"))
import ct1_common as c  # noqa: E402
import ct6_level1_run as R  # noqa: E402

FIRMWARE, MODEL, BUILD = "1.02", "ZV-E10M2", "zve10m2_102"
HEADER_ID = "ZV-E10M2 1.02"                    # what this kit's read helper says it is for, in its first line
S3 = HERE / "helper_zve10m2"                   # this kit's folder (the name S3 is kept from s3_run.py)
READ_LABELS = ("zve10m2read_v1 ",)             # read helpers whose READY verdict an apply accepts
PANEL_NAMES = {1: "16:9", 2: "4:3", 3: "3:2"}
PINS = {"check": ("libJit_zve10m2_check.so", "f4bfd5a2a4b0d63c5a90bd8345ce4778c130a3bac8819f848562a73ffc4ccca4"),      # zve10m2read_v1 (2026-11-30)
        "dump": ("libJit_zve10m2_dump.so", "62d28bee764924d5d5a1985856ae7c53810439f3441c3c71c367e41d8671c7de")}
LEVELS = {"check": 101, "dump": 102}              # numbers outside the A7 IV runner's own levels: none of its level-specific code runs
# THE WRITE STEPS. Each is one library built from the A7 IV helper's write code with this camera's tables (helper_zve10m2/build_zve10m2_write.sh).
# They change the running camera's memory until a cold boot. They are run through zve10m2_apply.py, never by a launcher of the read-only kit.
WRITE_STEPS = {
    # The raw write buffer (levels 13/14): the movie raw write buffer's unit holds the stock 3,356-row stage; the taller stage needs 3,976
    # rows, the design gives 3,980. Must run first after a cold boot (on testers' cameras it went in on Still and on Movie).
    "L13": ("libJit_zve10m2_L13.so", "fe15ab1ef2aa4951179db80be7788799aa4c53740280b9fc2118f3cdf789fbdb",
           "apply the raw write buffer dmmwb_zve10m2_v1 (four memory-manager words: the movie raw write buffer holds 3,980 rows of 6,016 bytes)"),
    "L14": ("libJit_zve10m2_L14.so", "ddc7e1f9cc3d9b5ff0fc216a4cdf74734adafe5d9978ce79f379df378d8ac0b9",
           "put back the raw write buffer dmmwb_zve10m2_v1"),
    # The sensor side (levels 5/6, MULTI_REC): the FX30 kit's exact 3:2 window in the five drive modes that share register-matrix column 1 and
    # the picture-record pair (this body's names: 0x830, 0x890, 0x880, 0x8d0, 0x8c0); their stored records, NTSC or PAL as the camera holds them.
    "L5": ("libJit_zve10m2_L5.so", "655a13779e6d19c0129e0756639b2a1c74953a448f5b0d26394acb9f886b4192",
           "apply the sensor-side design ogsq_zve10m2_v1 (the exact 3:2 window 5952x3968 from row 94 in this body's 4K modes 0x830/0x880/0x890/0x8c0/0x8d0: 52 table cells, the two picture records and the five stored records, NTSC or PAL as the camera holds them)"),
    "L6": ("libJit_zve10m2_L6.so", "e73b6c4cba40ff3d8ee47f8d09fa4012fc89cef9ead18a55ed22303b2328055f",
           "put back the sensor-side design ogsq_zve10m2_v1"),
    # The alternative sensor side (--a6700-window; levels 5/6, MULTI_REC) in L5's place: the A6700 contributor's window, which keeps the
    # first-row register in the stock range; its 3840x2560 picture is 2.37 % too tall. L5 and W5 refuse each other.
    "W5": ("libJit_zve10m2_W5.so", "cb410bd4140a36661715a8c8b43e98ce3d2a321ef1c9396350ec54acd0be6049",
           "apply the alternative sensor-side design ogsqa_zve10m2_v1 (the A6700 contributor's window 5952x3876 from row 214 in the same five modes: 51 table cells, the two picture records and the five stored records)"),
    "W6": ("libJit_zve10m2_W6.so", "7d02e3ac2075762a7d0303c9fdd43a751b198e0fc5418a5c2d03ae8a3f879a3d",
           "put back the alternative sensor-side design ogsqa_zve10m2_v1"),
    "L16": ("libJit_zve10m2_L16.so", "95422e7cae6d2a83d55f37427969394a69be183b0cc9c7d588c3f64b2cb4982a",
           "apply the output size outsz2560_zve10m2_v1 (one word: 3840x2560)"),
    "L17": ("libJit_zve10m2_L17.so", "3b6623203295221fe0f3f53e3b6e13b49e5544592a085136a593b1b7441c8743",
           "put back the output size outsz2560_zve10m2_v1"),
    # L19: the encoder side for 3840x2560 (XAVC HS 4K and XAVC S 4K at 24p / 25p; the ZV-E1 kit's encoder design, the same compile) with
    # the two MP4 header heights. L20 puts back either version. N19 = the same without the heights (apply --no-meta); its put back is L20 too.
    "L19": ("libJit_zve10m2_L19.so", "4fc317ba3b768fb8bd2938bcc59c0c3d6142db9b3f9bf78489c52ab43d6912b8",
           "apply the encoder-side design ogfile2560_hs_s_zve10m2_v2 (101 + 4 sites, and the MP4 headers say 3840x2560: 2 more)"),
    "L20": ("libJit_zve10m2_L20.so", "fe8a6b70754270113abc9de4f84206848211eb4715ea80ff88bca657ea5d7ebb",
           "put back the encoder-side design ogfile2560_hs_s_zve10m2_v2 (or v1)"),
    "N19": ("libJit_zve10m2_N19.so", "a338b9cb743e910ecb8a969b6e497122bd2f70808c0b31139087aa76c38f20e9",
           "apply the encoder-side design ogfile2560_hs_s_zve10m2_v1 (101 + 4 sites; the MP4 headers keep 3840x2160)"),
    # The rear-screen step (optional): the level 16/17 code with the screen words. Only for a 3:2 rear panel (panel type 3, which both
    # read-only libraries print): zve10m2_apply.py does not send it to any other.
    "S16": ("libJit_zve10m2_S16.so", "36c1791d0d8c79ab37f2eabf360401e0d4b5e06b2f42c1cafc8bb1491650a68c",
           "apply the screen words lcdfill_zve10m2_v1 (the 3:2 rear screen filled with the whole picture, and the focus-frame rectangles: 5 words)"),
    "S17": ("libJit_zve10m2_S17.so", "45c76d581193b82fb7feb3f74d163b5068b442bbab6f1c35d0aaf772f9cfdf38",
           "put back the screen words lcdfill_zve10m2_v1"),
    # The 5.76K state: K16 / K19 take the place of L16 / L19 (they share words with them and refuse while those are applied). J19 = K19
    # without the nine MP4 size sites (--no-meta); K20 puts back either.
    "K16": ("libJit_zve10m2_K16.so", "cedc1b12cdedff5b209e97815e42bfc95f4d21d0d1643ef21e06f2e05a923823",
           "apply the 5.76K coprocessor words og57cp_zve10m2_v2 (output 5760x3840, four scaler units [one instruction of the coprocessor's rule; nothing the camera saves], the larger output buffer: 5 words)"),
    "K17": ("libJit_zve10m2_K17.so", "a76ddde42f25c0e8579e66969bdad78af93719b40706f7778189bd39ac58a7d1",
           "put back the 5.76K coprocessor words og57cp_zve10m2_v2"),
    "K19": ("libJit_zve10m2_K19.so", "6c1ea5ffac04030b619b73063a327f3e955883b0821249a962ec8487288c085a",
           "apply the 5.76K encoder-side design ogfile57r300m1_zve10m2_v4 (296 + 14 sites: 5760x3840 at 24p / 25p, 300 Mbps, no B frames, MP4 headers at 5760x3840)"),
    "K20": ("libJit_zve10m2_K20.so", "0d365c13ca7ee4710d3525619d9727e957efbc0b976a5bd4ea16786060610649",
           "put back the 5.76K encoder-side design ogfile57r300m1_zve10m2_v4 (or v3)"),
    # Kit 0.2: the De-Squeeze Display menu, a NEW menu item for this body (dsqmenu_zve10m2_v1, modding/ZVE10M2_PORT_DSQMENU.md): the hidden
    # Viewfinder Magnifi. item (this body has no viewfinder) shown in menu column 3 as De-Squeeze Display, with nine rows and a code block that
    # sets the preview lines S16 sets up. The A7 IV helper's levels 37 / 38 (readcheck.c unchanged, -DPB_H=helper_pp/expected_pb_dsqmenu_zve10m2_v1.h,
    # helper_pp/build_pp.sh). After S16, its put back before S17 (zve10m2_apply.py --dsq-menu). Works on giovaaaaar's ZV-E10 II (issue 14).
    "U37": ("libJit_zve10m2_U37.so", "44467603fc7640b45fbd81dc745026f7ee6f2abbc3a3c91e21f1fcae21ccc004",
            "apply the De-Squeeze Display menu dsqmenu_zve10m2_v1 (3:2, 2:1, 2.25:1, 2.39:1, 2.55:1, 1.33V, 1.5V, 1.6V, 1.7V in movie and stills)"),
    "U38": ("libJit_zve10m2_U38.so", "9d2f99248dc6ee68e55990be137ab8c71c216edd81d709b0bd529cc8ee2267d2", "put back the De-Squeeze Display menu dsqmenu_zve10m2_v1"),
    "J19": ("libJit_zve10m2_J19.so", "4391b06c22ea14814bc36f9cad9ad9ed3db8788b0c5cb3a9e23531736b777ba2",
           "apply the 5.76K encoder-side design ogfile57r300m1_zve10m2_v3 (296 + 5 sites; the MP4 headers keep 3840x2160)"),
    # Keep L5/W5 stored_records across drive-mode switches (--keep-records): level 16/17 data/vtable word (0x00d5ce68 -> stock 0x00136295).
    "R16": ("libJit_zve10m2_R16.so", "b322be23e67bc98ab1b5a8785d3926843e09e2ff22f1403113dbe66ce27cb95c",
            "apply keeprec_zve10m2_v1 (drvparam vtable +0x10 at 0x00d5ce68 -> stock ret0 stub 0x00136295 to preserve L5/W5 stored records)"),
    "R17": ("libJit_zve10m2_R17.so", "11061fc66ce5b67efd042afe256a3cd48b0db27182dd23acf99a72faa7a99842",
            "put back keeprec_zve10m2_v1"),
    # WITHDRAWN in kit 0.5 (24 December 2026): P16, the CAM_VD_SEQUENCE fault bypass (--no-vdseq-panic): level 16/17 debug flag bit 6 (0x015ff16c: 0 -> 0x00400000
    # LE 00004000). No script sends it any more (WITHDRAWN, below). Its entry stays: a run has to know this library if an earlier kit left it on the camera, and
    # the tests need it to show that P17 undoes it. P17, which clears the flag, is sent as before.
    # What testers found: the camera then freezes instead of restarting (issues 3 and 14), and the flag lies in the block 0x015ff080..0x015ff17f that the
    # camera SAVES at a switch-off (item 0x30072, as the unit-count byte below): on santiagoospy's camera the bit survived a battery pull (issue 7).
    "P16": ("libJit_zve10m2_P16.so", "b9b13083d930fa6a3934623f65d2e56466b3c5a43fa3d62e64d1bff9fe9e8fd5",
            "apply novdpanic_zve10m2_v1 (WITHDRAWN in kit 0.5, not sent any more: it set bit 6 of the debug flag 0x015ff16e, so that the camera's own stop at 0x00481c16 was skipped. "
            "Testers' cameras then FROZE instead of restarting, and the camera SAVES this flag: it can outlast a battery pull)"),
    "P17": ("libJit_zve10m2_P17.so", "d2b09e29564436cb4bf76fea7a13211bd857c556054e4ecafba5a19481a916b5",
            "put back novdpanic_zve10m2_v1 (clears the debug flag 0x015ff16e that the withdrawn step P16 set)"),
    # Dynamic open-gate DDX BASE (0x8000) lookup fix (ddxbase_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE): levels 16/17.
    "D16": ("libJit_zve10m2_ddx16.so", "2bbbb6c64f9b62a4bf418f6c3104e5883d537c72fe77bf4bb36cdf6195be044c",
            "write the ddxbase_zve10m2_v1 Thumb-2 cave into cpapp-b.bin RAM at 0xbc3f40..0xbc3fe4 (< 0xbc4000; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "D17": ("libJit_zve10m2_ddx17.so", "7dda20cf10ead84bbee1051b0a1e4dae9b6c6b1d4cfd9d627f9dcfdba0256f65",
            "zero the ddxbase_zve10m2_v1 Thumb-2 cave in cpapp-b.bin RAM (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "E16": ("libJit_zve10m2_ddxc16.so", "e6356eb2a4c6b7dbc8d73441f497ecee4e7002284de2ab7d73c026b63b2f1154",
            "commit ddxbase_zve10m2_v1 live hook in cpapp-b.bin RAM at 0x8649c4 (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "E17": ("libJit_zve10m2_ddxc17.so", "238ce9b96f02d4686b537e1fb42b4cf1567e17bdb1687f8124043342136baea1",
            "put back ddxbase_zve10m2_v1 live hook in cpapp-b.bin RAM at 0x8649c4 (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    # Open-gate ddxcopy shifter routine (ddxcopy_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE): levels 16/17.
    "Y16": ("libJit_zve10m2_ddxcopy16.so", "0fce6b6a39eb9c0d38d74682ec3ac692a501431a0303def0f9efe73e668d0b6f",
            "write the ddxcopy_zve10m2_v1 Thumb-2 shifter cave into cpapp-b.bin RAM at 0xbc3900..0xbc3a74 (< 0xbc4000; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "Y17": ("libJit_zve10m2_ddxcopy17.so", "53698c3810fbaefea4cdab670222fd1d12ddf3f9efc40dd8f9b89ec65d35d6e9",
            "zero the ddxcopy_zve10m2_v1 Thumb-2 shifter cave in cpapp-b.bin RAM (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "Z16": ("libJit_zve10m2_ddxcopyc16.so", "ebb3d2d567434e5506a953494b9e5e9e2b99a9fd85bb8300441c4687390b80c7",
            "commit ddxcopy_zve10m2_v1 live hook in cpapp-b.bin RAM at 0x31a73c (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    "Z17": ("libJit_zve10m2_ddxcopyc17.so", "7f07b1480803b03e31b1b26ba37e254ad31f01d7bfe6b0026ea5448a596effb3",
            "put back ddxcopy_zve10m2_v1 live hook in cpapp-b.bin RAM at 0x31a73c (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)"),
    # Scoped 3:2 NRT XML sidecar + Long-GOP AVC level fix (xml3x2_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE): levels 19/20.
    "X19": ("libJit_zve10m2_xml19.so", "db4cff3a380a0ead9b8bf5afa9e824d7619022dfc8bd81c26166376ed33f991d",
            "apply xml3x2_zve10m2_v1 (84B NrtMetaWrapper::Init cave at 0x67128 + Long-GOP AVC level 0x1fd250 in libmpr.so)"),
    "X20": ("libJit_zve10m2_xml20.so", "4895d26917e0375dd8e90b1038c5ed035a0b87b62db70ef7e3222de2bf5abc07",
            "put back xml3x2_zve10m2_v1"),
    # Tiered safe V30/V60 card-speed cap <= 400 Mbps (cardspeed400_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE): levels 36/37/38.
    "c36": ("libJit_zve10m2_cs400_36.so", "edcd72b58a37787f312fc230b7428aba31071c43f829ccd79e69d649a814d0c4",
            "check cardspeed400_zve10m2_v1 (read-only: RateCheck::GetMediaTransferRateInh + Normal_AVC_Intra_{4K,FHD})"),
    "c37": ("libJit_zve10m2_cs400_37.so", "40ce45da2cbb786a8344f9965e2d65977c2152b0b4d871d485aebccc373e8407",
            "apply cardspeed400_zve10m2_v1 (allow V30/V60 <= 400 Mbps in libmpr.so; 500M-600M remain blocked)"),
    "c38": ("libJit_zve10m2_cs400_38.so", "4a299895fdae66f5631cec7f42bb77a17f8283552e77e342f3132a5b9f05527d",
            "put back cardspeed400_zve10m2_v1"),
}
# 2026-12-23, THE SAVED 5.7K SETTING. Until kit 0.4 the step K16 set byte 0x15ff090 to 3 (how many scaler units the camera uses). The camera saves that byte at a
# switch-off (item 0x30072) and loads it at every start, so it outlived a battery pull, and with 3 the rule that reads it (0x483950) ends in its FATAL for modes
# that run on fewer units. K16 now changes one instruction of that rule (0x48399c) and leaves the byte alone; UC16 puts the byte back to the camera's own 0,
# only if it reads 3. There is no UC17: it would write the 3. Emulated only.
WRITE_STEPS["UC16"] = ("libJit_zve10m2_UC16.so", "6c8ed0a93478e1b22c98b6a76edd4d9464e04b785bb8f461cb81e144fd564a0d",
                       "the saved scaler unit-count setting back to the camera's own 0, if a kit before 0.4 left it at 3 (units0_zve10m2_v1)")
WITHDRAWN = {"P16": "it turned the camera's restart into a freeze (issues 3 and 14), and the camera saves the flag it sets (issue 7)"}      # never sent again: main()
PINS.update({k: v[:2] for k, v in WRITE_STEPS.items()})
LEVELS.update({k: {"L": 200, "S": 300, "N": 500, "K": 1100, "J": 1700, "W": 1800, "U": 2600, "R": 2700, "P": 2800, "D": 3200, "E": 3300, "Y": 3400, "Z": 3500, "X": 3100, "c": 3800}[k[0]] + int(k[1:])
               for k in WRITE_STEPS if k != "UC16"})
LEVELS["UC16"] = 2616


def step_level(k):
    """The helper level of a step's library: the digits after its letters (K16: 16, UC16: 16, c36: 36)."""
    return k.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")


WHICH = "check"
DESIGN_MODES = ("0x830", "0x890", "0x880", "0x8d0", "0x8c0")      # this body's names of the five 4K modes (index order)
# Libraries of earlier builds a cut-off run could have left on the service partition (R.KNOWN_LIBS).
EARLIER_LIBS = {
    "b553099c172836121373bbeac9a749822f551c696a7ae0d7a4b2377e0e56674d": "step K16 of a kit before 0.4",
    "afc40ab84bf8a2fc286d2c539ef49b22f66101d8e90b27425ee95b83893a9a01": "step K17 of a kit before 0.4",
    "c9b0632342bc964a9fa15c702cefab387ab20dac325cad894eceb849e937c3e1": "the read-only check of a kit before 0.4",
    "e1b2324ed2a800edb35f687f176b3cbfb380f79466ad7792b17569d43a900dba": "the read-only dump of a kit before 0.4",
    "69344a1029b4b540cc5a945e62b631f4fcb7b889303b5d6979d8e625fa6c1302": "earlier kit 0.2 read-only dump (zve10m2read_v1)",
}
EXTRA_LIBS = {}                                   # --remove-library: one more file, named by its SHA-256 on the command line


def known_libs():
    out = {sha: "this kit's %s library (%s)" % ("read-only " + k if k in ("check", "dump") else "step " + k, name) for k, (name, sha) in PINS.items()}
    out.update(EARLIER_LIBS)
    out.update(EXTRA_LIBS)
    return out


def write_result(data):
    """The facts of a write step's result (the A7 IV helper's report format)."""
    import hashlib
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    pick = lambda start: next((ln for ln in lines if ln.startswith(start)), None)
    verdict = next((ln for ln in lines if ln.startswith("== level ") and " verdict: " in ln), None)
    outcome = (("CHECK " + verdict.split("verdict: ", 1)[1].split(":")[0]) if verdict else "UNDO INCOMPLETE" if pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE") else "DONE" if pick("DONE: ") else "NOTHING TO DO" if pick("NOTHING TO DO") else
               "NOT DONE (everything put back)" if pick("NOT DONE: ") else "NOTHING WRITTEN" if any("nothing is written" in ln for ln in lines) else "UNKNOWN")
    problems = [ln for ln in lines if ln.startswith("!!")]
    variant = pick("the stored records are the ")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "header_ok": lines[0].startswith("readcheck 1 level %s" % step_level(WHICH)),
            "euid": "see the result", "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(problems),
            "complete": any(ln.startswith("== done") for ln in lines[-3:]),
            "s3": {"step": WHICH, "what": WRITE_STEPS[WHICH][2], "outcome": outcome, "ok": outcome in ("DONE", "NOTHING TO DO", "CHECK READY", "CHECK APPLIED"),
                   "outcome_line": verdict or pick("DONE: ") or pick("NOTHING TO DO") or pick("NOT DONE: ") or pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE"),
                   "timing_variant": variant, "problem_lines": problems}}


def reference():
    return json.loads((S3 / "zve10m2_reference.json").read_text(encoding="utf8"))


def expected():
    return json.loads((S3 / "zve10m2_expected.json").read_text(encoding="utf8"))


# ------------------------------------------------------------ reading a result

def check_result(data):
    """The facts of a result file. Keys the A7 IV runner prints, plus this helper's own under "s3"."""
    if WHICH in WRITE_STEPS:
        return write_result(data)
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    head = lines[0] if lines else ""
    count = lambda pat: sum(1 for ln in lines if re.search(pat, ln))
    verdict = next((ln for ln in lines if ln.startswith("VERDICT ")), "no verdict line")
    pages = {}
    for ln in lines:
        if ln.startswith("cppage "):
            _, name, addr, hx = ln.split(" ", 3)
            pages[int(addr, 16)] = (name, bytes.fromhex(hx.strip()))
    sites, other = [], {}
    for ln in lines:
        m = re.match(r"site (\S+) (0x[0-9a-f]+) len (\d+)(?: bytes (?:differing from stock )?(\S+))?  (STOCK|TARGETA|TARGET|OTHER.*|NOT READ)$", ln)
        if m:
            sites.append({"name": m.group(1), "address": m.group(2), "length": int(m.group(3)), "shown": m.group(4), "state": m.group(5)})
        m = re.match(r"other (\S+) ([0-9a-f]+)$", ln)
        if m:
            other[m.group(1)] = bytes.fromhex(m.group(2))
    def mp(tag):
        """The spans of one file: how many are stock, in no known state, and per design how many hold its bytes."""
        c = {"spans": 0, "stock": 0, "other": 0, "designs": [0] * len(designs)}
        for ln in lines:
            if not ln.startswith(tag + " "):
                continue
            c["spans"] += 1
            m = re.search(r"  DESIGNS ([0-9a-f]{2})$", ln)
            if ln.endswith("  STOCK"):
                c["stock"] += 1
            elif m:
                for k in range(len(designs)):
                    c["designs"][k] += int(m.group(1), 16) >> k & 1
            else:
                c["other"] += 1
        return c
    designs = expected()["mp_designs"]
    s3 = {"header": head, "verdict": verdict, "ready": verdict.startswith("VERDICT READY"),
          "identity_same": count(r"SAME as the 1\.02 update$"), "identity_differs": count(r"DIFFERS from the 1\.02 update$"),
          "coprocessor_sites": sites,
          "libmpr": mp("lm"), "avcam": mp("av"),
          "avcam_guards": [ln for ln in lines if ln.startswith("guard ")], "problem_lines": [ln for ln in lines if ln.startswith("!!")],
          "pages": len(pages)}
    s3["encoder_designs"], s3["encoder_state"] = encoder_state(s3["libmpr"], s3["avcam"], designs)
    s3["stored_records"] = stored_record_states(sites, other)
    pm = re.search(r"^panel rear (\d+) second (\d+)$", text, re.M)
    s3["panel"] = {"rear": int(pm.group(1)), "second": int(pm.group(2))} if pm else None
    cmd = re.search(r"== file /proc/cmdline\n(.*?)\n== end", text, re.S)
    ver = re.search(r"== file /proc/version\n(.*?)\n== end", text, re.S)
    s3["kernel_command_line"], s3["kernel_version"] = (cmd.group(1).strip() if cmd else None), (ver.group(1).strip() if ver else None)
    log = re.search(r"== main-processor log.*?\n(.*?)\n== end of the main-processor log", text, re.S)
    if log:
        s3["main_log_lines"] = log.group(1).count("\n") + 1
    if pages:
        s3["decoded"] = decode_pages(pages)
    import hashlib
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "header_ok": head.startswith("zve10m2read ") and HEADER_ID in head, "euid": "not read",
            "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(s3["problem_lines"]), "complete": "== done" in lines[-3:],
            "s3": s3, "_pages": pages}


# WHAT A DUMP SAYS ABOUT A RESTART (kit 0.5, 2026-12-24, issue 17). A step says DONE after it has read every place back; a restart of the camera then puts
# everything back to stock, and several testers' ZV-E10 IIs restart by themselves. The coprocessor keeps its log at 0xe0000 over such a restart (a battery pull
# clears it) and writes a crash record into it first. The record found so far (issues 3, 4, 6, 7, 9 and 17) is a stop its software makes on purpose: task
# CAM_VD_SEQUENCE counts frames that did not finish and, at 11, writes to address 0 ("FW: S-Ele Refresh ng force exception"). That reading is
# jeromykovatana's (issues 4 and 6); donisioloswijk122-oss (issue 3) and preston-inter (issue 9) confirmed it from their own dumps.
# In that task (0x4a172c) r9 is the last frame's time stamp, 2 MHz from the coprocessor's start (32 bits: it wraps after 35.8 minutes), and fp the frames
# counted since: the record also says how long after the start the stop came, and how fast the picture ran until then.
KEPT_LOG, KEPT_LOG_BYTES = 0xE0000, 0x20000
OWN_STOP = ("CAM_VD_SEQUENCE", 0x00481C16, 0x00481C09)                      # task, pc, lr
SAVED_UNITS, SAVED_FLAG = 0x015FF090, 0x015FF16E                            # K16 of kits before 0.4, and the withdrawn P16: both in the block the camera saves (item 0x30072)


def crash_records(text):
    """The crash records in the text of the coprocessor's kept log, oldest first."""
    out = []
    for part in text.split("[register dump]")[1:]:
        part = part.split("kprint log @")[0]                                # up to the first line of the next start
        reg = {k: int(v, 16) for k, v in re.findall(r"\b(r\d+|fp|lr|pc): (0x[0-9a-fA-F]{8})", part)}
        task, cause = re.search(r"Running Task: (\S+)", part), re.search(r"cause: \d+\(([^)]+)\)", part)
        rec = {"task": task.group(1) if task else None, "cause": cause.group(1) if cause else None, "pc": reg.get("pc"), "lr": reg.get("lr")}
        rec["own_stop"] = (rec["task"], rec["pc"], rec["lr"]) == OWN_STOP
        if rec["own_stop"] and reg.get("r9") and "fp" in reg:
            seconds = reg["r9"] / 2e6
            if 20 <= reg["fp"] / seconds <= 130:                            # outside that the time stamp has wrapped: no time is given
                rec["seconds"], rec["frame_rate"] = round(seconds, 1), round(reg["fp"] / seconds, 1)
        out.append(rec)
    return out


def kept_log(blob):
    """The coprocessor's kept log: how often it has started again since the log was cleared, and the crash records. None if it is not there."""
    if not blob or blob[:4] != b"GOLK":
        return None
    text = blob[12:16 + struct.unpack_from("<I", blob, 4)[0]].decode("latin-1")
    return {"started_again": text.count("Detect & keep kprint log"), "crash_records": crash_records(text)}


def site_counts(f):
    """The coprocessor's places without the stored records (those are filled at run time): (how many, stock, this kit's values)."""
    st = [s["state"] for s in f["coprocessor_sites"] if not s["name"].startswith("stored_record_")]
    return len(st), st.count("STOCK"), st.count("TARGET") + st.count("TARGETA")


def all_stock(f):
    """Nothing of this kit is in place: every coprocessor place and the encoder side hold the camera's own values."""
    n, stock, _ = site_counts(f)
    return bool(n) and stock == n and f["encoder_state"] == "stock" and not any(v.startswith("applied") for v in f.get("stored_records", {}).values())


def newest_applied(sessions):
    """The newest saved run that wrote steps, if it applied: {"what", "steps", "started_utc"}. None if it put back, or if there is none.
    sessions: (folder name, manifest), newest first."""
    for folder, man in sessions:
        res = man.get("results") or {}
        one = res.get("one_session")
        if one:
            done = [e.get("step") for e in one.get("steps", []) if e.get("ok")]
        else:
            done = [res.get("which")] if (((res.get("ct6") or {}).get("result") or {}).get("s3") or {}).get("ok") else []
        done = [k for k in done if k in WRITE_STEPS and k != "UC16"]        # UC16 clears a saved byte: it neither applies nor puts back
        if done:
            if all(WRITE_STEPS[k][2].startswith("put back") for k in done):
                return None
            return {"folder": folder, "what": res.get("what") or done[0], "steps": done, "started_utc": man.get("started_utc")}
    return None


def ago(started_utc, now=None):
    """ "3 minutes" since a session's start stamp (20261224T050131Z), or None."""
    import calendar
    try:
        s = (time.time() if now is None else now) - calendar.timegm(time.strptime(started_utc, "%Y%m%dT%H%M%SZ"))
    except (TypeError, ValueError):
        return None
    if s < 0:
        return None
    return "%d seconds" % s if s < 90 else "%d minutes" % round(s / 60) if s < 5400 else "%d hours" % round(s / 3600)


def what_it_says(f, applied=None, now=None):
    """The state of the camera in plain words, from a check's or a dump's facts and the newest run that applied steps (newest_applied)."""
    out = []
    n, stock, ours = site_counts(f)
    log = (f.get("decoded") or {}).get("kept_log")
    crashes = (log or {}).get("crash_records", [])
    encoder = f["encoder_state"]
    restarted = all_stock(f) and applied is not None
    if all_stock(f):
        out.append("Nothing of this kit is in place: all %d places on the camera core and the whole encoder side hold the camera's own values (stock)." % n)
    elif n and stock == n and encoder != "stock":
        out += ["A MIXED STATE: the camera core is back at stock, but the encoder side is not (%s). Clips come out with a wrong shape." % encoder,
                "  Switching off and on with the battery in can leave this, and so can taking the battery out with the USB cable still in (issue 6).",
                "  Unplug USB, take the battery out for 10 seconds, and switch on again."]
    else:
        out.append("Of this kit's values, %d of %d places on the camera core are in place; the encoder side: %s." % (ours, n, encoder))
    if restarted:
        since = ago(applied.get("started_utc"), now)
        out += ["The newest run that applied steps (%s: %s%s) ended with each of them DONE, read back from the camera." % (
                    applied["what"], " ".join(applied["steps"]), "; started %s before this" % since if since else ""),
                "  So they were in place then, and the camera has started again since: that puts everything back to stock."]
        if log is None:
            out.append("  Run dump_info before you take the battery out: it reads whether the camera restarted by itself.")
        elif crashes and len(crashes) >= log["started_again"]:
            out.append("  IT RESTARTED BY ITSELF: see the crash record below.")
        elif crashes:
            out.append("  Its log shows %d restarts since the battery was last out, %d of them after a crash." % (log["started_again"], len(crashes)))
        else:
            out.append("  The camera core's log holds no crash: the battery was out, or the camera was switched off and on.")
    if crashes:
        c1 = crashes[-1]
        out.append("The camera core's log (kept over a restart, cleared when the battery is taken out) holds %d crash record%s. The newest: task %s, pc %s, lr %s." % (
            len(crashes), "" if len(crashes) == 1 else "s", c1["task"], *("0x%08x" % v if v is not None else "?" for v in (c1["pc"], c1["lr"]))))
        if c1["own_stop"]:
            out.append("  That is the camera's own stop: 11 frames did not finish, so it restarts itself. Other ZV-E10 IIs do the same (README, What testers found).")
        if c1.get("seconds"):
            rate = c1["frame_rate"]
            kind = " (a 24p movie view)" if 47 <= rate <= 48.6 else " (a stills view, or a movie view at 30p or 60p)" if 59 <= rate <= 60.5 else ""
            out.append("  It came %.1f seconds after the camera core had started; until then the picture ran at %.1f frames a second on average%s." % (c1["seconds"], rate, kind))
    saved = (f.get("decoded") or {}).get("saved_settings")
    mode = (f.get("decoded") or {}).get("live_mode")
    if mode:
        changed = mode in [int(m, 16) for m in f.get("stored_records", {})]
        out.append("The sensor's drive mode when this was read: 0x%x, %s.%s" % (
            mode, "one of the five movie modes that the kit changes" if changed else
            "not one of the five movie modes that the kit changes (right on Still; on Movie: check File Format and frame rate)",
            " Scaler-unit byte (0x015ff090): %d." % saved["units"] if saved else ""))
    if saved and saved["units"]:
        out.append("The saved 5.7K setting (0x015ff090) holds %d, not the camera's own 0. A battery pull does not clear it: README, The saved 5.7K setting." % saved["units"])
    if saved and saved["flag"] & 0x40:
        out.append("The flag that --no-vdseq-panic of kits 0.2 to 0.4 set (0x015ff16e) is still there: if the picture fails, the camera freezes instead of restarting.")
        out.append("  The camera saves it, so it can outlast a battery pull. How to clear it: README, The withdrawn freeze option.")
    return out


def encoder_state(lm, av, designs):
    """Per main-processor design how many of its spans hold its bytes, and one line for the whole encoder side. The helper says per span
    whose bytes it holds; here, whether the spans agree with each other. N19 / J19 (the designs without the MP4 header sites) are read from
    the spans as the expected file gives them (no_meta: the spans they hold, the spans they leave stock)."""
    per = {}
    for k, d in enumerate(designs):
        have, of = lm["designs"][k] + av["designs"][k], d["lm_spans"] + d["av_spans"]
        per[d["step"]] = {"design": d["design"], "spans_holding_it": have, "of": of, "state": "applied" if have == of else "not applied" if not have else "partly"}
        nm = d.get("no_meta")
        if nm and have == nm["spans_held"] and have < of:
            per[d["step"]]["state"] = "applied without the MP4 header sizes (%s)" % nm["step"]
    other = lm["other"] + av["other"]
    full = [s for s, v in per.items() if v["state"] == "applied"]
    if other:
        line = "other (%d spans in no known state)" % other
    elif lm["stock"] + av["stock"] == lm["spans"] + av["spans"]:
        line = "stock"
    elif "K19" in full:
        line = "5.76K open gate applied (K19, 5760x3840)"
    elif "L19" in full:
        line = "4K open gate applied (L19, 3840x2560)"
    elif per.get("K19", {}).get("state", "").startswith("applied without"):
        line = "5.76K open gate applied without the MP4 header sizes (J19)"
    elif per.get("L19", {}).get("state", "").startswith("applied without"):
        line = "4K open gate applied without the MP4 header heights (N19)"
    else:
        line = "PARTLY applied: " + ", ".join("%s %d of %d" % (s, v["spans_holding_it"], v["of"]) for s, v in per.items() if v["spans_holding_it"])
    return per, line


def record_state(mode, rec, design=None):
    """What one stored record holds at the design's offsets: stock or applied, and in which timing variant (NTSC 60 Hz / PAL 50 Hz).
    For the five shared modes two designs are known: the sensor step's (L5) and the alternative window's (W5)."""
    ref = reference()
    known = [(design, "applied")] if design else [(ref["stored_records_design"][mode], "applied"), (ref.get("stored_records_design_alt", {}).get(mode), "applied A6700 window (W5)")]
    for sr, word in known:
        if not sr:
            continue
        offs = [int(x, 16) for x in sr["offsets_that_differ"]]
        got = bytes(rec[k] for k in offs)
        for v in ("ntsc", "pal"):
            if v not in sr:
                continue
            for what, key in (("stock", "stock"), (word, "design")):
                if got == bytes(bytes.fromhex(sr[v][key])[k] for k in offs):
                    return f"{what} ({v.upper()})"
    return "other"


def stored_record_states(sites, other):
    out = {}
    ref = reference()
    for s in sites:
        if not s["name"].startswith("stored_record_"):
            continue
        mode = s["name"][len("stored_record_"):]
        if s["state"] in ("STOCK", "TARGET", "TARGETA"):
            out[mode] = {"STOCK": "stock (NTSC)", "TARGET": "applied (NTSC)", "TARGETA": "applied A6700 window (W5) (NTSC)"}[s["state"]]
        elif s["name"] in other:
            out[mode] = record_state(mode, other[s["name"]])
        else:
            out[mode] = "not read"
    return out


def decode_pages(pages):
    """What the dump's coprocessor pages say, set against the firmware file's tables (addresses from zve10m2_reference.json)."""
    ref, out = reference(), {}

    def mem(addr, n):
        b = bytearray()
        while n:
            page = pages.get(addr & ~0xFFF)
            if page is None:
                return None
            take = min(n, 4096 - (addr & 0xFFF))
            b += page[1][addr & 0xFFF:(addr & 0xFFF) + take]
            addr, n = addr + take, n - take
        return bytes(b)

    # the sensor register shadow against each column of the register matrix
    rows = [(a, bytes.fromhex(h)) for a, h in ref["matrix"]]
    ncol = ref["matrix_columns"]
    shadow = [(a, mem(a, 1)) for a, _ in rows]
    if all(v is not None for _, v in shadow):
        score = [sum(1 for (a, cols), (_, v) in zip(rows, shadow) if cols[k] == v[0]) for k in range(ncol)]
        best = max(range(ncol), key=lambda k: score[k])
        users = [ref["mode_ids"][i] for i, col in enumerate(ref["column_map"]) if col == best]
        dz = {}
        for cell in ref.get("matrix_design_cells", []):       # the sensor steps' cells: what the shadow holds where a step's column is in use
            if cell["column"] != best:
                continue
            v = shadow[cell["row"]][1][0]
            s = dz.setdefault(cell["step"], {"stock": 0, "applied": 0, "of": 0})
            s["of"], s["stock"], s["applied"] = s["of"] + 1, s["stock"] + (v == cell["stock"]), s["applied"] + (v == cell["new"])
        out["sensor_registers"] = {"rows": len(rows), "rows_equal_per_column": score, "closest_column": best, "modes_using_it": users,
                                   "columns_with_the_same_score": [k for k in range(ncol) if score[k] == score[best]],
                                   "rows_differing_from_it": [[i, hex(a), cols[best], v[0]] for i, ((a, cols), (_, v)) in enumerate(zip(rows, shadow)) if cols[best] != v[0]][:64],
                                   "design_rows": dz}
    m0 = int(ref["matrix_address"], 16)
    got = mem(m0, ref["matrix_row_bytes"] * len(rows)) if (m0 & ~0xFFF) in pages else None
    if got is not None:
        want = bytearray(b"".join(struct.pack("<I", a) + cols for a, cols in rows))
        steps, at = {}, set()
        for cell in ref.get("matrix_design_cells", []):
            o = cell["row"] * ref["matrix_row_bytes"] + 4 + cell["column"]
            at.add(o)
            s = steps.setdefault(cell["step"], {"stock": 0, "applied": 0, "of": 0})
            s["of"], s["stock"], s["applied"] = s["of"] + 1, s["stock"] + (got[o] == cell["stock"]), s["applied"] + (got[o] == cell["new"])
        out["matrix"] = {"other_bytes_as_file": all(got[o] == want[o] for o in range(len(want)) if o not in at), "steps": steps}
    # the stored drive-parameter records against the emulated ones (NTSC or PAL), and the window the design modes' records program
    r0, size = int(ref["records_address"], 16), ref["record_size"]
    recs, window = {}, {}
    wo = {k: int(v, 16) for k, v in ref["window"]["record_offsets"].items()}
    for i, mid in enumerate(ref["mode_ids"]):
        b = mem(r0 + i * size, size)
        if b is None:
            continue
        best = None
        for system, emu_all in ref["emulated_stock_records"].items():
            emu = bytes.fromhex(emu_all[mid])
            diff = [o for o in range(size) if b[o] != emu[o]]
            if best is None or len(diff) < len(best[1]):
                best = (system, diff)
        recs[mid] = {"index": i, "all_zero": not any(b), "closest_emulation": best[0], "bytes_differing_from_emulation": len(best[1]),
                     "offsets": [hex(o) for o in best[1][:48]], "record": b.hex()}
        if mid in DESIGN_MODES:
            u = lambda k: struct.unpack_from("<H", b, wo[k])[0]
            window[mid] = {"state": record_state(mid, b), "window": [u("height"), u("row")],
                           "pdaf_rows": u("pdaf_rows"), "sampling_ratio": [b[4], b[5], b[6], b[7]]}
    out["stored_records"] = recs
    out["design_mode_windows"] = window
    t = mem(int(ref["size_table_address"], 16), 0xC0)
    if t is not None:
        out["size_table"] = [list(struct.unpack_from("<HHI", t, 8 * k)) for k in range(24)]
    # the memory manager's RAM copy: the raw write buffer's four words
    for key, name in (("raw_write_buffer", "raw_write_buffer_words"), ("output_words", "output_words"), ("k16_words", "k16_words")):
        ws = ref.get(key, [])
        if ws and all(mem(int(w["address"], 16), 4) is not None for w in ws):
            got = [mem(int(w["address"], 16), 4).hex() for w in ws]
            out[name] = {"stock": sum(g == w["stock"] for g, w in zip(got, ws)), "new": sum(g == w["new"] for g, w in zip(got, ws)),
                         "other": sum(g not in (w["stock"], w["new"]) for g, w in zip(got, ws)), "held": got}
    # the display: panel-type bytes, the fit words of a 16:9 picture, the frame tables, the screen step's words
    disp = {}
    pt = ref.get("panel_type", {})
    types = [mem(int(pt[k], 16), 1) for k in ("rear", "second") if k in pt]
    if len(types) == 2 and None not in types:
        name = pt.get("codes", {})
        disp["panel_types"] = {"rear": types[0][0], "rear_aspect": name.get(str(types[0][0]), "unknown"), "second": types[1][0], "second_aspect": name.get(str(types[1][0]), "unknown")}
    fw = ref.get("fit_words", {})
    fit = {k: mem(int(a, 16), 4) for k, a in fw.items()}
    if fit and None not in fit.values():
        disp["fit_16x9_picture"] = {k: struct.unpack("<I", v)[0] for k, v in fit.items()}
    frames = {}
    for t in ref.get("frame_tables", []):
        b = mem(int(t["address"], 16), t["bytes"])
        if b is not None:
            frames[t["name"]] = {"row%d" % r: list(struct.unpack_from("<4H", b, o)) for r, o in enumerate(t["rect_offsets"])}
    if frames:
        disp["frame_rectangles_16x9_picture"] = frames
    sw = ref.get("screen_words", [])
    if sw and all(mem(int(w["address"], 16), 4) is not None for w in sw):
        got = [mem(int(w["address"], 16), 4).hex() for w in sw]
        disp["screen_words"] = {"stock": sum(g == w["stock"] for g, w in zip(got, sw)), "new": sum(g == w["new"] for g, w in zip(got, sw)),
                                "other": sum(g not in (w["stock"], w["new"]) for g, w in zip(got, sw))}
    if disp:
        out["display"] = disp
    # CAM_VD_SEQUENCE diagnostic pages (issues #3 / #4): code around PC 0x00481c16 / LR 0x00481c09 / return 0x00481ed3,
    # data around r5 0x01615ab0 / r1 0x01615ab4 / stack ref 0x01616284, and context around r4/r6/r8 0x01325cf8
    vdseq = {}
    code_hashes = {}
    for a in (0x481000, 0x482000):
        b = mem(a, 4096)
        if b is not None:
            code_hashes[hex(a)] = c.sha256(b)
    if code_hashes:
        vdseq["code_pages_sha256"] = code_hashes
    b = mem(0x481BF0, 64)
    if b is not None:
        vdseq["code_0x481bf0_64b"] = b.hex()
    b = mem(0x1615AA0, 48)
    if b is not None:
        words = list(struct.unpack("<12I", b))
        vdseq["data_0x1615aa0"] = ["0x%08x" % w for w in words]
        vdseq["r5_0x1615ab0"] = "0x%08x" % words[4]
        vdseq["r1_0x1615ab4"] = "0x%08x" % words[5]
        out["live_mode"] = words[11]                                            # 0x01615acc: the drive mode the sensor runs in at this moment
    b = mem(0x1616270, 48)
    if b is not None:
        words = list(struct.unpack("<12I", b))
        vdseq["data_0x1616270"] = ["0x%08x" % w for w in words]
        vdseq["stack_0x1616284"] = "0x%08x" % words[5]
    b = mem(0x1325CF8, 32)
    if b is not None:
        words = list(struct.unpack("<8I", b))
        vdseq["ctx_0x1325cf8"] = ["0x%08x" % w for w in words]
    if vdseq:
        out["vdseq_diag"] = vdseq
    log = kept_log(mem(KEPT_LOG, KEPT_LOG_BYTES))
    if log is not None:
        out["kept_log"] = log
    units, flag = mem(SAVED_UNITS, 1), mem(SAVED_FLAG, 1)
    if units is not None and flag is not None:
        out["saved_settings"] = {"units": units[0], "flag": flag[0]}
    return out


def movie_notes(decoded):
    """Lines for the closing session of zve10m2_apply.py: what the dump taken on MOVIE says about the open-gate state."""
    lines = []
    ref = reference()
    win = decoded.get("design_mode_windows") or {}
    wants = [[ref["window"]["design_height"], ref["window"]["design_row"]], ref["window"].get("design_alt")]
    applied = [m for m, v in win.items() if v["window"] in wants]
    if win and not applied:
        lines.append("NOTE: no stored record of the 4K 24p/25p modes programs an open-gate window (%d rows from row %d, or %d from row %d): %s."
                     % (wants[0][0], wants[0][1], wants[1][0], wants[1][1], ", ".join("%s %d rows from %d" % (m, v["window"][0], v["window"][1]) for m, v in win.items())))
    elif applied:
        w = win[applied[0]]["window"]
        lines.append("The stored records of %s program the open-gate window: %d rows from row %d%s." % (", ".join(applied), w[0], w[1], " (the A6700 window, W5)" if w == wants[1] else ""))
    panel = (decoded.get("display") or {}).get("panel_types")
    if panel:
        lines.append("The rear panel reports type %d (%s). Please send this folder: it settles the ZV-E10 II's panel shape." % (panel["rear"], panel["rear_aspect"]))
    return lines


# ------------------------------------------------------------ the A7 IV runner, pointed at this camera

def known_answer(session, camera):
    want = (S3 / "DeviceInfo.xml").read_bytes()
    there, data = R.read(camera, R.KNOWN_PATH)
    if not there or data != want:
        raise c.StopTest("DeviceInfo.xml is not the file of the 1.02 update (%s); nothing else is sent"
                         % ("the camera returned no file" if not there else "%d bytes, SHA-256 %s" % (len(data), c.sha256(data)[:16])))
    session.say("Known-answer read: DeviceInfo.xml equals the 1.02 file (other bodies may have the same file: the helper itself checks which camera this is)")


def run_helper(data):
    """What loading the uploaded bytes gives on a model ZV-E10 II: the real AArch64 code in Unicorn if it is installed, else a canned text."""
    if WHICH in WRITE_STEPS:                        # the write libraries are emulated by helper_zve10m2/emu_zve10m2_write.py; here only the session flow is simulated
        text = "readcheck 1 level %s\neuid 0\n== level %s\nDONE: every site holds the target bytes (canned)\n== done, bytes written before this line: 0\n" % (step_level(WHICH), step_level(WHICH))
        return text.encode(), "canned"
    try:
        import emu_zve10m2
    except Exception:
        text = ("zve10m2read zve10m2read_v1 %s for ZV-E10M2 1.02; read-only\n== file /proc/version\nLinux (simulated)\n\n== end 18 bytes\n"
                "== panel types (3 = 3:2, 2 = 4:3, 1 = 16:9)\npanel rear 3 second 0\n== summary\nVERDICT READY (canned)\n== done\n" % WHICH)
        return text.encode(), "canned"
    r, text = emu_zve10m2.run(bytes(data))
    if r.bad:
        raise AssertionError("the emulated helper stopped: %s" % r.bad)
    return text.encode(), "emulated"


def make_sim(lib, files=None, fault=None):
    sim = _make_sim(lib, files, fault)
    if "/usr/share/pmbp/DeviceInfo.xml" not in (files or {}):
        sim.fs["/usr/share/pmbp/DeviceInfo.xml"] = (S3 / "DeviceInfo.xml").read_bytes()
    return sim


def use(which):
    """Point the runner's module state at one of this camera's libraries."""
    global WHICH
    WHICH = which
    name, sha = PINS[which]
    if not (S3 / name).is_file():
        raise SystemExit("%s is not in this kit%s. Nothing was sent." % (name, " (the write steps are not published yet)" if which in WRITE_STEPS else ""))
    R.LEVEL, R.DESIGN, R.LIB, R.LIB_SHA256 = LEVELS[which], "og4k_data_v1", S3 / name, sha
    R.check_result, R.known_answer, R.run_helper, R.make_sim = check_result, known_answer, run_helper, make_sim
    R.KNOWN_LIBS = known_libs()
    c.EXPECTED_FIRMWARE = FIRMWARE
    return R.library()


_make_sim = R.make_sim


def selftest(lib):
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    W, D = "SET_FILE2", "FILE_DELETE2"
    lp = R.LIB_PATH.decode()
    s, sim, stopped = R.simulate(lib, R.body_run)
    r = s.results.get("ct6", {})
    check(not stopped and not sim.unexpected and R.sent(s).count(W) == 1 and R.sent(s).count(D) == 1, "normal run: one write, one delete, nothing off the list")
    check(R.sent(s).index(D) < len(R.sent(s)) - 2 and R.sent(s)[-1] == "GET_FILE2", "normal run: the delete comes before the result is read")
    check(lp not in sim.fs and sim.loads == 1, "normal run: the library was loaded once and is gone afterwards")
    f = r.get("result", {}).get("s3", {})
    if WHICH in WRITE_STEPS:
        check(f.get("ok") and r["result"]["header_ok"], "normal run: the step's result is read as DONE")
    else:
        check(f.get("ready") and not f.get("identity_differs"), "normal run: the %s helper reports a stock 1.02 camera as READY" % sim.how)
        check(f.get("panel") == {"rear": 3, "second": 0}, "normal run: the panel-type line is read (rear 3 = 3:2 on the model)")
    if sim.how == "emulated":
        e = expected()
        check(len(f["coprocessor_sites"]) == len(e["cp_sites"]) and f["avcam"]["stock"] == f["avcam"]["spans"] == e["av_sites"]
              and f["libmpr"]["stock"] == f["libmpr"]["spans"] == e["lm_sites"] and f["encoder_state"] == "stock",
              "normal run: every coprocessor site, %d libmpr.so spans and %d av-cam.bin spans are reported, all stock" % (e["lm_sites"], e["av_sites"]))
        check(sum(1 for x in f["coprocessor_sites"] if x["name"].startswith("rawbuf_") and x["state"] == "STOCK") == 4,
              "normal run: the raw write buffer's four memory-manager words are reported STOCK")
        check({m: v for m, v in f.get("stored_records", {}).items() if m in DESIGN_MODES} == {m: "stock (NTSC)" for m in DESIGN_MODES},
              "normal run: the five stored records of the sensor step read as stock (NTSC)")
        if WHICH == "dump":
            d = f.get("decoded", {})
            ref = reference()
            check(d.get("matrix", {}).get("other_bytes_as_file") and all(v["applied"] == 0 and v["stock"] == v["of"] for v in d["matrix"]["steps"].values())
                  and len(d.get("stored_records", {})) == len(ref["mode_ids"]) and d.get("size_table"),
                  "dump: the pages decode (matrix, %d records, size table)" % len(ref["mode_ids"]))
            stock = [ref["window"]["stock_height"], ref["window"]["stock_row"]]
            check(all(d.get("design_mode_windows", {}).get(m, {}).get("window") == stock and d["design_mode_windows"][m]["state"] == "stock (NTSC)" for m in DESIGN_MODES),
                  "dump: the five design modes' records program the stock window (%d rows from row %d)" % tuple(stock))
            check(d.get("raw_write_buffer_words", {}).get("stock") == 4 and d["raw_write_buffer_words"]["new"] == 0, "dump: the raw write buffer's words decode as stock")
            dp = d.get("display", {})
            check(dp.get("screen_words") == {"stock": len(ref["screen_words"]), "new": 0, "other": 0} and "panel_types" in dp and dp.get("fit_16x9_picture")
                  and dp.get("frame_rectangles_16x9_picture"), "dump: the display pages decode (panel types, fit words, frame tables, the %d screen words)" % len(ref["screen_words"]))
    s, sim, stopped = R.simulate(lib, R.body_run, files={lp: b"someone else's"})
    check(stopped and W not in R.sent(s) and D not in R.sent(s), "a foreign libJit.so on the camera: stops, nothing written, nothing deleted")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp_wbshd/readcheck_result.txt": b"old"})
    check(stopped and W not in R.sent(s), "a result already on the RAM disk: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp/jbusy": b""})
    check(stopped and W not in R.sent(s), "/tmp/jbusy present: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/usr/share/pmbp/DeviceInfo.xml": b"<other camera/>"})
    check(stopped and len(R.sent(s)) == 2, "another DeviceInfo.xml: stops after the known-answer read")
    s, sim, stopped = R.simulate(lib, R.body_run, fault="load")
    check(stopped and R.sent(s).count(D) == 1 and lp not in sim.fs, "a camera that cannot load the library: it is still deleted")
    # a library an earlier session left on the service partition (the FX3 kit's fix, 2026-11-26): one of this kit's, or one of another kit (EARLIER_LIBS: none known)
    other = next((S3 / name).read_bytes() for k, (name, sha) in PINS.items() if k != WHICH and (S3 / name).is_file())
    lefts = [(other, "another library of this kit")]
    if EARLIER_LIBS:
        lefts.append((None, "a library of another kit"))
    for left, what in lefts:
        if left is None:                              # a library of another kit is not in this kit: its hash is known, its bytes are stood in for
            left = b"stand-in for another kit's library"
            saved = dict(R.KNOWN_LIBS)
            R.KNOWN_LIBS[c.sha256(left)] = next(iter(EARLIER_LIBS.values()))
        else:
            saved = None
        try:
            s, sim, stopped = R.simulate(lib, R.body_run, files={lp: left})
            names, lr = R.sent(s), s.results["ct6"].get("leftover_removed") or {}
            check(not stopped and not sim.unexpected and names.count(D) == 2 and names.count(W) == 1 and names.index(D) < names.index(W) and lp not in sim.fs
                  and sim.loads == 1 and lr.get("gone") and lr.get("sha256") == c.sha256(left) and s.results["ct6"]["library_on_camera_after"] is False,
                  "%s left on the camera: deleted first, then the normal run (one write, loaded once, gone afterwards)" % what)
        finally:
            if saved is not None:
                R.KNOWN_LIBS.clear()
                R.KNOWN_LIBS.update(saved)
    s, sim, stopped = R.simulate(lib, R.body_run, files={lp: other}, fault="sticky")
    check(stopped and W not in R.sent(s) and R.sent(s).count(D) == 1 and sim.fs.get(lp) == other, "a left library the camera will not delete: stops, nothing written")
    named = b"a file named with --remove-library"
    saved = dict(R.KNOWN_LIBS)
    try:
        R.KNOWN_LIBS[c.sha256(named)] = "the file named with --remove-library"
        s, sim, stopped = R.simulate(lib, R.body_run, files={lp: named})
        check(not stopped and R.sent(s).count(D) == 2 and R.sent(s).count(W) == 1 and lp not in sim.fs, "--remove-library with the file's SHA-256: deleted, then the normal run")
        s, sim, stopped = R.simulate(lib, R.body_run, files={lp: named + b"!"})
        check(stopped and W not in R.sent(s) and D not in R.sent(s) and c.sha256(named + b"!") in stopped, "--remove-library with another SHA-256: stops, nothing deleted, the file's SHA-256 is shown")
    finally:
        R.KNOWN_LIBS.clear()
        R.KNOWN_LIBS.update(saved)
    s, sim, stopped = R.simulate(lib, R.body_remove_only, files={lp: other})
    check(not stopped and R.sent(s).count(D) == 1 and W not in R.sent(s) and lp not in sim.fs and s.results["ct6"]["library_on_camera_after"] is False,
          "--remove-only: deletes another step's library of this kit too, writes nothing")
    s, sim, stopped = R.simulate(lib, R.body_remove_only, files={lp: b"someone else's"})
    check(stopped and D not in R.sent(s) and lp in sim.fs, "--remove-only: leaves a file that is none of this kit's")
    if WHICH == "dump":
        for what in restart_selftest():
            check(True, what)
    check(set(EARLIER_LIBS) <= set(R.KNOWN_LIBS) and all(sha in R.KNOWN_LIBS for _, sha in PINS.values()) and not set(EARLIER_LIBS) & {sha for _, sha in PINS.values()},
          "every library of this kit (%d) is one a run may delete" % len(PINS))
    check(len(R.refusals(lib)) == 15, "the guard refuses the 15 listed packets (changed library, other paths, backup, flash and debug writes ...)")
    return done


def restart_selftest():
    """The reading of a restart, on made-up logs, facts and saved sessions (nothing of a tester's). Returns the lines that passed."""
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    start, again = "\n\n\n\n\nInitialize kprint log @ 0x000E0000\nFirmVer: made up\n", "\n\nDetect & keep kprint log @ 0x000E0000\nFirmVer: made up\n"

    def crash(ticks, frames, pc=OWN_STOP[1], task=OWN_STOP[0]):
        return ("Snapshot Debug Image Saved\n\n[register dump]\nr0: 0x00000000  r1: 0x01615ab4\nr8: 0x00000000  r9: 0x%08x r10: 0x00000000  fp: 0x%08x\n"
                "ip: 0x00000000  sp: 0x00000000  lr: 0x00481c09  pc: 0x%08x\n\n[stack dump]\n0x02c6ff40: 0x00000000\n\n[current task]\n"
                "Running Task: %s (tid:0x000000aa)\n\n[Exception Syndrome]\ncause: 4(data abort)\n" % (ticks, frames, pc, task))

    def log(text):
        raw = text.encode("latin-1")
        return (b"GOLK" + struct.pack("<II", len(raw) - 4, 0) + raw).ljust(KEPT_LOG_BYTES, b"\xff")

    k = kept_log(log(start))
    check(k == {"started_again": 0, "crash_records": []} and kept_log(b"\xff" * KEPT_LOG_BYTES) is None and kept_log(None) is None,
          "kept log: a cold start holds no crash record; no log there reads as none")
    k = kept_log(log(start + crash(200000000, 5994) + again + crash(400000000, 9590) + again))
    r = k["crash_records"]
    check(k["started_again"] == 2 and len(r) == 2 and all(x["own_stop"] and x["cause"] == "data abort" for x in r)
          and [(x["seconds"], x["frame_rate"]) for x in r] == [(100.0, 59.9), (200.0, 48.0)], "kept log: two crash records, each with its time after the start and its frame rate")
    r = kept_log(log(start + crash(2000000, 90000) + again + crash(200000000, 5994, pc=0x00123456) + again))["crash_records"]
    check(r[0]["own_stop"] and "seconds" not in r[0] and not r[1]["own_stop"] and "seconds" not in r[1], "kept log: a wrapped time stamp gives no time; another crash is not taken for the camera's own stop")
    site = lambda state, name="cell00": {"name": name, "state": state}
    facts = lambda states, enc="stock", **dec: {"coprocessor_sites": [site(x) for x in states] + [site("OTHER (not counted: filled at run time)", "stored_record_0x8c0")],
                                                "encoder_state": enc, "stored_records": {"0x8c0": "stock (NTSC)"}, "decoded": dec}
    step = lambda k, ok=True: {"step": k, "ok": ok}
    run = lambda steps, what="apply": ("CT6_x", {"started_utc": "20261224T050000Z", "results": {"what": what, "one_session": {"steps": steps}}})
    applied = newest_applied([("CT6_y", {"results": {"which": "dump", "ct6": {"result": {"s3": {}}}}}), run([step("check"), step("L13"), step("L5")])])
    check(applied and applied["steps"] == ["L13", "L5"] and newest_applied([run([step("L20"), step("L6")], "putback"), run([step("L13")])]) is None
          and newest_applied([run([step("check"), step("L13", False)]), run([step("check"), step("UC16")])]) is None and newest_applied([]) is None,
          "saved sessions: the newest run that applied steps is found; a put back after it, or no DONE step, counts as none")
    now = 1798088580.0                                                                  # 2026-12-24 05:03:00 UTC: three minutes after the made-up run
    one = kept_log(log(start + crash(200000000, 5994) + again))
    text = "\n".join(what_it_says(facts(["STOCK"] * 3, kept_log=one), applied, now))
    check("Nothing of this kit is in place" in text and "apply: L13 L5; started 3 minutes before this" in text and "RESTARTED BY ITSELF" in text and "a stills view" in text,
          "everything stock after a run that ended DONE, and a crash record: the text says that the camera restarted by itself")
    text = "\n".join(what_it_says(facts(["STOCK"] * 3, kept_log=kept_log(log(start))), applied, now))
    check("started again since" in text and "holds no crash" in text and "BY ITSELF" not in text, "the same without a crash record: no claim that it restarted by itself")
    text = "\n".join(what_it_says(facts(["STOCK"] * 3), None, now))
    check("Nothing of this kit is in place" in text and "started again" not in text, "everything stock and no run before it: no restart is claimed")
    text = "\n".join(what_it_says(facts(["TARGET", "TARGET", "STOCK"], "4K open gate applied (L19, 3840x2560)", kept_log=one), applied, now))
    check("2 of 3 places" in text and "started again since" not in text and "1 crash record" in text, "the open gate in place: said so, and an older crash record is still shown")
    text = "\n".join(what_it_says(facts(["STOCK"] * 3, "5.76K open gate applied (K19, 5760x3840)"), applied, now))
    check("MIXED STATE" in text and "Unplug USB" in text, "the camera core at stock and the encoder side not: a mixed state, with the way out")
    text = "\n".join(what_it_says(facts(["STOCK"], saved_settings={"units": 3, "flag": 0x40}), None, now))
    check("saved 5.7K setting" in text and "--no-vdseq-panic" in text and "saved" not in "\n".join(what_it_says(facts(["STOCK"], saved_settings={"units": 0, "flag": 0}), None, now)),
          "the two values the camera saves: named when they are set, silent when they are the camera's own")
    say_mode = lambda mode: "\n".join(what_it_says(facts(["STOCK"], live_mode=mode, saved_settings={"units": 0, "flag": 0}), None, now))
    check("0x8c0, one of the five" in say_mode(0x8C0) and "Scaler-unit byte (0x015ff090): 0." in say_mode(0x8C0) and "0x820, not one of the five" in say_mode(0x820)
          and "drive mode" not in say_mode(0), "the live drive mode: named, with whether the kit changes it, and the scaler-unit byte")
    return done


def report(session, facts, which):
    f = facts["s3"]
    if which in WRITE_STEPS:
        lines = ["ZV-E10 II 1.02 step %s: %s" % (which, f["what"]), "OUTCOME: %s" % f["outcome"], str(f["outcome_line"])]
        if f.get("timing_variant"):
            lines.append(f["timing_variant"])
        lines += ["  " + ln for ln in f["problem_lines"]]
        session.save_bytes("zve10m2_report.txt", ("\n".join(lines) + "\n").encode())
        for ln in lines:
            session.say(ln)
        return
    lines = ["ZV-E10 II 1.02 %s, %s" % (which, time.strftime("%Y-%m-%d %H:%M:%S")), f["header"], f["verdict"],
             "identity: %d same, %d differ" % (f["identity_same"], f["identity_differs"]),
             "kernel: %s" % f["kernel_version"], "command line: %s" % f["kernel_command_line"],
             "encoder side: %s" % f["encoder_state"]]
    alone = getattr(session, "step", None) is None                      # not the check at the start of an apply's one session (one_session.StepSession)
    words = what_it_says(f, newest_applied(saved_manifests())) if alone else []
    if words:
        lines += ["WHAT THIS SAYS:"] + ["  " + w for w in words]
    head = len(lines)
    for s in f["coprocessor_sites"]:
        lines.append("  coprocessor %-22s %s len %-4d %s%s" % (s["name"], s["address"], s["length"], s["state"], "" if s["shown"] is None else "  (" + s["shown"] + ")"))
    lines.append("stored records: " + ", ".join("%s %s" % kv for kv in f.get("stored_records", {}).items()))
    lines += ["  " + ln for ln in f["avcam_guards"]]
    lines.append("  libmpr.so spans: %(spans)d, %(stock)d stock, %(other)d in no known state; av-cam.bin spans: " % f["libmpr"] + "%(spans)d, %(stock)d stock, %(other)d in no known state" % f["avcam"])
    for step, v in f["encoder_designs"].items():
        lines.append("  %-4s %-28s %s (%d of %d spans hold its bytes)" % (step, v["design"], v["state"], v["spans_holding_it"], v["of"]))
    p = f.get("panel")
    lines.append("panel types: " + ("rear %d (%s), second %d" % (p["rear"], PANEL_NAMES.get(p["rear"], "unknown"), p["second"]) if p else "not read")
                 + ("" if not p or p["rear"] == 3 else "  !! the rear panel is not the expected 3 (3:2): the apply does not send the screen step S16; use --no-screen and report this"))
    lines += ["problem lines:"] + ["  " + ln for ln in f["problem_lines"]] if f["problem_lines"] else ["no problem lines"]
    d = f.get("decoded")
    if d:
        sr = d.get("sensor_registers")
        if sr:
            lines.append("sensor register shadow: closest matrix column %d (%d of %d rows equal; columns with the same score %s; modes %s); the sensor steps' rows in that column: %s"
                         % (sr["closest_column"], sr["rows_equal_per_column"][sr["closest_column"]], sr["rows"], sr["columns_with_the_same_score"], ", ".join(sr["modes_using_it"]),
                            "; ".join("%s %d stock, %d applied of %d" % (k, v["stock"], v["applied"], v["of"]) for k, v in sr["design_rows"].items()) or "none"))
        mx = d.get("matrix")
        if mx:
            lines.append("register matrix: every other byte as the file: %s; %s" % (mx["other_bytes_as_file"], "; ".join("%s cells %d stock, %d applied of %d" % (k, v["stock"], v["applied"], v["of"])
                                                                                                                 for k, v in mx["steps"].items())))
        zero = [m for m, v in d.get("stored_records", {}).items() if v["all_zero"]]
        same = [m for m, v in d.get("stored_records", {}).items() if not v["bytes_differing_from_emulation"]]
        systems = sorted({v["closest_emulation"] for v in d.get("stored_records", {}).values()})
        lines.append("stored drive-parameter records: %d read, %d equal to the emulated ones (%s), %d all zero" % (len(d.get("stored_records", {})), len(same), "/".join(systems), len(zero)))
        for m, v in d.get("design_mode_windows", {}).items():
            lines.append("  mode %s: %s; window %d rows from row %d, %d phase-detect rows, sampling %s" % (m, v["state"], v["window"][0], v["window"][1], v["pdaf_rows"], v["sampling_ratio"]))
        if d.get("size_table"):
            lines.append("movie size table: " + "; ".join("%dx%d id %#x" % tuple(r) for r in d["size_table"]))
        for key, text in (("raw_write_buffer_words", "raw write buffer words (memory manager)"), ("output_words", "output-size word"), ("k16_words", "5.76K coprocessor words")):
            if d.get(key):
                lines.append("%s: %d stock, %d applied, %d other (%s)" % (text, d[key]["stock"], d[key]["new"], d[key]["other"], " ".join(d[key]["held"])))
        dp = d.get("display")
        if dp:
            lines.append("display (what the screen step changes):")
            if "panel_types" in dp:
                t = dp["panel_types"]
                lines.append("  panel types: rear %d (%s), second %d (%s)" % (t["rear"], t["rear_aspect"], t["second"], t["second_aspect"]))
            if "fit_16x9_picture" in dp:
                lines.append("  a 16:9 picture, fit words (3 letterbox, 0 fill): %s" % ", ".join("%s %d" % kv for kv in dp["fit_16x9_picture"].items()))
            if "screen_words" in dp:
                lines.append("  screen step words: %(stock)d stock, %(new)d applied, %(other)d other" % dp["screen_words"])
            for t, rw in dp.get("frame_rectangles_16x9_picture", {}).items():
                lines.append("  frame table %s: %s" % (t, ", ".join("%s %s" % kv for kv in rw.items())))
        vd = d.get("vdseq_diag")
        if vd:
            lines.append("CAM_VD_SEQUENCE diagnostic pages (raw 4 KB bins saved as cp_vdseq*.bin):")
            if "code_pages_sha256" in vd:
                lines.append("  code pages sha256: " + ", ".join("%s %s" % (a, h[:16]) for a, h in vd["code_pages_sha256"].items()))
            if "code_0x481bf0_64b" in vd:
                lines.append("  code 0x00481bf0..0x00481c2f: %s" % vd["code_0x481bf0_64b"])
            if "data_0x1615aa0" in vd:
                lines.append("  data [0x01615ab0]=%s [0x01615ab4]=%s (0x01615aa0..: %s)" % (vd["r5_0x1615ab0"], vd["r1_0x1615ab4"], " ".join(vd["data_0x1615aa0"])))
            if "data_0x1616270" in vd:
                lines.append("  data [0x01616284]=%s (0x01616270..: %s)" % (vd["stack_0x1616284"], " ".join(vd["data_0x1616270"])))
            if "ctx_0x1325cf8" in vd:
                lines.append("  ctx  0x01325cf8..: %s" % " ".join(vd["ctx_0x1325cf8"]))
    if "main_log_lines" in f:
        lines.append("main-processor log: %d lines copied (in the result file)" % f["main_log_lines"])
    session.save_bytes("zve10m2_report.txt", ("\n".join(lines) + "\n").encode())
    for ln in lines[:7] + lines[head:head + 2] + lines[-6:]:
        session.say(ln)
    if words:
        session.say("")
        for ln in lines[7:head]:
            session.say(ln)


def saved_manifests():
    """The saved sessions of this kit, newest first: (folder name, manifest). A session still running has none."""
    root = c.PRIVATE_ROOT
    if not root.is_dir():
        return
    for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True):
        try:
            man = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
        except (OSError, ValueError):
            continue
        if isinstance(man, dict):
            yield folder.name, man


def last_saved_sha():
    """The SHA-256 of the result the newest saved session of this kit fetched, or None."""
    for _, man in saved_manifests():
        try:
            return man["results"]["ct6"]["result"]["sha256"]
        except (KeyError, TypeError):
            continue
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", choices=sorted(PINS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--remove-only", action="store_true")
    ap.add_argument("--clear-result", metavar="SHA256", help="first delete the result file of an earlier run from the RAM disk, only if its SHA-256 is this")
    ap.add_argument("--remove-library", metavar="SHA256", help="a libJit.so left on the camera's service partition that is none of this kit's: delete it first, "
                                                               "only if its SHA-256 is this (a library of this kit is deleted without being named)")
    ap.add_argument("--firmware-shown")
    ap.add_argument("--writes-memory", action="store_true", help="needed for a write step (%s): it changes the running camera's memory" % ", ".join(k for k in WRITE_STEPS if k not in WITHDRAWN))
    a = ap.parse_args()
    if a.which in WITHDRAWN and not (a.dry_run or a.selftest):
        raise SystemExit("%s was withdrawn in kit 0.5: %s. To clear that flag: a put back with --no-vdseq-panic (README, The withdrawn freeze option). Nothing was sent."
                         % (a.which, WITHDRAWN[a.which]))
    if a.which in WRITE_STEPS and a.go and not (a.dry_run or a.selftest) and not a.writes_memory:
        raise SystemExit("%s is a write step: %s. It needs --writes-memory as well. Use zve10m2_apply.py. Nothing was sent." % (a.which, WRITE_STEPS[a.which][2]))
    if a.remove_library:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", a.remove_library):
            raise SystemExit("--remove-library takes the 64 hexadecimal digits of the file's SHA-256 (the stopped run prints them). Nothing was sent.")
        EXTRA_LIBS[a.remove_library.lower()] = "the file named with --remove-library"
    lib = use(a.which)
    if a.dry_run or a.selftest:
        if a.selftest:                              # --dry-run and --selftest win over --go (the launchers always pass --go): nothing is sent
            for line in selftest(lib):
                print("PASS  " + line)
            print("all checks passed; nothing was sent to any device")
        else:
            print("\n".join(R.dry_run_lines(lib)))
        return
    if not a.go or a.firmware_shown != FIRMWARE:
        raise SystemExit("A live run needs --go and --firmware-shown %s (the version the camera's menu shows). Nothing was sent." % FIRMWARE)
    R.refusals(lib)
    selftest(lib)                                   # the flow must pass on the simulated camera on the day, before the real one
    import ct1_stage2_service as service
    # A result left on the RAM disk by the run before stops a new run. Without --clear-result the newest result saved on this PC is named: the
    # runner deletes the camera's file only if its SHA-256 is that one, i.e. only a result already here.
    R.CLEAR_SHA = a.clear_result or last_saved_sha()
    body = R.body_remove_only if a.remove_only else R.body_run
    with c.Session("remove_only" if a.remove_only else "zve10m2_%s" % a.which, test="CT6") as session:
        session.results.update(firmware_shown_on_camera=a.firmware_shown, model=MODEL, which=a.which, library_sha256=PINS[a.which][1],
                               pc={"platform": platform.platform(), "python": sys.version.split()[0]})
        inner = service.connect(session)
        try:
            R.service_session(session, inner, lambda cam: body(session, cam, lib), lib)
            facts = session.results.get("ct6", {}).get("result")
            if facts and not a.remove_only:
                pages = facts.pop("_pages", {})
                for addr, (name, blob) in sorted(pages.items()):
                    session.save_bytes("cp_%s_%08x.bin" % (name, addr), blob)
                report(session, facts, a.which)
        finally:
            time.sleep(3)
            c.print_pnp(session, "after the stop request")
            out = session.results.get("ct6", {})
            print("Library sent: %s. On the camera now: %s." % (
                "yes" if out.get("library_sent") else "no",
                {False: "no (confirmed)", True: "YES", None: "not sent" if not out.get("library_sent") and not a.remove_only else "UNKNOWN"}[out.get("library_on_camera_after")]))
            lr = out.get("leftover_removed")
            if lr:
                print("A library an earlier session had left on the camera (%s) was %s." % (lr["name"], "deleted first" if lr["gone"] else "NOT deleted: it is still there"))
            if a.which in WRITE_STEPS:
                print("This was a WRITE step. A cold boot (USB unplugged, battery out for 10 seconds) undoes it%s. The power switch alone can leave a mixed state (issue 6): keep the camera on between steps."
                      % (", but this step's flag is one the camera SAVES: README, The withdrawn freeze option" if a.which == "P17" else ""))
            else:
                print("Nothing on the camera was changed. Unplug and replug the USB cable before another run; a cold boot (battery out) clears the result file.")


if __name__ == "__main__":
    main()
