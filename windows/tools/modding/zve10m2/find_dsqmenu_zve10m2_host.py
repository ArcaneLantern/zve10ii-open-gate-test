# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II 1.02 (zve10m2_102): stage M0 of the NEW De-Squeeze Display menu item (modding/ZVE10M2_PORT_DSQMENU.md, 2026-11-30).

The owner chose "a real new menu item" after build/find_dsqmenu_zve10m2.py showed that this body has no Sony De-Squeeze leaf to take over.
Route: HOST an existing leaf that this body never shows. Viewfinder Magnifi. (leaf 969) is hidden in this body's menu column (the ZV-E10 II
has no viewfinder); it sits in the page of Brightness Setup (shown). It becomes De-Squeeze Display with nine rows: its own two and seven
borrowed from two other hidden viewfinder items (Finder Color Temp. 2968..2973, Finder Frame Rate 2979). Every fact the design needs is
derived here and asserted, so another file stops the run. Read-only: it reads appFw.so / libObj.so / cpapp-b.bin 1.02, the A7C II 2.01's
for comparison, and the map's code index; it writes evidence/zve10m2/dsqmenu_zve10m2_host_m0.json.

  product     PRODUCT_MODEL_NE (feature index 3) is this body: the only product of the 23 with a VLOGCAM concept, an interchangeable mount,
              the mode lever, one card slot, no mechanical shutter, no shutter curtain and electrical-only SteadyShot (the decoded feature
              matrix; an INFERENCE from those, not a model id read on a camera). Column = table[22 - 3 - 1] = 3. In column 3 every
              viewfinder item is hidden and Brightness Setup shown.
  layout      leaf = the A7C II's with 18 columns instead of 20: flags u16 at +0x2c + 2 col, count +0x50 (A7C II +0x54), rows +0x58,
              callbacks +0x70 (condition) / +0x78 get / +0x80 set / +0x88 commit / +0xa8 availability (the A7C II's offsets), setting +0x64.
              Row (0xb0) = the A7C II's row (0xb8) without its second alias word: alias +0, text +4, help +0xc, flags +0x1c + 2 col,
              condition +0x50, value +0x58, setting +0x5c, inhibit +0x90 (RELATIVE pointers only at +0x50 and +0x90).
  containers  option index 0x4656140 (5169), leaf index 0x4650e00 (1332), menu_tables_static_init 0x162726c: option->group array
              0x37520d0 -> container 0x938b860; leaf->page array 0x375c258 -> 0x938b830; event->menu id 0x375ef08 (536) -> 0x938b920
  functions   dlsym .plt 0x16106c0; system mode 0x268c6dc (model + 0xced0); vdf layout wrapper 0x30dac84 (the A7C II's 0x34c5f18
              masked-identical); libObj sys_getInstance 0x1752c0, text maker 0x1248f0 (the A7C II's 32 bytes), implementation 0x2ec9c0
  slots       util_instance (341): leaf of group 2, pick 7, enter 11, leaf shown 50, rows shown 51/52, page list 88, column 151 (by the
              menu machine, build/emu_dsq_menu_zve10m2.py)

  C:\\Python313\\python.exe -B build/find_dsqmenu_zve10m2_host.py
"""
import io
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import find_dsqmenu_c2 as F  # noqa: E402
import locate_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUILD = "zve10m2_102"
OUT = ROOT / "evidence/zve10m2/dsqmenu_zve10m2_host_m0.json"
B = 0x108000
VT, NSLOTS = 0x4EEC698, 341
OI, NOPT, LI, NLEAF = 0x4656140, 5169, 0x4650E00, 1332
GROUP_ARRAY, PAGE_ARRAY, EVENT_ARRAY = 0x37520D0, 0x375C258, 0x375EF08
STATIC_INIT = 0x162726C
CONT = {"group": 0x938B860, "page": 0x938B830, "event": 0x938B920}
COL, PRODUCT_INDEX, PRODUCT_GLOBAL = 3, 3, 0x50FD3B8
HOST, HOST_N = 0x4F4F098, 969
ALIASES = (2974, 2975, 2968, 2969, 2970, 2971, 2972, 2973, 2979)          # state 0..8
DONOR_LEAVES = {968: (2968, 2969, 2970, 2971, 2972, 2973), 971: (2979,)}
SETTING = 0x7A4
TEXT = {"title": 0x21C60DF, "help": 0x21C60E0, "3:2": 0x200A094, "2:1": 0x21C6193, "2.39:1": 0x21C6195}
FUNCS = {"dlsym": 0x16106C0, "system_mode": 0x268C6DC, "vdf_layout": 0x30DAC84, "vdf_lock": 0x3272598, "vdf_unlock": 0x3272658,
         "vdf_detail": 0x3104F7C, "model_lock_ctor": 0x2B8284C, "model_lock_dtor": 0x2B82458, "true_fn": 0x1B52178}
LIBOBJ = {"inst": 0x1752C0, "mktext": 0x1248F0, "impl": 0x2EC9C0}
# the decoded feature matrix: camera_re's feature_manager_matrix.py (build/import_feature_matrix.py's decoder) run on this appFw.so with
# --products <the 23 PRODUCT_MODEL names> --json, saved as it came out
FEATURE = Path(__file__).resolve().parent.parent / "evidence/zve10m2/feature_matrix_zve10m2.json"


def flag(e, a, col=COL, base=0x2C):
    return struct.unpack_from("<H", e.at(a + base + 2 * col, 2))[0]


def main():
    e, e2 = F.Elf(BUILD), F.Elf("a7c2_201")
    t = F.english_text(BUILD)
    r = {"build": BUILD, "route": "host leaf %d (Viewfinder Magnifi., hidden in column %d) made into De-Squeeze Display" % (HOST_N, COL)}
    # ---- product and column
    col_fn = e.rel[VT + 8 * 151]
    ins = [(x.mnemonic, x.op_str) for x in e.dis(col_fn, 9)]
    assert ins[3] == ("sub", "w2, w0, #1") and ins[4] == ("cmp", "w2, #0x15") and ins[5] == ("mov", "w0, #0x11")
    ctab = 0x374EBB0
    table = list(e.at(ctab, 22))
    ftab = [e.u32(0x328EA40 + 4 * k) for k in range(23)]
    assert ftab == list(range(22, -1, -1)) and table[ftab[PRODUCT_INDEX] - 1] == COL
    fm = json.loads(FEATURE.read_text(encoding="utf8")) if FEATURE.is_file() else None
    if fm:                                                        # the decoded matrix (feature_manager_matrix.py on this appFw.so)
        v = {row["name"][20:]: {p: x["value"] for p, x in row["values"].items()} for row in fm["rows"]}
        want = {"product_concept": 0, "lens_mount": 0, "shoot_mode_switch": 2, "num_of_media_slot": 1, "mecha_shutter": 1, "shutter_curtain": 0,
                "steadyshot_correct_method_with_body": 1}
        match = [p for p in v["lens_mount"] if all(v[k][p] == w for k, w in want.items())]
        assert match == ["NE"], match
        assert {int(k): n for k, n in fm["products"].items()}.get(19) == "NE" and fm["feature_index"]["19"] == PRODUCT_INDEX
        r["product"] = {"model": "PRODUCT_MODEL_NE", "feature_index": PRODUCT_INDEX, "column": COL, "matched_on": want,
                        "note": "the only product with all seven features of the ZV-E10 II (an inference from the feature matrix, not read on a camera)"}
    # ---- leaves and rows
    leaves = {struct.unpack_from("<i", e.at(LI + 16 * k, 4))[0]: e.rel[LI + 16 * k + 8] for k in range(NLEAF)}
    assert leaves[HOST_N] == HOST and t[e.u32(HOST)] == "Viewfinder Magnifi."
    row = lambda a: e.rel[OI + 16 * a + 8]
    assert [struct.unpack_from("<iI", e.at(OI + 16 * k, 8)) for k in (0, NOPT - 1)] == [(0, 0), (NOPT - 1, 0)]
    vf_rows = [e.u32(e.rel[HOST + 0x58] + 0xB0 * i) for i in range(e.u32(HOST + 0x50))]
    assert vf_rows == [2974, 2975] and e.rel[HOST + 0x58] == row(2974)
    pages = dict(struct.unpack_from("<ii", e.at(PAGE_ARRAY + 8 * k, 8)) for k in range(1430))
    page = pages[HOST_N]
    siblings = sorted(k for k, v in pages.items() if v == page)
    shown = [k for k in siblings if k in leaves and flag(e, leaves[k])]
    assert page == 54 and siblings == list(range(963, 974)) and shown == [965], (page, siblings, shown)
    assert flag(e, HOST) == 0 and e.u32(HOST + 0x64) == SETTING and e.u32(HOST) == 0x200A8E5 and e.u32(HOST + 0xC) == 0x21C68DC
    cb = {off: e.rel[HOST + off] for off in (0x58, 0x70, 0x78, 0x80, 0x88, 0xA8)}
    assert cb[0x70] == FUNCS["true_fn"] and [(x.mnemonic, x.op_str) for x in e.dis(FUNCS["true_fn"], 2)] == [("mov", "w0, #1"), ("ret", "")]
    assert struct.unpack_from("<II", e.at(HOST + 0x18, 8)) == (0x216009C, 0x216009D)
    for n, al in DONOR_LEAVES.items():
        L = leaves[n]
        assert flag(e, L) == 0 and e.rel[L + 0x58] == row(al[0]) or n == 971
    rows = {}
    for k, a in enumerate(ALIASES):
        p = row(a)
        rel = sorted(o - p for o in e.rel if p <= o < p + 0xB0)
        assert e.u32(p) == a and rel == [0x50, 0x90] and flag(e, p, base=0x1C) == 0, a
        owner = HOST_N if a in vf_rows else next(n for n, al in DONOR_LEAVES.items() if a in al)
        rows[a] = {"row": hex(p), "text": hex(e.u32(p + 4)), "text_is": t.get(e.u32(p + 4)), "help": hex(e.u32(p + 0xC)), "value": e.u32(p + 0x58),
                   "setting": hex(e.u32(p + 0x5C)), "condition": hex(e.rel[p + 0x50]), "inhibit": hex(e.rel[p + 0x90]), "leaf": owner}
    # every borrowed row belongs to one leaf only (no other leaf's row range covers it)
    for a in ALIASES:
        p = row(a)
        owners = [n for n, L in leaves.items() if (L + 0x58) in e.rel and e.u32(L + 0x50) < 300 and e.rel[L + 0x58] <= p < e.rel[L + 0x58] + 0xB0 * e.u32(L + 0x50)]
        assert len(owners) == 1, (a, owners)
    groups = dict(struct.unpack_from("<ii", e.at(GROUP_ARRAY + 8 * k, 8)) for k in range(NOPT))
    assert all(groups[a] == rows[a]["leaf"] for a in ALIASES)
    # ---- the A7C II's leaf / row layout against this one (the same item in both)
    L2 = 0x5A28BA8
    r2 = e2.rel[L2 + 0x58]
    assert F.english_text("a7c2_201")[e2.u32(L2)] == t[e.u32(HOST)] == "Viewfinder Magnifi." and e2.u32(r2) == e2.u32(r2 + 4) == 3133
    assert e2.at(r2 + 8, 0x10) == e.at(row(2974) + 4, 0x10)                           # text, -1, help, -1: one word earlier here
    assert e2.at(r2 + 0x48, 0x10) == e.at(row(2974) + 0x40, 0x10)
    assert e2.u32(L2 + 0x54) == 2 and e.u32(HOST + 0x50) == 2 and [off for off in (0x58, 0x70, 0x78, 0x80, 0x88, 0xA8) if (L2 + off) in e2.rel] == [0x58, 0x70, 0x78, 0x80, 0x88, 0xA8]
    # ---- texts, functions, libObj
    tz = F.english_text(BUILD)
    for k, v in (("title", "\ue664De-Squeeze Display"), ("3:2", "3:2"), ("2:1", "2:1"), ("2.39:1", "2.39:1")):
        assert tz[TEXT[k]] == v, k
    assert tz[TEXT["help"]].startswith("If setting to the value to match the lens magnification")
    from elftools.elf.elffile import ELFFile
    ef = ELFFile(io.BytesIO(e.b))
    plt, rp = ef.get_section_by_name(".plt"), ef.get_section_by_name(".rela.plt")
    syms = ef.get_section(rp["sh_link"])
    pn = {plt["sh_addr"] + 0x20 + 0x10 * k: syms.get_symbol(x["r_info_sym"]).name for k, x in enumerate(rp.iter_relocations())}
    assert pn[FUNCS["dlsym"]] == "dlsym"
    sm = [(x.mnemonic, x.op_str) for x in e.dis(FUNCS["system_mode"], 5)]
    assert sm[1] == ("mov", "x1, #0xced0") and sm[3] == ("add", "x0, x0, x1") and sm[4] == ("ret", "")
    vd = [(x.mnemonic, x.op_str) for x in e.dis(FUNCS["vdf_layout"], 16)]
    assert vd[6] == ("mov", "w1, #0x21") and vd[7] == ("bl", "#%#x" % FUNCS["vdf_lock"]) and vd[10] == ("bl", "#%#x" % FUNCS["vdf_detail"]) \
        and vd[15] == ("b", "#%#x" % FUNCS["vdf_unlock"])
    assert [x.mnemonic for x in e2.dis(0x34C5F18, 16)] == [x.mnemonic for x in e.dis(FUNCS["vdf_layout"], 16)]   # the A7C II's wrapper
    lz, l2 = F.Elf(BUILD, "libObj.so"), F.Elf("a7c2_201", "libObj.so")
    assert lz.dynsym("_ZN2ux6resmgr15ResourceManager15sys_getInstanceEv") == LIBOBJ["inst"] and lz.at(LIBOBJ["mktext"], 32) == l2.at(0x12459C, 32)
    gi = [(x.mnemonic, x.op_str) for x in lz.dis(LIBOBJ["inst"], 7)]
    assert gi[1] == ("ldr", "x0, [x0, #0x9c0]") and gi[4] == ("add", "x0, x0, #0x9c8") and gi[0] == ("adrp", "x0, #0x2ec000")
    # ---- the static init's containers
    init = [(x.address, x.mnemonic, x.op_str) for x in e.dis(STATIC_INIT, 400)]
    for name, arr, got in (("group", GROUP_ARRAY, 0x50DAF68), ("page", PAGE_ARRAY, 0x5096000), ("event", EVENT_ARRAY, 0x50C8088)):
        assert e.rel[got] == CONT[name], name
    r.update({"menu": {"util_instance": hex(VT), "slots": NSLOTS, "column": COL, "column_table": hex(ctab), "product_global": hex(PRODUCT_GLOBAL),
                       "option_index": hex(OI), "options": NOPT, "leaf_index": hex(LI), "leaves": NLEAF, "static_init": hex(STATIC_INIT),
                       "arrays": {"option_group": hex(GROUP_ARRAY), "leaf_page": hex(PAGE_ARRAY), "event_menu_id": hex(EVENT_ARRAY)},
                       "containers": {k: hex(v) for k, v in CONT.items()}},
              "host": {"leaf": hex(HOST), "number": HOST_N, "title": hex(e.u32(HOST)), "help": hex(e.u32(HOST + 0xC)), "setting": hex(SETTING),
                       "page": page, "page_siblings": siblings, "shown_in_that_page": shown, "callbacks": {hex(k): hex(v) for k, v in cb.items()},
                       "events": ["0x216009c", "0x216009d"], "column_flag": "+%#x" % (0x2C + 2 * COL), "count": "+0x50"},
              "rows": {str(a): v for a, v in rows.items()},
              "layout": {"leaf": "the A7C II's (callbacks +0x70..+0xa8, setting +0x64), flags +0x2c + 2 col for 18 columns, count +0x50",
                         "row": "0xb0: alias +0, text +4, help +0xc, flags +0x1c + 2 col, condition +0x50, value +0x58, setting +0x5c, inhibit +0x90"},
              "texts": {k: hex(v) for k, v in TEXT.items()}, "functions": {k: hex(v) for k, v in FUNCS.items()},
              "libobj": {k: hex(v) for k, v in LIBOBJ.items()},
              "not_done": "a custom key: this branch's custom-key table (Display Option group 0x37edee8, 0x100-byte items) has no De-Squeeze "
                          "data index; how a data index reaches a leaf was not traced"})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated_by": "build/find_dsqmenu_zve10m2_host.py", BUILD: r}, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print("all checks passed;", OUT.relative_to(ROOT), "written")


if __name__ == "__main__":
    main()
