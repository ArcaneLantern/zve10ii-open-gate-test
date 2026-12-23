# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II 1.02 (zve10m2_102): can the De-Squeeze Display menu (dsqmenu_v7 / the A7C II branch's dsqmenu_c2_v1, dsqmenu_fx2_v1) be
ported? Stage M0 survey, 2026-11-30 (modding/ZVE10M2_PORT_DSQMENU.md). Read-only: it reads the 1.02, A7C II 2.01 and FX2 1.01 files and
the map's code index, and writes evidence/zve10m2/dsqmenu_zve10m2_m0.json.

Answer: NOT with the shared tooling (build/build_dsqmenu_pp.py, build/dsqmenu_pp/menu.c, build/emu_dsq_menu_c2.py, helper_pp). Two
findings, each asserted below so a different file stops the run:

  1. The ZV-E10 II has no De-Squeeze Display item. appFw.so 1.02 has no PRM_setting_de_squeeze_disp (the A7C II and FX2 have it); its
     only De-Squeeze names are the shared EXTERN_* ones (as the A6700 2.00). The item's texts are in the string tables (title
     0x21c60df, 1.3x 0x21c60e4, 2.0x 0x21c60e5, Off 0x21c60e6: the A7C II's 0x21c6e17/1c/1b/1a moved), but no word of appFw.so holds
     them: no leaf, no rows. Every existing menu design re-uses Sony's De-Squeeze leaf, its three rows and setting (shown on the FX2,
     hidden on the A7C II). There is nothing to re-use here.
  2. Its menu framework is another branch: menu::util::util_instance has 341 slots (A7C II / FX2 / A7 IV 369; ZV-E1 352, A9 III 344,
     A6700 313), the column function is slot 151 (A7C II 156; 22 columns, default 17 against 25 / 18), the page list is slot 88 (A7C II 92)
     with option rows of 0xb0 bytes (A7C II / FX2 0xb8) and the leaf's count at +0x50 (A7C II +0x54); a row holds its alias at +0, its
     text at +4 and help at +0xc (the A7C II: text +0x08, value +0x60, setting +0x64). Leaves are found through a container the start-up
     code fills (slot 2 reads the GOT word 0x50d4c00), as on the A7C II. menu.c's row copies, the menu machine's slot table and the
     helper model are all written for the 0xb8 form.

What IS there (for a later design; asserted): the coprocessor side the A7C II block writes, at this body's addresses -- the A7 IV fit
function byte for byte (lines A, SS, SF), the A7C II's ratio function (lines B, SJ, SK), two frame tables in the A7C II's five-column
form (entries 5 and 8: T0/T1, ST0/ST1; no third table), and Sony's de-squeeze switch + calculator in the layout (never selected: no
setting). See build/build_lcd_zve10m2.py for the screen step.

  C:\\Python313\\python.exe -B build/find_dsqmenu_zve10m2.py
