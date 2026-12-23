# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II 1.02 (zve10m2_102) open gate, coprocessor side: the five designs of the ZV-E10 II kit (ZV-E10 II port, 2026-11-30).

  C:\\Python313\\python.exe -B build\\build_og_zve10m2.py            (needs Unicorn and capstone: C:\\Python313 has them)

writes modding/designs/{ogsq_zve10m2_v1, ogsqa_zve10m2_v1, dmmwb_zve10m2_v1, outsz2560_zve10m2_v1, og57cp_zve10m2_v1}.json (+ the RAM
pokes of the last three) and evidence/zve10m2/sensor/*.json. Nothing is written to a firmware file or sent to a camera.

Where the designs come from. The ZV-E10 II is the A6700's sensor and coprocessor generation. This builder is build/build_og_a6700.py with the
ZV-E10 II's addresses: every byte is derived again from the 1.02 files with the same tools (the FX30 builder's row model and build_fhnative's
planner and packers, the ZV-E10 II's own drive-parameter calculator, DMM server and size-table set-up in Unicorn). Then each design is set
against the A6700's design of the same window (cells, picture records and stored records, by table index): every difference is asserted to
be one the two images already differ in.

  ogsq_zve10m2_v1   THE DEFAULT sensor side: the exact 3:2 window 5952 x 3968 from row 94 (82 phase-detect blocks from block 2 by the stock
                    margin rule, f2 48, read-out 2014, ratio 27/32). The FX30 kit v2's window (ogsq_fx30_v2), which records on FX30s;
                    the A6700's ogsq32_a6700_v1.
  ogsqa_zve10m2_v1  the alternative: the window a contributor chose for the A6700 (5952 x 3876 from row 214, 80 blocks, ratio 165/191; the
                    A6700 kit's ogsq_a6700_v1). Its 3840 x 2560 picture is 2.37 % too tall.
  dmmwb_zve10m2_v1  the movie raw write buffer 6016 x 3356 -> 6016 x 3980 (both sensor designs' first stages need more than 3,356 rows).
  outsz2560_zve10m2_v1, og57cp_zve10m2_v1   the A7 IV's outsz2560_v1 / og57cp_v3 translated to this body's RAM tables.

What the ZV-E10 II is (read from cpapp-b.bin 1.02, every fact asserted below):
  - The A6700's sensor tables by INDEX: crop, stream-0, stream-1 and read-out tables, the column map and all 154 matrix rows' column bytes
    are the A6700's; the LC table differs in row 19 (mode 0x5002) only. The picture records are the A6700's except the six words
    +0x948..+0x952 (as the A6700's differ from the FX30's).
  - BUT THE MODE IDS ARE NOT IN THE A6700'S PLACES: indices 2..7 hold 0x830, 0x820, 0x890, 0x880, 0x8d0, 0x8c0 (A6700 0x820, 0x830, 0x880,
    0x890, 0x8c0, 0x8d0). Every table, the stored records and the geometry table follow the index, and the record selector 0x7681b4 hands the
    4K pair to 0x830, 0x880, 0x890, 0x8c0, 0x8d0 and the 5612-wide crop pair to 0x820. So the 4K group is the A6700's indices 2, 4, 5, 6, 7
    under other names, and the crop mode (the A6700's 0x830) is called 0x820 here.
  - Register matrix 0x105c060 (154 rows of 20 bytes, column map 0x105cc7c), named by the copy routine 0x920eda (movw/movt of the base, walks
    the rows, shadow byte = row[column + 4]); shadow 0x114a9f8..0x114ae14.
  - The control object is NOT the A6700's: configuration at +0x554, the drive-parameter pointer at +0x69c, parameter object at +0x4f4. The
    stored record is 0x170 bytes. Sensor object (IMAGER) 0x1459c00 (getter 0x91e1d2).
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import capstone  # noqa: E402
import locate_file  # noqa: E402
import build_og_fx30 as G  # noqa: E402     (the row model and build_fhnative's planner and packers, pointed at this image below)
import emu_drvparam as E  # noqa: E402
import emu_record_selector as S  # noqa: E402
import emu_size_table  # noqa: E402
import emu_dmm_server as D  # noqa: E402
import parse_dmmcfg as P  # noqa: E402

B, SIZE = 0x108000, G.SIZE
BUILD = "zve10m2_102"
CAMERA = "ZV-E10M2 (ZV-E10 II), firmware 1.02"
X = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
A67 = locate_file.locate("a6700_200", "cpapp-b.bin").read_bytes()
FX30 = G.X
SHA = hashlib.sha256(X).hexdigest()
IMAGE_END = B + len(X)
DES, EV = ROOT / "modding/designs", ROOT / "evidence/zve10m2/sensor"
IDS, NMODES = 0xD5BB48, 31
MODES, MODE_CROP = (0x830, 0x890, 0x880, 0x8D0, 0x8C0), 0x820       # in index order (2, 4, 5, 6, 7); the crop mode is index 3
MATRIX, MROWS, MROW, COLMAP = 0x105C060, 154, 20, 0x105CC7C
MATRIX_COPY = 0x920EDA                             # the routine that names the matrix: movw/movt 0x105c060, column map 0x105cc7c
FX30_MATRIX, FX30_MROWS = 0x1038E48, 139
M_START_LO, M_START_HI, M_HALF_LO, M_HALF_HI, M_PD_FIRST, M_PD_HALF, M_F2 = 3, 4, 5, 6, 7, 8, 10    # matrix rows of the window registers
GEO = 0xD0835C                                     # 12-byte rows: u32 mode id, u16 x3, u16 window row
CROP, S0, S1, LC, RO = (0xD5BBC4, 20), (0xE54B8E, 38), (0xE55028, 38), (0xE554C2, 14), (0xE55674, 14)
PAIR = {"L": 0xCCA5B0, "R": 0xCCB168}
DCI = {"L": 0xCC5F60, "R": 0xCC6B18}
P830 = {"L": 0xCC8E40, "R": 0xCC99F8}              # the crop pair (5612 wide): mode 0x820 here, 0x830 on the A6700 (the FX30 builder's name)
# (stage rows, phase-detect rows p, read-out f2, window row) of each stock pair: the FX30's numbers, asserted on this image below
GEOM = {"8c0": (3356, 68, 41, 406), "dci": (3148, 64, 39, 510), "830": (3164, 64, 40, 502)}
OUT = (4336, 2438)
SENSOR_ROWS_END = 4096
RAW_PITCH, RAW_ROWS_STOCK, RAW_ROWS_NEW = 6016, 3356, 3980
# the A6700's counterparts, for the comparison with its designs (same table index = same offset in every table)
A67_REGIONS = ((0xDC7BD8, CROP[0], 20 * 31), (0xEB4CC2, S0[0], 38 * 31), (0xEB515C, S1[0], 38 * 31), (0xEB55F6, LC[0], 14 * 31),
               (0xEB57A8, RO[0], 14 * 31), (0xD77390, GEO, 12 * 25), (0x10CD634, MATRIX, 20 * 154), (0xD3885C, PAIR["L"], SIZE),
               (0xD39414, PAIR["R"], SIZE))
A67_PAIR_POINTER_WORDS = range(0x948, 0x954)       # six words that differ between the A6700's and this body's stock records

u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
rd = lambda a, n: X[a - B:a - B + n]
G.X, G.BUILD, G.PAIR, G.DCI, G.P830, G.GEOM = X, BUILD, PAIR, DCI, P830, GEOM       # the FX30 builder's functions read these at call time
TH = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)


def ops(addr, n):
    return [(i.mnemonic, i.op_str) for i in TH.disasm(rd(addr, 4 * n), addr)][:n]


def write(name, design, pokes=None):
    DES.mkdir(parents=True, exist_ok=True)
    (DES / f"{name}.json").write_text(json.dumps(design, indent=1) + "\n", encoding="utf8", newline="\n")
    if pokes is not None:
        (DES / f"{name}_pokes_ram.txt").write_text("".join(f"{a} {v}\n" for a, v in pokes), encoding="utf8", newline="\n")


def to_a6700(a):
    for a6, z, n in A67_REGIONS:
        if z <= a < z + n:
            return a6 + (a - z)
    raise SystemExit(f"{a:#x}: no A6700 counterpart region")


# ---------------------------------------------------------------- what the image holds

def table_row(tbl, i):
    return struct.unpack_from("<%dH" % (tbl[1] // 2), X, tbl[0] - B + tbl[1] * i)


def check_sensor_facts():
    ids = list(struct.unpack_from("<%dI" % NMODES, X, IDS - B))
    ids67 = list(struct.unpack_from("<%dI" % NMODES, A67, 0xDC7B5C - B))
    assert ids67 == list(struct.unpack_from("<%dI" % NMODES, FX30, G.IDS - B))
    assert sorted(ids) == sorted(ids67), "not the A6700's mode ids"
    swapped = [i for i in range(NMODES) if ids[i] != ids67[i]]
    assert swapped == [2, 3, 4, 5, 6, 7] and all(ids[i] == ids67[i ^ 1] for i in swapped), "the ids moved in another way than pairwise"
    idx = [ids.index(m) for m in MODES]
    icrop = ids.index(MODE_CROP)
    assert idx == [2, 4, 5, 6, 7] and icrop == 3
    # the per-mode tables: by index the A6700's (= the FX30's), LC except row 19
    for a, f in ((CROP, G.CROP), (S0, G.S0), (S1, G.S1)):
        assert rd(a[0], a[1] * NMODES) == FX30[f[0] - B:f[0] - B + f[1] * NMODES], f"table {a[0]:#x} is not the FX30's / A6700's"
    lc_diff = [i for i in range(NMODES) if rd(LC[0] + 14 * i, 14) != FX30[G.LC[0] - B + 14 * i:G.LC[0] - B + 14 * (i + 1)]]
    assert lc_diff == [19], lc_diff
    ro67 = A67[0xEB57A8 - B:0xEB57A8 - B + 14 * NMODES]
    assert rd(RO[0], 14 * NMODES) == ro67, "the read-out table is not the A6700's"
    ro_diff = [i for i in range(NMODES) if rd(RO[0] + RO[1] * i, RO[1]) != FX30[G.RO[0] - B + G.RO[1] * i:G.RO[0] - B + G.RO[1] * (i + 1)]]
    assert not set(ro_diff) & set(idx + [icrop])
    for tbl in (CROP, S0, S1, LC, RO):
        ref = rd(tbl[0] + tbl[1] * 6, tbl[1])
        assert all(rd(tbl[0] + tbl[1] * i, tbl[1]) == ref for i in idx), f"table {tbl[0]:#x}: the five modes' rows differ"
    geo = {}
    for r in range(25):
        mid = struct.unpack_from("<I", X, GEO - B + 12 * r)[0]
        if mid in MODES + (MODE_CROP,):
            geo[mid] = GEO + 12 * r
        a67row = A67[0xD77390 - B + 12 * r:0xD77390 - B + 12 * r + 12]
        assert rd(GEO + 12 * r + 4, 8) == a67row[4:], "geometry row %d differs from the A6700's beyond its mode id" % r
    assert sorted(geo) == sorted(MODES + (MODE_CROP,)) and all(u16(X, geo[m] - B + 10) == 406 for m in MODES) and u16(X, geo[MODE_CROP] - B + 10) == 502
    # the register matrix, as the copy routine names it
    assert ops(MATRIX_COPY, 4) == [("movw", "r0, #0xc060"), ("movt", "r0, #0x105"), ("ldr", "r0, [r0]"), ("cbz", "r0, #0x920f08")]
    assert ops(MATRIX_COPY + 0xC, 3) == [("movw", "r2, #0xcc7c"), ("movt", "r2, #0x105"), ("ldr.w", "r1, [r2, r1, lsl #2]")]
    assert ops(MATRIX_COPY + 0x22, 3) == [("ldrb", "r3, [r3, #4]"), ("strb", "r3, [r0]"), ("ldr", "r0, [r2, #0x14]!")]
    col = struct.unpack_from("<%dI" % NMODES, X, COLMAP - B)
    assert col == struct.unpack_from("<%dI" % NMODES, A67, 0x10CE250 - B), "the column map is not the A6700's"
    assert MATRIX + MROW * (MROWS + 1) == COLMAP and rd(MATRIX + MROW * MROWS, MROW) == bytes(MROW), "matrix end row / column map"
    assert all(col[i] == 1 for i in idx) and col[icrop] == 2 and [i for i in range(NMODES) if col[i] in (1, 2)] == sorted(idx + [icrop]), "columns 1 and 2 have other users"
    rows = [rd(MATRIX + MROW * r, MROW) for r in range(MROWS)]
    a67rows = [A67[0x10CD634 - B + MROW * r:0x10CD634 - B + MROW * (r + 1)] for r in range(MROWS)]
    assert all(rows[r][4:18] == a67rows[r][4:18] for r in range(MROWS)), "a matrix row's column bytes differ from the A6700's"
    shadow = [struct.unpack_from("<I", rows[r])[0] for r in range(MROWS)]
    assert shadow[0] == 0x114A9F8 and max(shadow) == 0x114AE14 and min(shadow) == shadow[0], (hex(shadow[0]), hex(max(shadow)))
    frows = [FX30[FX30_MATRIX - B + MROW * r:FX30_MATRIX - B + MROW * (r + 1)] for r in range(FX30_MROWS)]
    same_tail = sum(rows[15 + r][4:18] == frows[r][4:18] for r in range(FX30_MROWS))
    reg = lambda r, c: rows[r][4 + c]
    rules = {}
    for c, i in ((1, 6), (2, 3), (8, 14), (9, 16)):
        assert col[i] == c
        crop, s0, s1, ro = (table_row(t, i) for t in (CROP, S0, S1, RO))
        start, half = reg(M_START_LO, c) | reg(M_START_HI, c) << 8, reg(M_HALF_LO, c) | reg(M_HALF_HI, c) << 8
        want = (crop[3] + 81, (s0[13] + sum(s0[11:13]) + sum(s0[14:16])) // 2, crop[9], s1[13] // 2, ro[2])
        got = (start, half, reg(M_PD_FIRST, c), reg(M_PD_HALF, c), reg(M_F2, c))
        assert got == want and s1[13] % 2 == 0, (c, got, want)
        rules[c] = {"mode": hex(ids[i]), "first_row_plus_81": start, "half_rows_read": half, "first_block": got[2], "half_pdaf_rows": got[3], "f2": got[4]}
    for i in (3, 6, 14, 16):
        crop, lc, s0, s1, ro = (table_row(t, i) for t in (CROP, LC, S0, S1, RO))
        assert lc[6] == 25 + 48 * crop[9] and crop[3] == lc[4], (i, lc, crop)
        inside, unclear = G.pdaf_blocks(crop[3], s0[13], s0[11] + s0[12], s0[14] + s0[15])
        assert not unclear and inside[0] == crop[9] and len(inside) == s1[13], (i, inside, unclear, crop[9], s1[13])
        rows_read = s0[13] + sum(s0[11:13]) + sum(s0[14:16])
        assert crop[3] - sum(s0[11:13]) + rows_read <= SENSOR_ROWS_END
        if i != 3:
            assert 2 * ro[2] == s1[13] + 14 and ro[6] == rows_read // 2 + 24, (i, ro, s1[13])
        else:
            assert 2 * ro[2] == s1[13] + 16 and ro[6] == rows_read // 2 + 25, (i, ro, s1[13])
    sel, _ = S.records(BUILD)
    assert all(sel[m] == [PAIR["L"], PAIR["R"]] for m in MODES) and sel[MODE_CROP] == [P830["L"], P830["R"]], {hex(m): [hex(x) for x in sel[m]] for m in MODES + (MODE_CROP,)}
    others = [hex(m) for m, r in sel.items() if m not in MODES + (MODE_CROP,) and set(r) & (set(PAIR.values()) | set(P830.values()))]
    assert not others, others
    pair_vs_a6700 = {}
    for h, a67 in (("L", 0xD3885C), ("R", 0xD39414)):
        d = [o for o in range(0, SIZE, 2) if rd(PAIR[h] + o, 2) != A67[a67 - B + o:a67 - B + o + 2]]
        assert set(d) <= set(A67_PAIR_POINTER_WORDS), (h, [hex(o) for o in d])
        pair_vs_a6700[h] = [hex(o) for o in d]
    facts = {"mode_ids": {"address": hex(IDS), "by_index": [hex(m) for m in ids], "a6700_by_index": [hex(m) for m in ids67],
                          "note": "the A6700's ids; indices 2..7 hold them pairwise swapped. Every table follows the index"},
             "four_k_group": {"modes": [hex(m) for m in MODES], "indices": idx, "matrix_column": 1, "picture_records": [hex(PAIR["L"]), hex(PAIR["R"])]},
             "crop_mode": {"mode": hex(MODE_CROP), "index": icrop, "matrix_column": 2, "picture_records": [hex(P830["L"]), hex(P830["R"])],
                           "a6700_name": "0x830"},
             "tables_equal_a6700_by_index": ["crop", "stream-0", "stream-1", "read-out", "column map", "matrix column bytes", "geometry (beyond the ids)"],
             "lc_rows_differing_from_the_a6700": [hex(ids[i]) for i in lc_diff],
             "matrix": {"address": hex(MATRIX), "named_by": hex(MATRIX_COPY), "rows": MROWS, "row_bytes": MROW, "column_map": hex(COLMAP), "columns": 14,
                        "shadow": [hex(shadow[0]), hex(shadow[-1])], "rows_15_on_equal_to_the_fx30_matrix": f"{same_tail} of {FX30_MROWS}",
                        "window_rows": {"first_row_plus_81": [M_START_LO, M_START_HI], "half_the_rows_read": [M_HALF_LO, M_HALF_HI], "first_phase_detect_block": M_PD_FIRST,
                                        "half_the_phase_detect_rows": M_PD_HALF, "f2": M_F2}, "rule_holds_on_columns": rules},
             "column_of_each_mode": {hex(ids[i]): col[i] for i in range(NMODES)},
             "picture_record_words_differing_from_the_a6700": pair_vs_a6700}
    return ids, idx, icrop, geo, col, facts


def window_cells(modes_idx, geo_addrs, column, row, height, p, margin_rule=False):
    """The cells of one 5952-wide window in every mode of `modes_idx` and in matrix column `column` (build_og_a6700.window_cells, line 340)."""
    inside, unclear = G.pdaf_blocks(row, height)
    rows_read = height + 12
    if margin_rule:
        k = inside[0]
        assert not unclear and len(inside) == p and row % 4 == 2 and rows_read % 4 == 0, (inside[0], inside[-1], len(inside), unclear)
    else:
        k = (row - 406) // 48 + 9
        assert 25 + 48 * k - row == 51, "the first phase-detect row is not 51 rows into the window, as in the stock windows"
        assert rows_read % 16 == 0
    f2 = (p + 14) // 2
    ro6 = rows_read // 2 + 24
    assert p % 2 == 0 and row - 6 + rows_read <= SENSOR_ROWS_END
    facts = {"window": [5952, height], "window_row": row, "rows_read": rows_read, "rows_read_from": row - 6, "rows_read_end": row - 6 + rows_read,
             "pdaf_rows": p, "first_block": k, "first_pdaf_row": 25 + 48 * k, "f2": f2, "readout_length": ro6,
             "blocks_inside_by_the_stock_rule": [inside[0], inside[-1], len(inside)], "blocks_unclear_by_the_stock_rule": unclear,
             "last_block_carried": k + p - 1, "last_block_row": 25 + 48 * (k + p - 1), "rows_from_the_last_block_to_the_end_of_the_rows_read": row - 6 + rows_read - (25 + 48 * (k + p - 1))}
    cells = []
    ids = list(struct.unpack_from("<%dI" % NMODES, X, IDS - B))
    names = {CROP: "crop", S0: "stream-0", S1: "stream-1 (phase detect)", LC: "LC", RO: "read-out"}
    edits = {CROP: {3: (row, "window row"), 9: (k, "first phase-detect block")}, S0: {13: (height, "window height")}, S1: {13: (p, "phase-detect rows")},
             LC: {4: (row, "window row"), 6: (25 + 48 * k, "first phase-detect row")}, RO: {2: (f2, "f2"), 6: (ro6, "read-out length in line periods")}}
    for i in modes_idx:
        m = ids[i]
        a = geo_addrs[m] + 10
        cells.append((a, rd(a, 2), struct.pack("<H", row), f"geometry table, mode {m:#x}: window row {u16(X, a - B)} -> {row}"))
        for tbl, ed in edits.items():
            for f, (v, what) in ed.items():
                a = tbl[0] + tbl[1] * i + 2 * f
                cells.append((a, rd(a, 2), struct.pack("<H", v), f"{names[tbl]} table, mode {m:#x} (index {i}), field {f}: {what} {u16(X, a - B)} -> {v}"))
    start = row + 81
    for r, v, what in ((M_START_LO, start & 0xFF, "first row + 81, low byte"), (M_START_HI, start >> 8, "first row + 81, high byte"),
                       (M_HALF_LO, (rows_read // 2) & 0xFF, "half the rows read, low byte"), (M_HALF_HI, (rows_read // 2) >> 8, "half the rows read, high byte"),
                       (M_PD_FIRST, k, "first phase-detect block"), (M_PD_HALF, p // 2, "half the phase-detect rows"), (M_F2, f2, "read-out lead f2")):
        a = MATRIX + MROW * r + 4 + column
        if X[a - B] != v:
            cells.append((a, rd(a, 1), bytes([v]), f"register matrix row {r}, column {column}: {what} {X[a - B]} -> {v}"))
    cells.sort()
    assert all(a + len(o) <= b for (a, o, _, _), (b, _, _, _) in zip(cells, cells[1:])) and all(o != n and len(o) == len(n) for _, o, n, _ in cells)
    return cells, facts


def stored(cells_by_design):
    """The stored records from the ZV-E10 II's own calculator: {system: {design or 'stock': {mode: record}}}; NTSC = the 60 Hz timing table, PAL = the 50 Hz one."""
    f = E.CONSTS[BUILD]["fields"]
    pal = [(f[0x2C], rd(f[0x30], 24 * NMODES))]
    out = {}
    for system, base in (("ntsc", []), ("pal", pal)):
        st, log = E.records(BUILD, base)
        assert not log and all(v[2] is None for v in st.values())
        out[system] = {"stock": {m: v[1] for m, v in st.items()}}
        for name, cells in cells_by_design.items():
            de, log = E.records(BUILD, base + [(a, n) for a, _, n, _ in cells])
            assert not log and all(v[2] is None for v in de.values())
            out[system][name] = {m: v[1] for m, v in de.items()}
    return out


def records_pair(M, rules, base, frm, to, frame_w, crop_w):
    mod = G.apply_rules(rules, base, frm, to)
    rows = to[0]
    got, _ = G.N.assemble(M, mod, OUT, frame=(frame_w, rows), crop=(12, 4, crop_w, rows - 8), mirror_as=base)
    return got


def against_a6700(name67, sites, stored_out, pav):
    """This design against the A6700's design of the same window: the cells and records by table index (same offset in every table), the
    stored records by index. Returns the comparison; asserts that every difference is one the two images already differ in."""
    d67 = json.loads((DES / f"{name67}.json").read_text(encoding="utf8"))
    p67 = {int(p["addr"], 16): (bytes.fromhex(p["old"]), bytes.fromhex(p["new"])) for p in d67["patches"]}
    equal, differ = 0, []
    for s in sites:
        a = int(s["addr"], 16)
        a6 = to_a6700(a)
        o, n = bytes.fromhex(s["old"]), bytes.fromhex(s["new"])
        assert a6 in p67, f"{a:#x} (A6700 {a6:#x}): a place the A6700 design leaves alone"
        o6, n6 = p67.pop(a6)
        if (o, n) == (o6, n6):
            equal += 1
            continue
        words = [k for k in range(0, len(o), 2) if o[k:k + 2] != o6[k:k + 2] or n[k:k + 2] != n6[k:k + 2]]
        assert s["kind"] == "R" and set(words) <= set(A67_PAIR_POINTER_WORDS) and all(o[k:k + 2] == n[k:k + 2] for k in words), (s["addr"], [hex(k) for k in words])
        differ.append({"addr": s["addr"], "words_that_differ": [hex(k) for k in words], "why": "the stock record's six pointer words +0x948..+0x952, kept stock by both"})
    assert not p67, [hex(a) for a in p67]
    ids67 = list(struct.unpack_from("<%dI" % NMODES, A67, 0xDC7B5C - B))
    rec_cmp = {}
    for m, v in stored_out.items():
        i = v["index"]
        r67 = d67["stored_records"][hex(ids67[i])]
        same = {}
        for sy in ("ntsc", "pal"):
            for k in ("stock", "design"):
                a, b = bytes.fromhex(v[sy][k]), bytes.fromhex(r67[sy][k])
                same[f"{sy}_{k}"] = [hex(o) for o in range(0, 0x170, 2) if a[o:o + 2] != b[o:o + 2]]
                assert same[f"{sy}_{k}"] == ["0x24"] and struct.unpack_from("<H", a, 0x24)[0] == int(m, 16) and struct.unpack_from("<H", b, 0x24)[0] == ids67[i], (m, sy, k, same)
        assert v["offsets_that_differ"] == r67["offsets_that_differ"]
        rec_cmp[m] = {"index": i, "a6700_mode": hex(ids67[i]), "words_that_differ": "+0x24 only (the record's own mode id)"}
    assert [x["new"] for x in d67["stored_record_extra"]] == ["%02x" % pav[0], "%02x" % pav[1]]
    return {"design": name67, "sites_equal": equal, "sites_differing_only_in_the_stock_pointer_words": differ, "stored_records": rec_cmp,
            "result": "the same design: every cell and record byte the A6700's, at this body's addresses; the stored records differ only in their mode id word"}


# ---------------------------------------------------------------- the two sensor-side designs

WINDOWS = {"ogsq_zve10m2_v1": {"row": 94, "h": 3968, "p": 82, "pav": (27, 32), "margin_rule": True, "a6700": "ogsq32_a6700_v1",
                               "ported_from": {"design": "ogsq_fx30_v2 / ogsq32_a6700_v1", "how": "the FX30 kit v2's exact 3:2 window (it records on FX30s), every byte "
                                               "derived from the ZV-E10 II's files as build_og_a6700.sensor_design_32 derives the A6700's"}},
           "ogsqa_zve10m2_v1": {"row": 214, "h": 3876, "p": 80, "pav": (165, 191), "margin_rule": False, "a6700": "ogsq_a6700_v1",
                                "ported_from": {"design": "ogsq_a6700_v1", "how": "the window a contributor chose for the A6700 (reported working there, no logs seen), "
                                                "every byte derived from the ZV-E10 II's files as build_og_a6700.sensor_designs derives the A6700's"}}}


def sensor_designs():
    ids, idx, icrop, geo, col, facts = check_sensor_facts()
    M = G.F.Model(G.A)
    rules, column_like = G.fit_rules(M)
    p8, pd, p3 = G.pair(PAIR), G.pair(DCI), G.pair(P830)
    selftest = {}
    for name, base, frm, want, to, fw, cw, target in (("dci_from_3356_pair", p8, GEOM["8c0"], pd, GEOM["dci"], 5976, 5952, (4624, 2438)),
                                                      ("3356_pair_from_dci", pd, GEOM["dci"], p8, GEOM["8c0"], 5976, 5952, OUT),
                                                      ("crop_pair_from_itself", p3, GEOM["830"], p3, GEOM["830"], 5636, 5612, OUT)):
        mod = G.apply_rules(rules, base, frm, to)
        got, _ = G.N.assemble(M, mod, target, frame=(fw, to[0]), crop=(12, 4, cw, to[0] - 8), mirror_as=base)
        selftest[name] = {h: [hex(o) for o in range(0, SIZE, 2) if got[h][o:o + 2] != want[h][o:o + 2]] for h in "LR"}
        print(f"self-test {name}: fields that differ L {len(selftest[name]['L'])} R {len(selftest[name]['R'])}")
    assert selftest["dci_from_3356_pair"] == {"L": ["0x5ac"], "R": ["0x5ac"]} == selftest["3356_pair_from_dci"] and selftest["crop_pair_from_itself"] == {"L": [], "R": []}
    built, stages, comparisons = {}, {}, {}
    cells_by = {}
    for name, w in WINDOWS.items():
        cells, sf = window_cells(idx, geo, 1, w["row"], w["h"], w["p"], margin_rule=w["margin_rule"])
        new = (w["h"] + 8, w["p"], sf["f2"], w["row"])
        assert new[0] <= RAW_ROWS_NEW, "the first stage does not fit the raw write buffer of dmmwb_zve10m2_v1"
        rec = records_pair(M, rules, p8, GEOM["8c0"], new, 5976, 5952)
        lint, _ = G.LINT.lint_design_records(rec["L"], rec["R"])
        broken = {k: d for k, (ok, d) in lint.items() if not ok}
        assert not broken, (name, broken)
        lrc, fields = {}, {}
        for h in "LR":
            k = G.LINT.lrc(rec[h])
            lrc[h] = {"input": list(k["in"]), "output": list(k["out"]), "step_q12": list(k["step"]), "start": list(k["start"])}
            assert k["in"][1] == new[0] and u16(rec[h], 0x95E) == w["row"] and tuple(k["out"]) == tuple(G.LINT.lrc(p8[h])["out"])
            assert rec[h][0x174:0x1D8] == p8[h][0x174:0x1D8], "something after the first stage moved"
            fields[h] = sum(rec[h][x:x + 2] != p8[h][x:x + 2] for x in range(0, SIZE, 2))
        cells_by[name] = cells
        built[name] = (cells, sf, new, rec, lrc, fields)
    st = stored(cells_by)
    for name, w in WINDOWS.items():
        cells, sf, new, rec, lrc, fields = built[name]
        for system in st:
            ch = sorted(m for m in st[system]["stock"] if st[system]["stock"][m] != st[system][name][m])
            assert ch == sorted(MODES), (name, system, [hex(m) for m in ch])
        variants = {}
        for m in MODES:
            variants[m] = {}
            for system in ("ntsc", "pal"):
                s, d = bytearray(st[system]["stock"][m]), bytearray(st[system][name][m])
                assert s[4:8] == b"\x01\x01\x01\x01" and len(s) == 0x170
                d[6], d[7] = w["pav"]
                assert (u16(d, 0x66), u16(d, 0x8C)) == (w["h"], w["p"]), (name, hex(m), system)
                variants[m][system] = (bytes(s), bytes(d))
        offs = sorted({k for m in MODES for s, d in variants[m].values() for k in range(0x170) if s[k] != d[k]})
        assert offs[:2] == [6, 7] and 2 < len(offs) <= 128
        stored_out, rec_ev = {}, {}
        for m in MODES:
            pick = lambda b: bytes(b[k] for k in offs)
            sets = [pick(variants[m][sy][j]) for sy in ("ntsc", "pal") for j in (0, 1)]
            assert len(set(sets)) == 4, f"{name} {m:#x}: the NTSC/PAL stock/new byte sets are not all different at the sites"
            stored_out[hex(m)] = {"index": ids.index(m), "offsets_that_differ": [hex(k) for k in offs],
                                  **{sy: {"stock": variants[m][sy][0].hex(), "design": variants[m][sy][1].hex()} for sy in ("ntsc", "pal")}}
            rec_ev[hex(m)] = {sy: {hex(k): [u16(variants[m][sy][0], k), u16(variants[m][sy][1], k)] for k in range(0, 0x170, 2)
                                   if variants[m][sy][0][k:k + 2] != variants[m][sy][1][k:k + 2]} for sy in ("ntsc", "pal")}
        sites = [{"kind": "S", "addr": hex(a), "old": o.hex(), "new": n.hex(), "where": "file", "note": note} for a, o, n, note in cells]
        for h in "LR":
            sites.append({"kind": "R", "addr": hex(PAIR[h]), "old": p8[h].hex(), "new": bytes(rec[h]).hex(), "where": "file",
                          "note": f"{'left' if h == 'L' else 'right'} picture record of modes 0x830/0x880/0x890/0x8c0/0x8d0: first stage {new[0]} rows (crop 5952 x {w['h']}), "
                                  f"squeezed by Lrc into the stock {OUT[0]} x {OUT[1]} front end; {fields[h]} fields differ"})
        sites.sort(key=lambda s: int(s["addr"], 16))
        cmp67 = against_a6700(w["a6700"], sites, stored_out, w["pav"])
        comparisons[name] = cmp67
        print(f"  {name} against {w['a6700']}: {cmp67['sites_equal']} sites byte-equal, {len(cmp67['sites_differing_only_in_the_stock_pointer_words'])} differ only in "
              f"the stock pointer words; {len(cmp67['stored_records'])} stored records equal but for their mode id")
        default = name == "ogsq_zve10m2_v1"
        design = {"design": name, "build": BUILD, "camera": CAMERA,
                  "title": f"ZV-E10 II open gate, sensor side{' (the default)' if default else ' (the alternative: the A6700 contributor window)'}: 5952 x {w['h']} window "
                           f"from row {w['row']} in modes 0x830/0x880/0x890/0x8c0/0x8d0, first stage 5976 x {new[0]} squeezed into the stock {OUT[0]} x {OUT[1]} "
                           f"front end, vertical sampling ratio {w['pav'][0]}/{w['pav'][1]}",
                  "artifact": "cpapp-b.bin", "artifact_sha256": SHA, "generated_by": "build/build_og_zve10m2.py", "ported_from": w["ported_from"],
                  "modes": [hex(m) for m in MODES], "mode_indices": idx,
                  "modes_note": "the A6700's 4K group (its indices 2, 4, 5, 6, 7) under this body's names: the ZV-E10 II's mode-id table holds 0x820/0x830, "
                                "0x880/0x890 and 0x8c0/0x8d0 swapped, so its index 2 is 0x830 and its crop mode (index 3) is 0x820",
                  "summary": {"window": [5952, w["h"]], "window_row": w["row"], "stock_window": [5952, 3348], "stock_window_row": 406, "first_stage": [5976, new[0]],
                              "front_end": list(OUT), "pdaf": sf, "lrc": lrc, "record_fields_changed": fields,
                              "sites": len(sites), "bytes": sum(len(s["old"]) // 2 for s in sites), "sensor_cells": len(cells), "records": 2,
                              "picture_aspect": round(5952 / w["h"], 4), "file_aspect": 1.5,
                              "rows_read": {"stock": 3360, "this": w["h"] + 12, "ends_at_row": w["row"] - 6 + w["h"] + 12, "limit_in_stock_modes": SENSOR_ROWS_END},
                              "first_row_register": {"stock": 406 + 81, "this": w["row"] + 81,
                                                     **({"note": "its high byte (matrix row 4) becomes 0; every stock movie window has 1, 2 or 3 there (the FX30 kit v2 "
                                                                 "writes the same value and records)"} if w["row"] + 81 < 256 else {})},
                              "expected_working_state": {"crop": [5952, w["h"]], "front_end": list(OUT), "second_scaler_takes": "the whole front end", "file": [3840, 2560]}},
                  "patches": sites, "record_size": 0x170, "stored_records": stored_out,
                  "stored_record_note": "RAM, filled by the camera at start-up from the tables (60 Hz table on NTSC, 50 Hz on PAL); records base = the drive-parameter "
                                        "object's +0x10 (0x21a7e44 in the file's table map) + index x 0x170; the write level finds each record through the pointer chain "
                                        "IMAGER 0x1459c00 -> control -> +0x69c and takes the variant all five hold",
                  "stored_record_extra": [{"offset": "0x6", "old": "01", "new": "%02x" % w["pav"][0], "note": "vertical sampling ratio, numerator"},
                                          {"offset": "0x7", "old": "01", "new": "%02x" % w["pav"][1], "note": "vertical sampling ratio, denominator"}],
                  "against_the_a6700_design": cmp67,
                  "not_shown": ["anything on a camera: nothing of this kit has run on a ZV-E10 II",
                                "which menu setting picks which of the five modes (the mode-id names differ from the A6700's; the tables, not the names, decide)"]
                               + (["that the sensor takes a first-row register below 256 on this body (it does on FX30s with kit v2)"] if w["row"] + 81 < 256 else []),
                  "evidence": ["evidence/zve10m2/sensor/ogsq_zve10m2_selftest.json", f"evidence/zve10m2/sensor/{name}_stored_records_emu.json",
                               "evidence/zve10m2/sensor/rc_fit_zve10m2_emu.json (build/emu_rc_fit_zve10m2.py)"]}
        if not default:
            design["summary"]["aspect_note"] = (f"the window is 5952:{w['h']} = {5952 / w['h']:.4f}, the 3840 x 2560 file 1.5: shown at 1:1 pixels the picture is "
                                                f"{(5952 / w['h'] / 1.5 - 1) * 100:.2f} % too tall")
        write(name, design)
        EV.mkdir(parents=True, exist_ok=True)
        (EV / f"{name}_stored_records_emu.json").write_text(json.dumps({
            "about": f"Stored drive-parameter records (0x170 bytes) from the ZV-E10 II's own calculator 0x35c6bc (build/emu_drvparam.py zve10m2_102), stock and with "
                     f"{name}'s cells, plus the vertical sampling ratio at +6/+7, with the 60 Hz (ntsc) and the 50 Hz (pal) timing table. Words that change, per mode.",
            "records_base_in_emulation": hex(E.CONSTS[BUILD]["fields"][0x10]), "record_bytes": 0x170, name: rec_ev}, indent=1) + "\n", encoding="utf8", newline="\n")
        stages[name] = new
        print(f"{name}: {len(sites)} sites ({len(cells)} cells, 2 records), {design['summary']['bytes']} bytes; {len(offs)} bytes of each of 5 stored records, 2 variants")
        print("  phase-detect:", {k: sf[k] for k in ("pdaf_rows", "first_block", "first_pdaf_row", "blocks_inside_by_the_stock_rule", "last_block_carried", "f2", "readout_length")})
    # the two designs change the same places (so they refuse each other and one check reads both), the 3:2 one one place more
    a_, b_ = ({p["addr"]: p["new"] for p in json.loads((DES / f"{n}.json").read_text(encoding="utf8"))["patches"]} for n in WINDOWS)
    assert set(b_) <= set(a_) and len([x for x in b_ if a_[x] == b_[x]]) < len(b_) // 2
    (EV / "ogsq_zve10m2_selftest.json").write_text(json.dumps({
        "about": "build/build_og_zve10m2.py: what the image holds (asserted), and the row model's self-test: fitted on the ZV-E10 II's pairs 0xcca5b0 (3356 rows), "
                 "0xcc5f60 (3148 rows, DCI) and 0xcc8e40 (3164 rows, the crop mode), with build_fhnative.assemble it rebuilds each real pair from another",
        "image_facts": facts, "rules": {h: {hex(o): f"{k[0]}*{k[1]}" for o, k in sorted(rules[h].items())} for h in "LR"},
        "fields_left_stock_column_or_output_dependent": {h: [hex(o) for o in v] for h, v in column_like.items()},
        "rebuilds": selftest, "exact": True, "against_the_a6700_designs": comparisons,
        "places_only_in_ogsq_zve10m2_v1": sorted(set(a_) - set(b_))}, indent=1) + "\n", encoding="utf8", newline="\n")
    for system in ("ntsc", "pal"):
        (EV / f"drvparam_stock_zve10m2_102{'' if system == 'ntsc' else '_pal'}.json").write_text(json.dumps({
            "build": BUILD, "system": system, "timing_table": "0xd5c308 (60 Hz)" if system == "ntsc" else "0xd5c5f0 (50 Hz) in place of 0xd5c308",
            "image_patches": [], "log": [], "modes": {hex(m): {"index": ids.index(m), "error": None, "record": r.hex()} for m, r in st[system]["stock"].items()}},
            indent=1) + "\n", encoding="utf8", newline="\n")
    return stages


# ---------------------------------------------------------------- the raw write buffer

def dmm_design(stage_rows):
    KEY, MEM_ID, NEW, STOCK = 0x57F, 0x43E, RAW_PITCH * RAW_ROWS_NEW, RAW_PITCH * RAW_ROWS_STOCK
    GA, GB = 0x88, 0x8C                            # the A6700's groups 0x8a / 0x8e under this body's ids
    D.use_build(BUILD)
    cfg = P.Config(P.find_file(BUILD), BUILD)
    units = cfg.units_by_key[KEY]
    assert cfg.ids_by_key[KEY] == [MEM_ID] and len(units) == 4 and all(u["size"] == STOCK for u in units) and NEW % 128 == 0
    groups = {}
    for u in units:
        groups.setdefault(u["group"]["gid"], []).append(u)
    assert sorted(groups) == [GA, GB] and len(groups[GA]) == 3 and len(groups[GB]) == 1
    g_a, g_b = groups[GA][0]["group"], groups[GB][0]["group"]
    assert g_a["parent"] == 0x6FA and [x["key"] for x in g_a["units"]] == [KEY] * 3
    assert g_b["parent"] == 0x74D and [x["key"] for x in g_b["units"]] == [KEY, 0x634, 0x634, 0x635, 0x635, 0x2DA]
    need = {GA: 3 * NEW, GB: NEW + sum(x["size"] for x in g_b["units"][1:])}
    parent = {0x6FA: min(cfg.parent_sizes(0x6FA)), 0x74D: min(cfg.parent_sizes(0x74D))}
    assert need[GA] <= parent[0x6FA] and need[GB] <= parent[0x74D], (need, parent)
    assert stage_rows * RAW_PITCH <= NEW and stage_rows * RAW_PITCH > STOCK
    rec = lambda u: cfg.ram("unit_records", u["seq"] * 0x14)
    sites = [{"ram_address": hex(rec(u) + 12), "what": f"size of a key {KEY:#x} record of group {u['group']['gid']:#x} (parent key {u['group']['parent']:#x})",
              "file_offset_of_the_same_field": hex(u["at"] + 12), "old": struct.pack("<I", STOCK).hex(), "new": struct.pack("<I", NEW).hex(),
              "old_value": STOCK, "new_value": NEW} for u in units]
    parents = [{"ram_address": hex(rec(u)), "key": hex(u["key"]), "size": u["size"], "file_hex": cfg.data[u["at"]:u["at"] + 0x14].hex()}
               for k in (0x6FA, 0x74D) for u in cfg.units_by_key[k]]
    recs = [{"ram_address": hex(rec(u)), "site_off": 12, "file_hex": cfg.data[u["at"]:u["at"] + 0x14].hex()} for u in units]
    busy = sorted({x["key"] for g in (g_a, g_b) for x in g["units"]} - {0x2DA})
    assert busy == [0x57F, 0x634, 0x635] and all(len(cfg.units_by_key[k]) == (4 if k == KEY else 2) for k in busy)
    # the DMM server's page of pointers, as the write level reads it (DMM_GLOBALS + G_WORKSPACE / G_UNITS)
    assert (D.G_WS, D.G_UNITS) == (0x1638724, 0x1638278) and D.G_WS & ~0xFFF == D.G_UNITS & ~0xFFF == 0x1638000

    def run(plan, apply_first=True):
        s = D.Server(cfg.data, cfg)
        assert s.init() == 0 and s.cur == len(cfg.data) and not s.fatal
        assert all(s.u32(int(x["ram_address"], 16)) == STOCK for x in sites), "the RAM copy is not where parse_dmmcfg.RAM says"
        if apply_first:
            for gid in groups:
                s.set_size(KEY, gid, NEW)
            assert all(bytes(s.uc.mem_read(int(x["ram_address"], 16), 4)).hex() == x["new"] for x in sites)
        out = []
        for step in plan:
            if step == "apply":
                for gid in groups:
                    s.set_size(KEY, gid, NEW)
                out.append({"step": "apply"})
            elif step[0] == "open":
                out.append(s.open(step[1]))
            else:
                out.append(s.free(step[1]))
        return s, out

    n_open = 8
    plan = [("open", MEM_ID)] * n_open + [("open", 0x4B7), ("open", 0x4B8)]
    s, res = run(plan)
    s0, res0 = run(plan, apply_first=False)
    ok = [o for o in res[:n_open] if o["ok"]]
    ok0 = [o for o in res0[:n_open] if o["ok"]]
    assert ok and len(ok) == len(ok0) and all([x["size"] for x in o["extents"]] == [NEW] for o in ok) and all([x["size"] for x in o["extents"]] == [STOCK] for o in ok0)
    spans = sorted((int(x["address"], 16), int(x["address"], 16) + x["size"]) for o in res if o.get("ok") for x in o["extents"])
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "opened units overlap"
    bases = {k: sorted(cfg.bases(k)) for k in parent}
    assert all(any(b <= lo and hi <= b + parent[k] for k in parent for b in bases[k]) for lo, hi in spans), "a unit lies outside its parent"
    frees = [s.free(n) for n in range(len(res)) if res[n].get("ok")]
    assert all(f["ok"] for f in frees) and not s.fatal and not [o for o in s.objects() if o["in_use"]]
    s2, res2 = run([("open", MEM_ID), "apply", ("open", MEM_ID), ("free", 0), ("free", 1), ("open", MEM_ID)], apply_first=False)
    o2 = [o for o in res2 if o.get("step") == "open"]
    # against the A6700's dmmwb_a6700_v1: the same four words (other RAM addresses), the same records but for the group ids
    d67 = json.loads((DES / "dmmwb_a6700_v1.json").read_text(encoding="utf8"))
    assert sorted((x["old"], x["new"]) for x in d67["sites"]) == sorted((x["old"], x["new"]) for x in sites)
    design = {"design": "dmmwb_zve10m2_v1", "build": BUILD, "camera": CAMERA,
              "title": f"Memory-only DMM change: the movie raw write buffer (memory id {MEM_ID:#x}, key {KEY:#x}) grows from {RAW_PITCH} x {RAW_ROWS_STOCK} to "
                       f"{RAW_PITCH} x {RAW_ROWS_NEW} ({NEW:,} bytes) in both layouts that offer it: group {GA:#x} (three units, parent key 0x6fa) and group {GB:#x} "
                       f"(parent key 0x74d)",
              "artifact": "coprocessor RAM (the DMM server's copy of /cp/DmmCfg.bin); no file is changed", "dmmcfg_sha256": hashlib.sha256(cfg.data).hexdigest(),
              "cpapp_sha256": SHA, "generated_by": "build/build_og_zve10m2.py", "ported_from": {"design": "dmmwb_a6700_v1", "build": "a6700_200"},
              "summary": {"sites": len(sites), "bytes": 4 * len(sites), "unit_size": NEW, "stock_unit_size": STOCK, "pitch": RAW_PITCH, "stock_rows": RAW_ROWS_STOCK,
                          "new_rows": RAW_ROWS_NEW, "largest_first_stage_rows": stage_rows, "first_stage_bytes": stage_rows * RAW_PITCH,
                          "group_%#x" % GA: {"units": 3, "need": need[GA], "parent_key": "0x6fa", "parent_size": parent[0x6FA], "left_free": parent[0x6FA] - need[GA]},
                          "group_%#x" % GB: {"units": 1, "need": need[GB], "parent_key": "0x74d", "parent_size": parent[0x74D], "left_free": parent[0x74D] - need[GB],
                                             "other_units": [[hex(x["key"]), x["size"]] for x in g_b["units"][1:]]},
                          "fit_for_the_write_level": {"unit_size": NEW, "units_that_must_fit_each_parent": 3,
                                                      "note": "three units of the new size fit both parents' records (0x6fa: 74,448,896; 0x74d: 81,788,928); group %#x's "
                                                              "own need (one unit and the five others) is checked here, not by the level" % GB}},
              "dmm_ram": {"unit_records_base": hex(cfg.ram("unit_records", 0)), "group_records_base": hex(cfg.ram("group_records", 0)), "workspace_ptr_addr": hex(D.G_WS),
                          "units_ptr_addr": hex(D.G_UNITS), "globals_page": "0x1638000 (workspace +0x724, unit objects +0x278)", "ws_units_at": "0x107e0",
                          "n_obj": 0x580, "obj_size": 0x50, "busy_keys": [hex(k) for k in busy]},
              "precondition": "no unit object of key 0x57f, 0x634 or 0x635 exists in a division still in force when the words are written (the write level checks the DMM "
                              "server's unit objects and writes nothing otherwise): with the camera on stills after a cold boot, no movie buffer is open",
              "restore": "write the old words back under the same condition, or cold boot (the tables are rebuilt from /cp/DmmCfg.bin)",
              "sites": sites, "unit_record_guards": recs, "parent_guards": parents,
              "checked_in_the_firmware_allocator": {
                  "tool": "build/emu_dmm_server.py --build zve10m2_102 (the ZV-E10 II's own DMM server code, alone; see its header for what is made up)",
                  "applied_before_any_open": {"opens_of_0x43e": [o["extents"] or o["result"] for o in res[:n_open]], "open_0x4b7": res[n_open]["extents"] or res[n_open]["result"],
                                              "open_0x4b8": res[n_open + 1]["extents"] or res[n_open + 1]["result"], "all_inside_a_parent_and_disjoint": True, "all_freed": True},
                  "stock_control": {"opens_of_0x43e": [o["extents"] or o["result"] for o in res0[:n_open]]},
                  "same_number_of_buffers_as_stock": len(ok) == len(ok0),
                  "written_while_a_stock_buffer_is_open": {"open_before": o2[0]["extents"], "open_while_it_is_in_use": o2[1]["extents"] or o2[1]["result"],
                                                           "open_after_both_were_freed": o2[2]["extents"] or o2[2]["result"]}},
              "against_the_a6700_design": "dmmwb_a6700_v1: the same four words (old and new), the same layouts under other group ids (0x8a/0x8e there)",
              "not_shown": ["that the image hardware takes the taller stage once the buffer is large enough",
                            "what the camera has open when the words are written (the write level checks it and writes nothing if a movie buffer exists)"]}
    write("dmmwb_zve10m2_v1", design, [(x["ram_address"], x["new"]) for x in sites])
    print(f"dmmwb_zve10m2_v1: {len(sites)} sites {[x['ram_address'] for x in sites]} {STOCK:,} -> {NEW:,}; buffers opened with the change: {len(ok)} (stock {len(ok0)}); "
          f"left free: 0x6fa {parent[0x6FA] - need[GA]:,}, 0x74d {parent[0x74D] - need[GB]:,}")
    return cfg


# ---------------------------------------------------------------- the output size and the 5.7K coprocessor words (the A7 IV's designs, translated)
# 2026-12-23: the kit no longer uses the og57cp_zve10m2_v1 written here. og57cp_zve10m2_v2 (modding/designs) leaves the unit-count setting alone, because the camera saves it,
# and changes one instruction of the split rule instead: 0x48399c, 0221002c -> 0421002c. Its other words are v1's.

A7IV_SIZE_ENTRIES, A7IV_SETTING = (0x143C7B4, 0x143C7C4), (0x143C9B0, 0x143C9C0)
SPLIT_READ, SETTING = 0x4839AA, 0x15FF090          # the split rule reads byte [0x15ff080 + 0x10] (A6700: 0x4b515c, 0x199eeb0; A7 IV: 0x430d5c, 0x143c9b8)
SIZE_TABLE = 0x15FEE5C


def dmm_tables(build):
    D.use_build(build)
    cfg = P.Config(P.find_file(build), build)
    s = D.Server(cfg.data, cfg)
    assert s.init() == 0 and not s.fatal
    rows, a = [], P.RAM[build]["id_rows"]
    while True:
        i, p = struct.unpack("<II", s.uc.mem_read(a, 8))
        if i == 0xFFFFFFFF:
            break
        rows.append((a, i, p))
        a += 8
    return s, cfg, rows


def word_designs():
    t, srows, _ = emu_size_table.table(BUILD)
    assert t == SIZE_TABLE and srows[8] == (3840, 2160, 0x43E) and srows[9] == (3840, 2160, 0x2D9) and srows[3] == (8192, 4320, 0x43F)
    assert srows == emu_size_table.table("a6700_200")[1], "the size table is not the A6700's"
    assert ops(SPLIT_READ, 3) == [("movw", "r2, #0xf080"), ("movt", "r2, #0x15f"), ("ldrb", "r2, [r2, #0x10]")], "the split rule's read of the setting is not where it was found"
    known = {}
    for k, (w, h, mid) in enumerate(srows):
        for j, b in enumerate(struct.pack("<2HI", w, h, mid)):
            known[t + 8 * k + j] = b
    assert SETTING > IMAGE_END, "the setting is not zero-initialised data"
    for j in range(16):
        known.setdefault(SETTING - 8 + j, 0)
    s, cfg, rows_n = dmm_tables(BUILD)
    for a, i, p in rows_n:
        for j, b in enumerate(struct.pack("<II", i, p)):
            known[a + j] = b
        q = p
        while True:
            k = struct.unpack("<I", s.uc.mem_read(q, 4))[0]
            for j, b in enumerate(struct.pack("<I", k)):
                known[q + j] = b
            q += 4
            if k == 0xFFFFFFFF:
                break
    by_id_n = {i: (a, p) for a, i, p in rows_n}
    _, _, rows_a = dmm_tables("a7iv_602")
    by_row_a = {a: (i, p) for a, i, p in rows_a}
    by_id_a = {i: (a, p) for a, i, p in rows_a}
    D.use_build(BUILD)
    KEYS_A = P.RAM["a7iv_602"]["id_keys"]
    moves = [(A7IV_SIZE_ENTRIES, t + 8 * 8 - A7IV_SIZE_ENTRIES[0]), (A7IV_SETTING, SETTING - 8 - A7IV_SETTING[0])]

    def key_list(ptr_a):
        ids_ = [i for i, (a, p) in by_id_a.items() if p == ptr_a]
        assert len(ids_) == 1, (hex(ptr_a), ids_)
        return by_id_n[ids_[0]][1]

    def tr_addr(a, n):
        for (lo, hi), sh in moves:
            if lo <= a and a + n <= hi:
                return a + sh
        if a in by_row_a or a - 4 in by_row_a:
            row = a if a in by_row_a else a - 4
            return by_id_n[by_row_a[row][0]][0] + (a - row)
        if KEYS_A <= a < KEYS_A + 0x2000:
            return key_list(a)
        raise SystemExit(f"no ZV-E10 II counterpart for {a:#x}")

    def tr_bytes(b):
        if len(b) in (4, 8):
            return struct.pack("<%dI" % (len(b) // 4), *[key_list(v) if KEYS_A <= v < KEYS_A + 0x2000 else v for v in struct.unpack("<%dI" % (len(b) // 4), b)])
        return b

    def held(a, b, what):
        bad = [hex(a + j) for j, x in enumerate(b) if known.get(a + j) != x]
        assert not bad, f"{what} at {a:#x}: not what the ZV-E10 II holds ({bad[:4]})"

    regions = {"size_table": [hex(t), hex(t + 0x80)], "unit_count_setting": [hex(SETTING - 8), hex(SETTING + 8)],
               "dmm_id_rows": [hex(rows_n[0][0]), hex(rows_n[-1][0] + 8)], "dmm_key_lists": [hex(P.RAM[BUILD]["id_keys"]), hex(P.RAM[BUILD]["id_keys"] + 0x2000)]}
    for src, name, a67 in (("outsz2560_v1", "outsz2560_zve10m2_v1", "outsz2560_a6700_v1"), ("og57cp_v3", "og57cp_zve10m2_v1", "og57cp_a6700_v1")):
        d = json.loads((DES / f"{src}.json").read_text(encoding="utf8"))
        sites, guards = [], []
        for x in d["sites"]:
            a, old, new = int(x["ram_address"], 16), bytes.fromhex(x["old"]), bytes.fromhex(x["new"])
            c = tr_addr(a, 4)
            o2, n2 = tr_bytes(old), tr_bytes(new)
            held(c, o2, f"{name} site")
            sites.append({"ram_address": hex(c), "old": o2.hex(), "new": n2.hex(), "note": x["note"] + f" [A7 IV {a:#x}]"})
        for g in d["guards"]:
            a, b = int(g["ram_address"], 16), bytes.fromhex(g["bytes"])
            c = tr_addr(a, len(b))
            b2 = tr_bytes(b) if (a in by_row_a or a - 4 in by_row_a) else b
            held(c, b2, f"{name} guard")
            guards.append({"ram_address": hex(c), "bytes": b2.hex(), "note": g["note"] + f" [A7 IV {a:#x}]"})
        sa = [int(x["ram_address"], 16) for x in sites]
        assert len(set(sa)) == len(sa) and all(v % 4 == 0 for v in sa) and all(v > IMAGE_END for v in sa), "a site is not a RAM word"
        for g in guards:
            ga, gn = int(g["ram_address"], 16), len(g["bytes"]) // 2
            assert not any(ga < v + 4 and v < ga + gn for v in sa), "a guard overlaps a site"
        # against the A6700's translation of the same design: the same words in the same order (addresses and key-list pointers differ)
        d6 = json.loads((DES / f"{a67}.json").read_text(encoding="utf8"))
        assert len(d6["sites"]) == len(sites) and len(d6["guards"]) == len(guards)
        same_values = [(x["old"], x["new"]) == (y["old"], y["new"]) for x, y in zip(sites, d6["sites"])]
        res = {"design": name, "build": BUILD, "camera": CAMERA, "title": d["title"] + " (ZV-E10 II 1.02)", "kind": "ram_words",
               "artifact": "cpapp-b.bin, RAM only (tables the coprocessor builds after start-up; none of the words is in the file)", "artifact_sha256": SHA,
               "generated_by": "build/build_og_zve10m2.py", "ported_from": {"design": src, "build": "a7iv_602", "as_on_the_a6700": a67},
               "table": "ZV-E10 II: movie size table 0x15fedd8 + 0x84 (set-up 0x4798d8), unit-count setting 0x15ff090 (the split rule reads byte [0x15ff080 + 0x10] "
                        "at 0x4839aa), memory manager id rows 0x2183ce0 and key lists 0x2185ce0",
               "regions_a_site_or_guard_may_lie_in": regions, "summary": dict(d["summary"], sites=len(sites), bytes=4 * len(sites)), "sites": sites, "guards": guards,
               "against_the_a6700_design": {"design": a67, "sites_with_the_same_old_and_new_words": sum(same_values), "of": len(sites),
                                            "note": "a word that differs is a memory-manager key-list pointer (another RAM address on each body)"},
               "checked_against": ["build/emu_size_table.py zve10m2_102 (the ZV-E10 II's set-up 0x4798d8 run alone): the size-table words and guards",
                                   "build/emu_dmm_server.py --build zve10m2_102 (the ZV-E10 II's DMM set-up on its DmmCfg.bin): the id rows and key lists",
                                   "assumed, guarded: the 16 bytes around the unit-count setting are zero on the camera (zero-initialised data; read as zero on the A7 IV)"]}
        if src == "og57cp_v3":
            assert 0x587 not in cfg.units_by_key and by_id_n[0x446][0] and 0x43F not in by_id_n, "id 0x446 / 0x43f are not as on the A7 IV"
            s2, _, _ = dmm_tables(BUILD)
            before = s2.open(0x43F)
            s2, _, _ = dmm_tables(BUILD)
            for x in sites:
                a = int(x["ram_address"], 16)
                if P.RAM[BUILD]["id_rows"] <= a < P.RAM[BUILD]["id_keys"]:
                    assert bytes(s2.uc.mem_read(a, 4)) == bytes.fromhex(x["old"])
                    s2.uc.mem_write(a, bytes.fromhex(x["new"]))
            opens = [s2.open(0x43F) for _ in range(4)]
            got = [[e["size"] for e in o["extents"]] for o in opens if o["ok"]]
            assert not before["ok"] and got and all(g == [30824400] for g in got), (before, opens)
            res["checked_in_the_firmware_allocator"] = {"tool": "build/emu_dmm_server.py --build zve10m2_102", "open_0x43f_stock": before["result"],
                                                        "opens_0x43f_with_the_change": [o["extents"] or o["result"] for o in opens],
                                                        "id_0x446": "cannot be opened on stock either: no layout has a unit of its key 0x587"}
            res["what_the_file_holds"] = ("the first stage is unchanged: the second scaler ENLARGES the 4336 x 2438 front-end picture to 5760 x 3840 (1.33 x wide, 1.575 x high). "
                                          "The 5760 x 3840 file holds no more detail than the 3840 x 2560 one (the A7 IV's og57cp_v3 state, F710), not real 5.7K rows")
        write(name, res, [(x["ram_address"], x["new"]) for x in sites])
        print(name, [(x["ram_address"], x["old"], x["new"]) for x in sites], len(guards), "guards;", f"{sum(same_values)} of {len(sites)} words as on the A6700")


def mode_table():
    """evidence/zve10m2/sensor/modes_zve10m2_102.json: per drive mode its matrix column, picture records, window and the two timing rows.
    The rate is HMAX x VMAX against the 4K 24p row's (index 6, 340 x 4410 in the 60 Hz table = 23.976 fps, the A6700's 0x8c0; named 0x8d0 here):
    it is what the tables give, NOT a reading of
    the code that picks a mode for a menu setting (not traced)."""
    ids = list(struct.unpack_from("<%dI" % NMODES, X, IDS - B))
    col = struct.unpack_from("<%dI" % NMODES, X, COLMAP - B)
    f = E.CONSTS[BUILD]["fields"]
    sel, _ = S.records(BUILD)
    # the reference: the 60 Hz row the A6700 names 0x8c0 (its index 6, 340 x 4410). Index 6 is called 0x8d0 on this body, so the 23.98p row
    # carries the name 0x8d0 here, and 0x8c0 (index 7) has the row of the A6700's 0x8d0
    t6 = struct.unpack_from("<3I", X, f[0x2C] - B + 24 * 6)
    assert t6[:2] == (340, 4410) and ids[6] == 0x8D0
    ref = 340 * 4410 * 24000 / 1001
    rows = {}
    for i, m in enumerate(ids):
        ta, tb = (struct.unpack_from("<3I", X, f[k] - B + 24 * i) for k in (0x2C, 0x30))
        crop, s0, ro = table_row(CROP, i), table_row(S0, i), table_row(RO, i)
        rows[hex(m)] = {"index": i, "matrix_column": col[i], "picture_records": [hex(r) for r in sel[m]], "window": [s0[4], s0[13]], "window_row": crop[3],
                        "readout_length": ro[6], "timing_60hz": {"hmax": ta[0], "vmax": ta[1], "word": hex(ta[2]), "frames_per_second_if_index_6_is_23.976": round(ref / (ta[0] * ta[1]), 3)},
                        "timing_50hz": {"hmax": tb[0], "vmax": tb[1], "word": hex(tb[2]), "frames_per_second_if_index_6_is_23.976": round(ref / (tb[0] * tb[1]), 3)}}
    (EV / "modes_zve10m2_102.json").write_text(json.dumps({"about": mode_table.__doc__, "modes": rows}, indent=1) + "\n", encoding="utf8", newline="\n")
    for m in MODES + (MODE_CROP,):
        r = rows[hex(m)]
        print(f"  mode {m:#06x} (index {r['index']}): column {r['matrix_column']}, window {r['window'][0]} x {r['window'][1]} from row {r['window_row']}, read-out {r['readout_length']}; "
              f"60 Hz {r['timing_60hz']['hmax']} x {r['timing_60hz']['vmax']} ({r['timing_60hz']['frames_per_second_if_index_6_is_23.976']}), "
              f"50 Hz {r['timing_50hz']['hmax']} x {r['timing_50hz']['vmax']} ({r['timing_50hz']['frames_per_second_if_index_6_is_23.976']})")


def main():
    EV.mkdir(parents=True, exist_ok=True)
    mode_table()
    stages = sensor_designs()
    dmm_design(max(s[0] for s in stages.values()))
    word_designs()


if __name__ == "__main__":
    main()
