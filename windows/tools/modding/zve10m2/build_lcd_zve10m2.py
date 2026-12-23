# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Design lcdfill_zve10m2_v1: the ZV-E10 II 1.02 rear screen (a 3:2 panel) shows the open-gate live view at 3:2 with the focus
frames. ZV-E10 II port, 2026-11-30; notes: modding/ZVE10M2_PORT_SCREEN.md.

  work\\venv\\Scripts\\python.exe -I -B build\\build_lcd_zve10m2.py   writes modding/designs/lcdfill_zve10m2_v1.json and
                                                                    evidence/zve10m2/screen/lcd_regions_zve10m2.json (helper region file)

The open-gate live view is a 16:9 frame (picture aspect code 2) holding the taller sensor area squeezed vertically, as on the A7 IV.
Every fact below is asserted against cpapp-b.bin 1.02 (loaded at 0x108000); all words are in the file and are changed in coprocessor
RAM only.

Which display code: the A7C II 2.01's VDF block, moved, with an FX3-form de-squeeze calculator; NOT the A6700's or the FX30's.
  - fit-mode function 0x1e03fc with its word tables: the A7 IV's 0x1e4b78 byte for byte (0x94 bytes, the only copy; A6700 0x1f5f48,
    A7C II 0x1f8ef8). The table of a 16:9 picture is 0x1e044c = 3, 3, 0, 0, 0, 2 for panel codes 0..5. The word for panel code 1 (3:2):
        0x1e0450   3 (letterbox) -> 0 (fill)                         = the A7 IV's working lcdfill word 0x1e4bcc (F791)
  - picture-ratio function 0x1e0738: the A6700's 0x1f6170 / A7C II's 0x1f9120 (the A7S III instruction form, 16:9 constants
    `moveq.w lr, #9` / `it eq; moveq r0, #16` at 0x1e076c / 0x1e0770); with fit 0 it gives the whole output.
  - layout 0x1e083c (= ratio + 0x104, as on the A7C II): fit, the forced-letterbox test (0x68c2d6 -> 0x6a1424: only 1920 x 816 and
    3840 x 1632 pictures), then the de-squeeze switch 0x6a1488 (the A7C II's 0x6e3134 form, object slot 0x798: byte 0 nonzero and
    byte 1 == 1) choosing the calculator 0x1e0624 (the FX30's 0x1e2f10 form, codes 1..4; only its code-3 constants and two stack
    offsets differ) or the ratio function.
  - NO De-Squeeze Display setting on this body: appFw.so 1.02 has no PRM_setting_de_squeeze_disp (only the shared EXTERN_* names, as
    the A6700), and no menu row or leaf holds the De-Squeeze texts (their ids 0x21c60df / e4 / e5 / e6 appear in no word of appFw.so).
    So the switch is never on from the menu and this design has no de-squeeze words (the FX2's lcd32dsq form does not apply).
  - The frame widgets: TWO rectangle tables (no cpActAfWindowRemoteSend, as the A6700 / ZV-E1), each the A7C II's five-column table
    byte for byte (3 rows x 5 aspect columns x (x, y, w, h) u16 on a 640 x 480 grid):
        cpActAfWindow       check 0x128530 (table formed at 0x128644), column table 0xc44960 (model aspect at +0x1e58)
        cpActTrackingFrame  check 0x129468 (table formed at 0x1295ca), the same column table (model aspect from 0x60ee9e)
    Row 1 (rear output on a 3:2 panel), column 3 (16:9): (0, 38, 640, 404) -> (0, 0, 640, 480):
        0xe37658 / 0xe3765c  and  0xe376d0 / 0xe376d4
Panel shape: a byte the camera sets at start-up. Rear: RAM 0x16d7b48 ([0x16d7b2c + 0x1c], read by 0x670fc8; >= 4 counts as 1); second
output 0x16d7c78 ([0x16d7c5c + 0x1c], 0x670fda; >= 2 counts as 2). Type -> panel code (0x1e108c, tables 0x1e1130 and 0xc94d28):
3 -> 1 (3:2), 2 -> 0 (4:3), 1 -> 2 (16:9). Sony gives the ZV-E10 II's monitor as 3.0-type, 1,036,800 dots = 720 x 480 x 3 (3:2); the body
has no viewfinder. Not read on a camera.
While applied, every 16:9 picture on the rear screen is stretched to 3:2 (other movie formats and 16:9 playback look wrong there until the
step is put back). Checked by build/emu_lcd_zve10m2.py (Unicorn, the ZV-E10 II's own functions). Nothing here talks to a camera.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import locate_file  # noqa: E402

B, BUILD, NAME = 0x108000, "zve10m2_102", "lcdfill_zve10m2_v1"
FX = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
A4 = locate_file.locate("a7iv_602", "cpapp-b.bin").read_bytes()
C2 = locate_file.locate("a7c2_201", "cpapp-b.bin").read_bytes()
A67 = locate_file.locate("a6700_200", "cpapp-b.bin").read_bytes()
APP = locate_file.locate(BUILD, "appFw.so").read_bytes()
SHA = "99a1d5ac2f1c873cb560cdb8983c9f001fcdf3efbc1f0b68a323fbfb86f7331c"
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
fx = lambda a, n: FX[a - B:a - B + n]
a4 = lambda a, n: A4[a - B:a - B + n]
c2 = lambda a, n: C2[a - B:a - B + n]

FIT_FN, FIT_TABLE, FIT_SITE, A4_FIT_FN, FIT_LEN = 0x1E03FC, 0x1E044C, 0x1E0450, 0x1E4B78, 0x94
RATIO_FN, RATIO_END, LAYOUT_FN, CALC_FN, ON_CHECK, FORCE_FN, FORCE_TEST = 0x1E0738, 0x1E083C, 0x1E083C, 0x1E0624, 0x6A1488, 0x68C2D6, 0x6A1424
C2_RATIO_FN, A67_RATIO_FN, FX30_CALC = 0x1F9120, 0x1F6170, 0x1E2F10
PANEL_BY_TYPE, PANEL_T1, PANEL_T2 = 0x1E108C, 0x1E1130, 0xC94D28
PANEL_TYPE_REAR, PANEL_TYPE_SECOND = 0x16D7B48, 0x16D7C78
COLTAB = 0xC44960
# (name, table, check function, where the check forms the table's address, the A7C II's table)
TABLES = (("cpActAfWindow (focus area frames)", 0xE37618, 0x128530, 0x128644, 0xEC4310),
          ("cpActTrackingFrame (tracking and face frames)", 0xE37690, 0x129468, 0x1295CA, 0xEC4400))
ROWS, COLS, COL_169 = 3, 5, 3
TABLE_LEN = 8 * ROWS * COLS
RECT_169 = {0: (0, 60, 640, 360), 1: (0, 38, 640, 404), 2: (0, 60, 640, 360)}
RECT_FILL = (0, 0, 640, 480)
rect = lambda r: struct.pack("<4H", *r)
entry = lambda t, row, col=COL_169: t + 8 * (COLS * row + col)
REGIONS = ROOT / "evidence/zve10m2/screen/lcd_regions_zve10m2.json"


def insn(a, n=4):
    i = next(MD.disasm(fx(a, n), a), None)
    return (i.mnemonic, i.op_str) if i else None


def movw_movt(addr):
    i = list(MD.disasm(fx(addr, 24), addr))
    assert i[0].mnemonic == "movw", (hex(addr), i[0].mnemonic)
    rd, lo = i[0].op_str.split(", #")
    hi = next(x for x in i[1:] if x.mnemonic == "movt" and x.op_str.startswith(rd + ","))
    return int(hi.op_str.split("#")[1], 16) << 16 | int(lo, 16)


def calls(a, n):
    return ["%s %s" % (i.mnemonic, i.op_str) for i in MD.disasm(fx(a, n), a) if i.mnemonic in ("bl", "b.w")]


def shape(img, a, n):
    """mnemonics and operands with branch targets masked (relinked code compares equal)"""
    return [(i.mnemonic, "" if i.mnemonic.startswith(("b", "cb", "adr")) else i.op_str) for i in MD.disasm(img[a - B:a - B + n], a)]


def check_context():
    """Facts the design rests on, each read from the ZV-E10 II 1.02 image (and the A7 IV / A7C II / A6700 images where they are the reference)."""
    assert hashlib.sha256(FX).hexdigest() == SHA
    facts = {}
    # the fit function and tables: the A7 IV's, the only copy; the 16:9 table and how it is read
    assert fx(FIT_FN, FIT_LEN) == a4(A4_FIT_FN, FIT_LEN) and FX.count(fx(FIT_FN, FIT_LEN)) == 1
    assert struct.unpack("<6I", fx(FIT_TABLE, 24)) == (3, 3, 0, 0, 0, 2)
    assert fx(0x1E0424, 10) == bytes.fromhex("062a" "ecd2" "08a0" "50f82200")            # cmp r2, #6; bhs; adr r0, table; ldr.w r0, [r0, r2, lsl #2]
    assert insn(0x1E0428, 2) == ("adr", "r0, #0x20") and ((0x1E0428 + 4) & ~3) + 0x20 == FIT_TABLE
    # the ratio function: the A7C II's / A6700's (A7S III form), instruction for instruction with branches masked; its 16:9 constants
    assert shape(FX, RATIO_FN, 0x100) == shape(C2, C2_RATIO_FN, 0x100) == shape(A67, A67_RATIO_FN, 0x100)
    assert fx(0x1E076A, 10) == bytes.fromhex("08bf" "4ff0090e" "08bf" "1020") and FX.count(bytes.fromhex("4ff0090e08bf1020")) == 1
    # the layout: fit, the forced-letterbox test, the de-squeeze switch, then the calculator or the ratio function
    got = calls(LAYOUT_FN, 0x300)
    for t in (FIT_FN, FORCE_FN, ON_CHECK, CALC_FN, RATIO_FN):
        assert "bl #%#x" % t in got, hex(t)
    facts["layout_calls"] = [hex(t) for t in (FIT_FN, FORCE_FN, ON_CHECK, CALC_FN, RATIO_FN)]
    assert "bl #%#x" % FORCE_TEST in calls(FORCE_FN, 0x64)                                     # 0x68c2d6 -> 0x6a1424 (A6700 0x6ba32a -> 0x6cecca)
    assert fx(FORCE_TEST + 0x10, 4) == bytes.fromhex("b1f54c7f") and fx(FORCE_TEST + 0x16, 4) == bytes.fromhex("b2f5f06f")      # 0x330, 0x780
    assert fx(FORCE_TEST + 0x22, 4) == bytes.fromhex("b1f5cc6f") and fx(FORCE_TEST + 0x28, 4) == bytes.fromhex("b2f5706f")      # 0x660, 0xf00
    # the de-squeeze switch reads object slot 0x798: byte 0 nonzero and byte 1 == 1 -> on (the A7C II's form with its slot 0x778)
    oc = [(i.mnemonic, i.op_str) for i in MD.disasm(fx(ON_CHECK, 0x80), ON_CHECK)]
    assert oc.count(("ldr.w", "r1, [r0, #0x798]")) == 2 and ("ldrb", "r0, [r0, #1]") in oc and ("cmp", "r4, #0x17") in oc
    # the calculator: the FX30's 0x1e2f10 form (codes 1..4 by tbb); the same instructions except the slot (0x798 / 0x758), two stack offsets
    # and code 3's constants (FX30 15/44 and 225/704 -> 5/16 and 75/256 here)
    fz = locate_file.locate("fx30_601", "cpapp-b.bin").read_bytes()
    zc, fc = [(i.mnemonic, i.op_str) for i in MD.disasm(fx(CALC_FN, 0x114), CALC_FN)], [(i.mnemonic, i.op_str) for i in MD.disasm(fz[FX30_CALC - B:FX30_CALC - B + 0x114], FX30_CALC)]
    assert [m for m, _ in zc] == [m for m, _ in fc] and len(zc) == len(fc)
    diff = [(k, zc[k], fc[k]) for k in range(len(zc)) if zc[k][1] != fc[k][1] and not zc[k][0].startswith(("b", "cb"))]
    assert [d[1] for d in diff] == [("ldr.w", "sb, [r7, #0x14]"), ("ldr.w", "r1, [r0, #0x798]"), ("ldr.w", "r8, [r7, #0x10]"), ("mov.w", "sl, #0x4b"),
                                    ("mov.w", "r5, #0x100"), ("mov.w", "sl, #5"), ("movs", "r5, #0x10"), ("ldr", "r0, [r7, #0x18]"),
                                    ("ldr.w", "r1, [r0, #0x6c8]")], diff
    facts["calculator_vs_fx30"] = [{"insn": k, "zve10m2": "%s %s" % z, "fx30": "%s %s" % f} for k, z, f in diff]
    # no De-Squeeze Display setting in appFw.so 1.02, and the De-Squeeze texts are used by no word of it
    assert b"PRM_setting_de_squeeze_disp" not in APP and b"setting_de_squeeze_disp" not in APP and b"EXTERN_VAL_DE_SQUEEZE_DISP_" in APP
    for tid in (0x21C60DF, 0x21C60E4, 0x21C60E5):
        assert struct.pack("<I", tid) not in APP, hex(tid)
    facts["no_desqueeze_setting"] = "appFw.so 1.02: no PRM_setting_de_squeeze_disp; the texts 0x21c60df/e4/e5 are in no word of the file"
    # panel code: rear type byte [0x16d7b2c + 0x1c] (>= 4 -> 1), second [0x16d7c5c + 0x1c] (>= 2 -> 2); type -> code through two tables
    c = calls(PANEL_BY_TYPE, 0x40)
    assert "bl #0x670fc8" in c and "bl #0x670fda" in c
    assert movw_movt(0x670FC8) == PANEL_TYPE_REAR - 0x1C and fx(0x670FD0, 8) == bytes.fromhex("007f" "0428" "28bf" "0120")
    assert movw_movt(0x670FDA) == PANEL_TYPE_SECOND - 0x1C and fx(0x670FE2, 8) == bytes.fromhex("007f" "0228" "28bf" "0220")
    t1, t2 = struct.unpack("<4I", fx(PANEL_T1, 16)), struct.unpack("<3I", fx(PANEL_T2, 12))
    assert insn(0x1E10C2, 2) == ("adr", "r1, #0x6c") and ((0x1E10C2 + 4) & ~3) + 0x6C == PANEL_T1 and movw_movt(0x1E10C8) == PANEL_T2
    assert [t2[t1[k]] for k in (1, 2, 3)] == [2, 0, 1]
    facts["panel_code_by_type"] = {"1": 2, "2": 0, "3": 1}
    # two frame tables of 3 rows x 5 columns, each the A7C II's table byte for byte; each check forms its table and the column table
    assert b"cpActAfWindowRemoteSend" not in FX and b"cpActAfWindow" in FX and b"cpActTrackingFrame" in FX
    assert FX.count(rect(RECT_169[1])) == 2
    for name, t, chk, mv, tc2 in TABLES:
        assert fx(t, TABLE_LEN) == c2(tc2, TABLE_LEN), name
        for r in range(ROWS):
            assert fx(entry(t, r), 8) == rect(RECT_169[r]), (name, r)
        assert movw_movt(mv) == t, name
    assert fx(0xE37618, TABLE_LEN) == fx(0xE37690, TABLE_LEN) and fx(0xE37690 + TABLE_LEN, 8) != fx(0xE37618 + TABLE_LEN, 8)
    assert movw_movt(0x128634) == COLTAB and movw_movt(0x1295BA) == COLTAB
    assert struct.unpack("<8I", fx(COLTAB, 32)) == (2, 1, 0, 3, 0, 3, 0, 4)
    assert fx(0x128648, 4) == bytes.fromhex("00eb8000") and fx(0x128650, 8) == bytes.fromhex("02ebc000" "30f93120")    # row x 40 + column x 8
    assert fx(0x1295CE, 4) == bytes.fromhex("05eb8501") and fx(0x1295D6, 8) == bytes.fromhex("02ebc101" "31f93020")
    assert insn(0x12860E) == ("movw", "r1, #0x1e58") and fx(0x12861A, 4) == bytes.fromhex("58f80110")                                # model aspect at +0x1e58
    assert fx(0x128664, 4) == bytes.fromhex("b1ee044b")                                                                 # tolerance 5.0
    facts["frame_tables"] = {name.split(" ")[0]: {"table": hex(t), "check": hex(chk), "formed_at": hex(mv), "a7c2_table": hex(tc2)} for name, t, chk, mv, tc2 in TABLES}
    return facts


def design(facts):
    sites, guards = [], []
    G = lambda a, n, note: {"ram_address": hex(a), "bytes": fx(a, n).hex(), "note": note + ", as in the file"}
    assert fx(FIT_SITE, 4) == bytes.fromhex("03000000")
    sites.append({"ram_address": hex(FIT_SITE), "old": "03000000", "new": "00000000",
                  "note": "VDF fit mode for a 16:9 picture on a 3:2 panel (table 0x1e044c for picture code 2, entry for panel code 1): 3 letterbox to 0 "
                          "fill. The rear screen then stretches the 16:9 live view over the whole 3:2 panel [A7 IV 0x1e4bcc, A7C II 0x1f8f4c]"})
    for name, t, chk, mv, tc2 in TABLES:
        e = entry(t, 1)
        old, new = rect(RECT_169[1]), rect(RECT_FILL)
        for off, part in ((0, "x, y"), (4, "w, h")):
            sites.append({"ram_address": hex(e + off), "old": old[off:off + 4].hex(), "new": new[off:off + 4].hex(),
                          "note": "%s, check %#x: expected live-view rectangle for a 16:9 picture on the rear 3:2 panel (row 1, column 3), %s: stock "
                                  "letterbox %s -> the whole panel %s [A7C II %#x]" % (name, chk, part, RECT_169[1], RECT_FILL, entry(tc2, 1) + off)})
    guards += [G(FIT_FN, 16, "first 16 bytes of the fit-mode function 0x1e03fc [A7 IV 0x1e4b78]"),
               G(0x1E043C, 16, "last 16 bytes of the fit-mode function before its tables [A7 IV 0x1e4bb8]"),
               G(FIT_TABLE, 4, "picture code 2 (16:9), panel code 0 (4:3): 3 letterbox, left alone [A7 IV 0x1e4bc8]"),
               G(0x1E0454, 16, "picture code 2, panel codes 2 to 5: 0, 0, 0, 2"),
               G(0x1E0464, 16, "the table for picture code 1 (3:2), panel codes 0 to 3: 3, 0, 2, 0"),
               G(0x1E076C, 8, "the picture-ratio function's 16:9 constants (moveq.w lr, #9; it eq; moveq r0, #16), left alone"),
               G(ON_CHECK, 16, "first 16 bytes of the de-squeeze switch 0x6a1488 (object slot 0x798)")]
    for name, t, chk, mv, tc2 in TABLES:
        e = entry(t, 1)
        w = name.split(" ")[0]
        guards += [G(e - 8, 8, "%s row 1, the entry before the 16:9 entry (1:1: 107, 0, 426, 480)" % w),
                   G(e + 8, 8, "%s row 1, the entry after the 16:9 entry (fifth aspect: 0, 50, 640, 380)" % w),
                   G(entry(t, 0), 8, "%s row 0 (rear output, other panel), the 16:9 entry (0, 60, 640, 360), left alone" % w)]
    spans = sorted([(int(s["ram_address"], 16), 4, "s") for s in sites] + [(int(g["ram_address"], 16), len(g["bytes"]) // 2, "g") for g in guards])
    assert all(a + n <= b for (a, n, _), (b, _, _) in zip(spans, spans[1:])), "a guard overlaps a site or a guard"
    assert all(int(s["ram_address"], 16) % 4 == 0 and fx(int(s["ram_address"], 16), 4) == bytes.fromhex(s["old"]) and s["old"] != s["new"] for s in sites)
    assert all(int(g["ram_address"], 16) % 4 == 0 and len(g["bytes"]) // 2 <= 16 for g in guards)
    assert len(sites) == 5 and len(guards) == 13
    return {"design": NAME, "build": BUILD, "camera": "ZV-E10M2 (ZV-E10 II), firmware 1.02",
            "title": "ZV-E10 II 1.02: rear screen (3:2 panel) shows the open-gate live view at 3:2 with the focus frames (the A7 IV's lcdfill_v2: the "
                     "fit word and the two frame widgets' 16:9 entries)",
            "kind": "ram_words",
            "artifact": "cpapp-b.bin 1.02 (ZV-E10M2), its loaded image in coprocessor RAM: the words are in the file, the change is made in RAM only",
            "artifact_sha256": SHA, "generated_by": "build/build_lcd_zve10m2.py",
            "checked_in_the_image": facts,
            "ported_from": {"design": "lcdfill_v2", "build": "a7iv_602", "note": "works on an A7 IV (F791, F969); the same five words as the A6700's "
                            "lcdfill_a6700_v2 and the ZV-E1's lcdfill_zv_v2 (two tables), at the A7C II's five-column table layout"},
            "summary": {"sites": len(sites), "bytes": 4 * len(sites), "guards": len(guards),
                        "panel": "rear LCD, 3:2 (720 x 480, panel code 1 from type byte 3); no viewfinder",
                        "picture": "16:9 live view (aspect code 2) holding the whole taller sensor area",
                        "fit_stock": "letterbox (3)", "fit_new": "fill (0)", "frame_rectangle_stock": list(RECT_169[1]), "frame_rectangle_new": list(RECT_FILL),
                        "desqueeze": "none: the ZV-E10 II has no De-Squeeze Display setting (the calculator 0x1e0624 is never selected from the menu)",
                        "goes_with": ["the ZV-E10 II open-gate state (sensor, size and encoder steps of zve10m2_102)"]},
            "while_applied": "every 16:9 picture on the rear screen fills the 3:2 panel (other movie formats and 16:9 playback look stretched there until "
                             "the step is put back). HDMI (panel codes 2..5) keeps its fit words",
            "not_checked": ["on a camera: nothing of this design has run on a ZV-E10 II",
                            "the rear panel type byte 0x16d7b48 (expected 3 = 3:2 from Sony's 1,036,800 dots; a dump should read it)",
                            "that the frame widgets use row 1 on the rear panel (as on the A7 IV; the row comes from the widget object at run time)"],
            "sites": sites, "guards": guards}


def regions():
    return {"about": "Where the ZV-E10 II 1.02 screen design may have a site, and where only a guard (cpapp-b.bin addresses; build/build_lcd_zve10m2.py, "
                     "modding/ZVE10M2_PORT_SCREEN.md). The form of helper_a6700/lcd_regions_a6700.json (read by the kit's header generator).",
            NAME: {"sites": [[hex(FIT_TABLE), hex(FIT_TABLE + 0x18)], [hex(TABLES[0][1]), hex(TABLES[0][1] + TABLE_LEN)],
                             [hex(TABLES[1][1]), hex(TABLES[1][1] + TABLE_LEN)]],
                   "sites_note": "the fit words of a 16:9 picture (the site is 0x1e0450); the two frame tables (cpActAfWindow 0xe37618, cpActTrackingFrame 0xe37690)",
                   "guards": [[hex(FIT_FN), hex(FIT_FN + FIT_LEN)], [hex(RATIO_FN), hex(RATIO_END)], [hex(ON_CHECK), hex(ON_CHECK + 0x80)]],
                   "guards_note": "a guard may also lie in the fit-mode function with its tables, in the picture-ratio function or in the de-squeeze switch"},
            "dump_decoder": {"pages": ["0x1e0000", "0xe37000", "0x16d7000"], "panel_type_rear": hex(PANEL_TYPE_REAR), "panel_type_second": hex(PANEL_TYPE_SECOND),
                             "fit_words_169": [hex(FIT_TABLE), hex(FIT_SITE)], "ratio_169_constants": ["0x1e076c", "0x1e0770"],
                             "frame_entries_row1_169": [hex(entry(t, 1)) for _, t, _, _, _ in TABLES],
                             "desqueeze_switch_slot": "0x798 (object accessor; byte 0 code, byte 1 on)"}}


if __name__ == "__main__":
    f = check_context()
    d = design(f)
    out = ROOT / "modding" / "designs" / f"{NAME}.json"
    out.write_text(json.dumps(d, indent=1) + "\n", encoding="utf8", newline="\n")
    REGIONS.parent.mkdir(parents=True, exist_ok=True)
    REGIONS.write_text(json.dumps(regions(), indent=1) + "\n", encoding="utf8", newline="\n")
    print("%s: %d sites, %d guards; %s" % (out.name, len(d["sites"]), len(d["guards"]), REGIONS.name))
    for s in d["sites"]:
        print("  %s %s -> %s  %s" % (s["ram_address"], s["old"], s["new"], s["note"][:100]))