"""
import json
import struct
import sys
from pathlib import Path

import capstone as C

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import find_dsqmenu_c2 as F  # noqa: E402
import locate_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUILD = "zve10m2_102"
B = 0x108000
THUMB = C.Cs(C.CS_ARCH_ARM, C.CS_MODE_THUMB)
OUT = ROOT / "evidence/zve10m2/dsqmenu_zve10m2_m0.json"


def vtable(build):
    db = common.connect(common.code_db_path(build), readonly=True)
    aid = db.execute("SELECT id FROM artifact_ref WHERE name='appFw.so' AND path NOT LIKE '0400%'").fetchone()[0]
    vt = [row[0] for row in db.execute("SELECT vtable_addr FROM class WHERE artifact=? AND name='menu::util::util_instance'", (aid,))]
    assert len(vt) == 1, vt
    return vt[0]


def slots(e, vt):
    n = 0
    while (vt + 8 * n) in e.rel:
        n += 1
    return n


def main():
    r = {"build": BUILD}
    ez, e2, ef = F.Elf(BUILD), F.Elf("a7c2_201"), F.Elf("fx2_101")
    tz, t2 = F.english_text(BUILD), F.english_text("a7c2_201")
    # ---- 1. no De-Squeeze Display item
    for e, name in ((e2, "a7c2_201"), (ef, "fx2_101")):
        assert b"PRM_setting_de_squeeze_disp" in e.b, name
    assert b"PRM_setting_de_squeeze_disp" not in ez.b and b"setting_de_squeeze_disp" not in ez.b and b"EXTERN_VAL_DE_SQUEEZE_DISP_" in ez.b
    want = {0x21C60DF: "\ue664De-Squeeze Display", 0x21C60E4: "1.3x", 0x21C60E5: "2.0x", 0x21C60E6: "Off"}
    assert all(tz.get(k) == v for k, v in want.items())
    assert t2.get(0x21C6E17) == want[0x21C60DF] and struct.pack("<I", 0x21C6E17) in e2.b           # the A7C II's leaf holds its title
    for k in want:
        assert struct.pack("<I", k) not in ez.b, hex(k)
    r["desqueeze_item"] = {"setting_symbol": "absent (A7C II and FX2: PRM_setting_de_squeeze_disp present)",
                           "texts": {hex(k): v for k, v in want.items()}, "words_holding_the_texts": 0,
                           "note": "the texts are in string_english*.uxc but no leaf or row of appFw.so uses them: the body has no De-Squeeze item"}
    # ---- 2. the menu framework
    vz, v2 = vtable(BUILD), vtable("a7c2_201")
    nz, n2 = slots(ez, vz), slots(e2, v2)
    assert (vz, nz, n2) == (0x4EEC698, 341, 369)
    other = {b: slots(F.Elf(b), vtable(b)) for b in ("zve1_202", "a9m3_400", "a6700_200")}
    assert other == {"zve1_202": 352, "a9m3_400": 344, "a6700_200": 313}, other
    col = [(x.mnemonic, x.op_str) for x in ez.dis(ez.rel[vz + 8 * 151], 9)]
    assert col[2][0] == "bl" and col[3] == ("sub", "w2, w0, #1") and col[4] == ("cmp", "w2, #0x15") and col[5] == ("mov", "w0, #0x11")
    ctab = int(col[7][1].split("#")[1], 16) + int(col[8][1].split("#")[1], 16)
    assert ctab == 0x374EBB0 and list(ez.at(ctab, 22)) == [16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 17, 17, 17, 17, 17, 5, 4, 3, 2, 1, 0]
    getter = int(col[2][1].lstrip("#"), 16)
    g = [(x.mnemonic, x.op_str) for x in ez.dis(getter, 6)]
    gidx = int(g[0][1].split("#")[1], 16) + int(g[1][1].split("#")[1].rstrip("]"), 16)
    ftab = int(g[2][1].split("#")[1], 16) + int(g[3][1].split("#")[1], 16)
    assert (getter, gidx, ftab) == (0x1755800, 0x50FD3B8, 0x328EA40)
    assert [ez.u32(ftab + 4 * k) for k in range(23)] == list(range(22, -1, -1))
    c2col = [(x.mnemonic, x.op_str) for x in e2.dis(e2.rel[v2 + 8 * 156], 9)]
    assert c2col[4] == ("cmp", "w2, #0x18") and c2col[5] == ("mov", "w0, #0x12")
    pl = [(x.mnemonic, x.op_str) for x in ez.dis(ez.rel[vz + 8 * 88], 30)]
    assert ("ldr", "w22, [x0, #0x50]") in pl and ("ldr", "x20, [x0, #0x58]") in pl and ("mov", "w0, #0xb0") in pl and ("ldr", "w23, [x20]") in pl
    p2 = [(x.mnemonic, x.op_str) for x in e2.dis(e2.rel[v2 + 8 * 92], 30)]
    assert ("mov", "w0, #0xb8") in p2
    s2 = [(x.mnemonic, x.op_str) for x in ez.dis(ez.rel[vz + 8 * 2], 8)]
    assert s2[4][0] == "adrp" and s2[6][0] == "ldr" and int(s2[4][1].split("#")[1], 16) + int(s2[6][1].split("#")[1].rstrip("]"), 16) == 0x50D4C00
    # one leaf read in this layout: Viewfinder Magnifi. (title +0, events +0x18/+0x1c, count +0x50, rows +0x58); its rows: alias +0, text +4
    L = 0x4F4F098
    assert tz.get(ez.u32(L)) == "Viewfinder Magnifi." and ez.u32(L + 0x50) == 2 and ez.u32(L + 0x18) == 0x216009C and ez.u32(L + 0x1C) == 0x216009D
    rows = ez.rel[L + 0x58]
    assert [ez.u32(rows + 0xB0 * k) for k in range(2)] == [2974, 2975] and ez.u32(rows + 4) == 0x200A016
    r["menu_framework"] = {"util_instance_vtable": hex(vz), "slots": nz, "slots_other_bodies": {"a7c2_201": n2, "fx2_101": 369, **other},
                           "column_slot": 151, "column_table": hex(ctab), "columns": 22, "column_default": 17,
                           "column_getter": hex(getter), "product_index_global": hex(gidx), "menu_item_feature_table": hex(ftab),
                           "page_list_slot": 88, "row_bytes": "0xb0", "leaf_count": "+0x50", "leaf_rows": "+0x58",
                           "row_fields_seen": {"alias": "+0", "text": "+4", "help": "+0xc"},
                           "leaf_container_got": "0x50d4c00 (slot 2: filled by the start-up code)",
                           "example_leaf": {"Viewfinder Magnifi.": hex(L), "rows": hex(rows), "aliases": [2974, 2975], "events": ["0x216009c", "0x216009d"]},
                           "a7c2_for_comparison": {"slots": 369, "column_slot": 156, "columns": 25, "column_default": 18, "page_list_slot": 92,
                                                   "row_bytes": "0xb8", "leaf_count": "+0x54", "row_text": "+0x08", "row_value": "+0x60", "row_setting": "+0x64"}}
    # ---- what IS there on the coprocessor side (the lines a later design would write)
    cp = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
    cp4 = locate_file.locate("a7iv_602", "cpapp-b.bin").read_bytes()
    fit, ratio = 0x1E03FC, 0x1E0738
    assert cp[fit - B:fit - B + 0x94] == cp4[0x1E4B78 - B:0x1E4B78 - B + 0x94]
    t = [(x.address, x.mnemonic, x.op_str) for x in THUMB.disasm(cp[ratio - B:ratio - B + 0x50], ratio)]
    assert (ratio + 0x12, "tbb", "[pc, r3]") in t and (ratio + 0x46, "mov.w", "lr, #0x87") in t and (ratio + 0x4A, "mov.w", "r0, #0x100") in t
    assert cp[ratio + 0x32 - B:ratio + 0x3C - B] == bytes.fromhex("08bf4ff0090e08bf1020")
    assert struct.unpack_from("<I", cp, fit + 4 - B)[0] == 0x2000D101
    assert [struct.unpack_from("<I", cp, fit + 0x68 - B + 4 * k)[0] for k in range(6)] == [3, 0, 2, 0, 0, 2]
    tables = (0xE37618, 0xE37690)
    for tb in tables:
        assert struct.unpack_from("<4H", cp, tb + 0x28 - B) == (0, 0, 640, 480) and struct.unpack_from("<4H", cp, tb + 0x40 - B) == (0, 38, 640, 404)
    r["cpapp_lines"] = {"fit_fn": hex(fit), "line_A": hex(fit + 0x54), "SS_shortcut": hex(fit + 4), "SF_t1": hex(fit + 0x68), "ratio_fn": hex(ratio),
                        "line_B": [hex(ratio + 0x34), hex(ratio + 0x38)], "SJ_word": hex(ratio + 0x14), "SJ_byte": hex(ratio + 0x17),
                        "SK_instructions": [hex(ratio + 0x46), hex(ratio + 0x4A)], "frame_tables": [hex(x) for x in tables],
                        "frame_entry5": [hex(x + 0x28) for x in tables], "frame_entry8": [hex(x + 0x40) for x in tables],
                        "layout": "0x1e083c", "native_desqueeze": {"on_check": "0x6a1488 (slot 0x798)", "calculator": "0x1e0624 (FX30 form, codes 1..4)",
                                                                  "note": "never selected: the body has no De-Squeeze setting"},
                        "note": "two frame tables (no third, as the A6700 / ZV-E1): the shared builder and menu.c assume three (T0..T2, ST0..ST2)"}
    r["verdict"] = ("the shared De-Squeeze menu tooling does not apply: no Sony De-Squeeze leaf/rows/setting to re-use, and a 0xb0-row menu "
                    "framework with other slot numbers. A menu on this body needs a new design: a host for the item (another leaf, or a new one "
                    "added to the start-up containers), a new block, a new menu machine and helper model for this branch")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated_by": "build/find_dsqmenu_zve10m2.py", BUILD: r}, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    for k, v in r.items():
        print("%-16s %s" % (k, json.dumps(v)[:220]))
    print("all checks passed;", OUT.relative_to(ROOT), "written")


if __name__ == "__main__":
    main()
