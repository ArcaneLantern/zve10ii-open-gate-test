# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 jeromykovatana (contributor; see NOTICE)
# The saved 5.7K setting (kit 0.4): its cause was found by jeromykovatana (https://github.com/jeromykovatana; fx30-open-gate-test issue 31; see NOTICE).
# Their zve10ii-open-gate-test pull request 15 has the same one-instruction form, for that camera.
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Write zve10m2_expected.h for zve10m2read.c from the ZV-E10 II 1.02 files and the port designs (ZV-E10 II port, 2026-11-30).

  C:\\Python313\\python.exe -B gen_zve10m2.py

helper_a6700/gen_a6700.py with this build's files, designs and addresses (modding/ZVE10M2_PORT*.md). Everything the helper compares against
is taken here from the extracted 1.02 update and from the kit's designs in modding/designs. The helper holds no other constant about the
camera except the addresses listed at the top of this file.
  - Hard sites (stock or target, counted): the sensor design's cells and picture records (L5), the raw write buffer's four memory-manager
    words (L13). The alternative sensor design (W5, ogsqa_zve10m2_v1) changes the same places but one (matrix row 4 column 1, which only
    L5 changes): at each place where its bytes differ from L5's the helper also knows them and says TARGETA (the A6700 kit's TARGET32).
  - Soft sites (reported, not counted): the five stored drive-parameter records (computed at start-up from the NTSC or PAL table, with
    run-time bytes; the PC reads the design offsets; also TARGETA for W5's NTSC record), the output-size word and its guards (zero until a
    movie mode has run), the five words of the 5.76K step, the screen words.
  - The two panel-type bytes (rear, second output) are printed after the sites, not judged: the PC gates the screen step on them.
  - Main processor: the encoder side is listed as SPANS, the runs of bytes that any of the kit's main-processor designs changes; per span
    the stock bytes and each design's bytes, as packed records. The helper reports STOCK, or which designs' bytes a span holds. No playback
    designs on this kit.
  - The library must stay under the upload bound of 65,520 bytes, so a site longer than 16 bytes (a picture record, a stored record) is
    held as the SHA-256 of its stock and of its target bytes.
Also writes zve10m2_expected.json (what the PC checks against) and zve10m2_reference.json (what the PC needs to read a dump). Read-only on
the inputs.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD = "zve10m2_102"
EX = ROOT / "work/extracted" / BUILD / "0700_part_image/dev"
EXTRACTED = ROOT / "work/extracted"
DES = ROOT / "modding/designs"

BASE = 0x108000
LABEL = "zve10m2read_v1"
MODEL = "ZV-E10M2 1.02"
VERSION = "1.02"
CP_LO, CP_HI = 0xC0000, 0x2700000                     # coprocessor addresses a read may have: its logs, image and RAM tables
AVCAM_PHYS, AVCAM_RESERVE = 0x401000000, "@0x401000000"   # kemco.txt 1.02: memrsv=0x01000000@0x401000000:ex (ZVE10M2_PORT_ENCODER.md)
ID_FILES = {"/libmpr.so": "nflasha15/lib/libmpr.so", "/libsencore.so": "nflasha15/lib/libsencore.so", "/libJiritsu.so": "nflasha15/lib/libJiritsu.so"}
# four 4 KB pages of coprocessor CODE that no design touches and no other extracted build has (main() checks both): a low code page
# (0x128000), the record selector's page (0x7681b4), the size-table set-up's (0x4798d8) and the register-matrix copy routine's (0x920eda)
ID_PAGES = (0x128000, 0x768000, 0x479000, 0x920000)
# The sensor's register matrix: 154 rows of 20 bytes (the register shadow's address, then one byte per column, 14 columns, 2 spare) and a
# zero row, then the column map (31 words, one per drive mode). ZVE10M2_PORT_SENSOR.md.
MATRIX, MATRIX_ROWS, MROW, COLMAP, IDS, NMODES = 0x105C060, 154, 20, 0x105CC7C, 0xD5BB48, 31
SHADOW = (0x114A9F8, 0x114AE14)
RECS, REC = 0x21A7E44, 0x170
SIZE_TABLE, UNIT_COUNT = 0x15FEE5C, 0x15FF090
SENSOR, SENSORA, DMM, OUTSZ, K16, SCREEN = "ogsq_zve10m2_v1", "ogsqa_zve10m2_v1", "dmmwb_zve10m2_v1", "outsz2560_zve10m2_v1", "og57cp_zve10m2_v2", "lcdfill_zve10m2_v1"
# the main-processor designs, in the order of the helper's DESIGNS mask (bit k = design k), each with the step that applies it, and the
# variant without its MP4 header sites (N19 = L19's v1, J19 = K19's v3): the PC reads those states from these designs' spans
MP_DESIGNS = (("ogfile2560_hs_s_zve10m2_v2", "L19"), ("ogfile57r300m1_zve10m2_v4", "K19"))
MP_NO_META = {"L19": ("ogfile2560_hs_s_zve10m2_v1", "N19"), "K19": ("ogfile57r300m1_zve10m2_v3", "J19")}
LIB_MAX = 65520                                       # the upload bound (ct6_level1_run.LIB_MAX): the header is kept compact for it
UNIT, DESC, DSIZE, CLIP, NDESC = 0x3A8498, 0x3A8538, 0x88, 0x3A643C, 644    # build_ogfile.OTHER_BUILDS["zve10m2_102"]: the ZV-E1's compile
COMB, COMB_ROWS = 0x2A7F80, 14                        # libmpr.so g_videoParamComb
PANEL_REAR, PANEL_SECOND = 0x16D7B48, 0x16D7C78       # panel-type bytes (ZVE10M2_PORT_SCREEN.md): rear expected 3 (3:2); no viewfinder
FRAME_TABLES = {"cpActAfWindow": 0xE37618, "cpActTrackingFrame": 0xE37690}   # 3 rows x 5 aspect columns x (x, y, w, h) u16
# The pages the dump reads beyond the register shadow's and the display pages (those come from lcd_regions_zve10m2.json):
DUMP_FIXED = (("matrix", 0x105C000, 1), ("sizetable", 0x15FE000, 2), ("records", 0x21A7000, 4),
              ("unitrule", 0x483000, 1),              # the split rule's page: the instruction that K16 changes (og57cp_zve10m2_v2)
              # tomco.txt 1.02 (nflasha8): klog_addr 0xE0000 size 0x20000, boottime_addr 0xC0000 (the first 8 of its 32 pages, as the A6700)
              ("kprint", 0xE0000, 32), ("bootlog", 0xC0000, 8),
              # the memory manager: its page of pointers (workspace 0x1638724, unit objects 0x1638278), the unit records' page with the four
              # sites 0x214deb0.., the parents' records 0x214bbcc.., the id rows 0x2183ce0..0x21847a8 and key lists 0x2185ce0..0x2187ce0
              ("dmmglobals", 0x1638000, 1), ("dmmrecs", 0x214D000, 1), ("dmmparents", 0x214B000, 1), ("dmmids", 0x2183000, 2), ("dmmkeys", 0x2185000, 3),
              # the resize module's working structure 0x1329138 and settings 0x16174b0 (build/emu_rc_fit_zve10m2.py ENTRY/WORK/SHIFT)
              ("resizework", 0x1329000, 1), ("resizestate", 0x1617000, 1),
              # CAM_VD_SEQUENCE diagnostic pages (issues #3 / #4: data abort at PC 0x00481c16, LR 0x00481c09, stack return 0x00481ed3,
              # r5 0x01615ab0, r1 0x01615ab4, stack ref 0x01616284, r4/r6/r8 0x01325cf8)
              ("vdseqcode", 0x481000, 2), ("vdseqdata", 0x1615000, 2), ("vdseqctx", 0x1325000, 1))
RESIZE_WORK, RESIZE_SETTINGS = 0x1329138, 0x16174B0
DMM_WORKSPACE, DMM_UNITS = 0x1638724, 0x1638278


def c_bytes(b):
    return "{" + ",".join(str(x) for x in b) + "}"


def design(n):
    d = json.loads((DES / f"{n}.json").read_text(encoding="utf8"))
    assert d.get("build") == BUILD, n
    return d


def lay(designs, av, lm):
    """Per design: {binary: {offset: new byte}}."""
    out = []
    for d in designs:
        ch = {"av-cam.bin": {}, "libmpr.so": {}}
        for p in d["patches"]:
            data = av if p["binary"] == "av-cam.bin" else lm
            o, old, new = int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
            assert data[o:o + len(old)] == old and len(old) == len(new)
            for i, v in enumerate(new):
                ch[p["binary"]][o + i] = v
        out.append(ch)
    return out


def spans(designs, av, lm):
    """The encoder side as spans: {binary: [(offset, stock, [bytes of design k or None])]}. A span is a maximal run of adjacent bytes that
    at least one design changes; a design's bytes for a span are the file's with that design's sites laid over it."""
    out = {}
    laid = lay(designs, av, lm)
    for binary, data in (("av-cam.bin", av), ("libmpr.so", lm)):
        changed = [c[binary] for c in laid]
        offs = sorted(set().union(*[set(c) for c in changed]))
        runs = []
        for o in offs:
            if runs and o == runs[-1][1]:
                runs[-1][1] = o + 1
            else:
                runs.append([o, o + 1])
        rows = []
        for lo, hi in runs:
            stock = data[lo:hi]
            alts = []
            for c in changed:
                b = bytes(c.get(o, data[o]) for o in range(lo, hi))
                alts.append(b if b != stock else None)
            assert any(a is not None for a in alts)
            rows.append((lo, stock, alts))
        out[binary] = rows
    return out


def unique_pages(cp, pages):
    """Each identity page occurs once in this image and nowhere in another extracted build's cpapp-b.bin."""
    others = [p for p in EXTRACTED.glob("*/0700_part_image/dev/nflasha8/cpapp-b.bin") if p.relative_to(EXTRACTED).parts[0] != BUILD]
    assert len(others) >= 10, "the other builds are not here"
    for p in others:
        data = p.read_bytes()
        for a in pages:
            assert data.find(cp[a - BASE:a - BASE + 4096]) < 0, "identity page %#x also in %s" % (a, p.relative_to(EXTRACTED).parts[0])
    for a in pages:
        assert cp.count(cp[a - BASE:a - BASE + 4096]) == 1
    return len(others)


def main():
    cp = (EX / "nflasha8/cpapp-b.bin").read_bytes()
    av = (EX / "nflasha3/av-cam.bin").read_bytes()
    lm = (EX / "nflasha15/lib/libmpr.so").read_bytes()
    og, oga, dm, oz, k16, sc = (design(n) for n in (SENSOR, SENSORA, DMM, OUTSZ, K16, SCREEN))
    sha_cp = hashlib.sha256(cp).hexdigest()
    assert og["artifact_sha256"] == oga["artifact_sha256"] == sha_cp and dm["cpapp_sha256"] == sha_cp
    assert all(d["artifact_sha256"] == sha_cp for d in (oz, k16, sc))
    mp = [design(n) for n, _ in MP_DESIGNS]
    nometa = {st: design(n) for st, (n, _) in MP_NO_META.items()}
    want = {"libmpr.so": hashlib.sha256(lm).hexdigest(), "av-cam.bin": hashlib.sha256(av).hexdigest()}
    assert all(d["artifact_sha256"] == want for d in mp + list(nometa.values()))
    # the variants are their design without its MP4 header sites, byte for byte
    for (n, st), d in zip(MP_DESIGNS, mp):
        full = {(p["binary"], p["file_off"], p["old"], p["new"]) for p in d["patches"]}
        part = {(p["binary"], p["file_off"], p["old"], p["new"]) for p in nometa[st]["patches"]}
        assert part < full and all(p["kind"] == "L4-mp4size" for p in d["patches"] if (p["binary"], p["file_off"], p["old"], p["new"]) not in part), n
    n_others = unique_pages(cp, ID_PAGES)
    out, blobs = [], []

    def blob(b):
        blobs.append(f"static const unsigned char B{len(blobs)}[] = {c_bytes(b)};")
        return f"B{len(blobs) - 1}"

    out.append(f'#define ZVE10M2_LABEL "{LABEL}"\n#define MODEL_TEXT "{MODEL}"\n#define VERSION_TEXT "{VERSION}"\n#define CP_LO {CP_LO:#x}U\n'
               f'#define CP_HI {CP_HI:#x}U\n#define AVCAM_PHYS {AVCAM_PHYS:#x}UL\n#define AVCAM_RESERVE "{AVCAM_RESERVE}"\n#define MP_ALTS {len(mp)}\n'
               f'#define PANEL_REAR {PANEL_REAR:#x}U\n#define PANEL_SECOND {PANEL_SECOND:#x}U')
    out.append("struct id_file { const char *name; unsigned char sha256[32]; };\nstruct id_page { unsigned int address; unsigned char sha256[32]; };\n"
               "struct cp_site { const char *name; unsigned int address, length; const unsigned char *stock, *target, *alt; int soft; };\n"
               "struct av_guard { const char *name; unsigned long offset; unsigned int length; unsigned char sha256[32]; };\n"
               "struct dump_range { const char *name; unsigned int address, pages; };")
    rows = [f'    {{"{n}", {c_bytes(hashlib.sha256((EX / p).read_bytes()).digest())}}},' for n, p in ID_FILES.items()]
    out.append("static const struct id_file id_files[] = {\n" + "\n".join(rows) + "\n};")
    # ---- coprocessor sites
    sites = []                                            # (name, address, stock, target, alt, soft)
    alt_at = {int(p["addr"], 16): bytes.fromhex(p["new"]) for p in oga["patches"]}
    for p in oga["patches"]:
        a, old = int(p["addr"], 16), bytes.fromhex(p["old"])
        assert cp[a - BASE:a - BASE + len(old)] == old
    n = 0
    for p in sorted(og["patches"], key=lambda p: int(p["addr"], 16)):
        a, old, new = int(p["addr"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
        assert cp[a - BASE:a - BASE + len(old)] == old and len(old) == len(new)
        if p["kind"] == "R":
            name = "record_" + ("left" if "left" in p["note"] else "right")
        else:
            name, n = "cell%02d" % n, n + 1
        alt = alt_at.get(a)
        assert alt is None or len(alt) == len(old)
        sites.append((name, a, old, new, alt if alt != new else None, 0))
    # W5 changes no place L5 does not, and leaves exactly one of L5's (a cell) stock
    assert set(alt_at) < {int(p["addr"], 16) for p in og["patches"]}
    only_l5 = [p for p in og["patches"] if int(p["addr"], 16) not in alt_at]
    assert len(only_l5) == 1 and only_l5[0]["kind"] == "S", only_l5
    for k, s in enumerate(dm["sites"]):                   # hard: the memory manager's RAM copy of DmmCfg.bin, filled at start-up
        sites.append((f"rawbuf_size{k}", int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"]), None, 0))
    ids = list(struct.unpack_from("<%dI" % NMODES, cp, IDS - BASE))
    assert set(og["stored_records"]) == set(oga["stored_records"])
    for m, sr in sorted(og["stored_records"].items(), key=lambda kv: kv[1]["index"]):     # soft: computed at start-up, run-time bytes
        assert sr["index"] == ids.index(int(m, 16)) == oga["stored_records"][m]["index"]
        st, tg, al = (bytes.fromhex(x) for x in (sr["ntsc"]["stock"], sr["ntsc"]["design"], oga["stored_records"][m]["ntsc"]["design"]))
        assert len(st) == len(tg) == len(al) == REC and bytes.fromhex(oga["stored_records"][m]["ntsc"]["stock"]) == st and al != tg
        sites.append((f"stored_record_{m}", RECS + sr["index"] * REC, st, tg, al, 1))
    for s in oz["sites"]:                                 # soft: the size table is zero until a movie mode has run
        assert int(s["ram_address"], 16) >= BASE + len(cp)
        sites.append(("outsize", int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"]), None, 1))
    for k, g in enumerate(oz["guards"]):
        sites.append((f"outsize_guard{k}", int(g["ram_address"], 16), bytes.fromhex(g["bytes"]), None, None, 1))
    for k, s in enumerate(k16["sites"]):                  # soft: RAM tables; one of them is the output-size word with another target
        sites.append((f"k16_word{k}", int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"]), None, 1))
    assert not any(int(s["ram_address"], 16) == UNIT_COUNT for s in k16["sites"])      # the camera saves that byte: no step may write it (its page is dumped)
    for k, s in enumerate(sc["sites"]):                   # soft: the screen step is optional (apply --no-screen); reported, not counted
        a, old = int(s["ram_address"], 16), bytes.fromhex(s["old"])
        if BASE <= a < BASE + len(cp):
            assert cp[a - BASE:a - BASE + 4] == old
        sites.append((f"screen{k}", a, old, bytes.fromhex(s["new"]), None, 1))
    assert len({s[0] for s in sites}) == len(sites)
    pages = {x & ~0xFFF for _, a, o, _, _, _ in sites for x in (a, a + len(o) - 1) if a < BASE + len(cp)}
    assert not any(p in pages for p in ID_PAGES), "an identity page holds a design site"
    rows = [f"    {{{a:#x}, {c_bytes(hashlib.sha256(cp[a - BASE:a - BASE + 4096]).digest())}}}," for a in ID_PAGES]
    out.append("static const struct id_page id_pages[] = {\n" + "\n".join(rows) + "\n};")
    rows = []
    for name, a, old, new, alt, soft in sites:
        assert CP_LO <= a and a + len(old) <= CP_HI and len(old) <= 3072
        held = (lambda b: hashlib.sha256(b).digest()) if len(old) > 16 else (lambda b: b)        # a long site: the digests of its bytes
        assert alt is None or (len(alt) == len(old) and alt != old and alt != new)
        rows.append(f'    {{"{name}", {a:#x}, {len(old)}, {blob(held(old))}, {blob(held(new)) if new is not None else "0"}, '
                    f'{blob(held(alt)) if alt is not None else "0"}, {soft}}},')
    out.append("static const struct cp_site cp_sites[] = {\n" + "\n".join(rows) + "\n};")
    assert not any(a <= x < a + len(o) for _, a, o, _, _, _ in sites for x in (PANEL_REAR, PANEL_SECOND))
    assert PANEL_REAR >= BASE + len(cp) and PANEL_SECOND >= BASE + len(cp)     # RAM only: zero in the image
    # ---- main-processor spans
    sp = spans(mp, av, lm)
    per_design = [{"design": n, "step": st, "lm_spans": 0, "av_spans": 0} for n, st in MP_DESIGNS]
    for var, binary, key in (("lm_spans", "libmpr.so", "lm_spans"), ("av_spans", "av-cam.bin", "av_spans")):
        packed = bytearray()                                 # per span: offset (4, little-endian), length, designs mask, stock, each design's bytes
        for o, stock, alts in sp[binary]:
            mask = 0
            for k, a in enumerate(alts):
                per_design[k][key] += a is not None
                mask |= (a is not None) << k
            assert len(stock) <= 255 and o < 1 << 32 and len(alts) <= 8
            packed += struct.pack("<IBB", o, len(stock), mask) + stock + b"".join(a for a in alts if a is not None)
        out.append("#define %s %d\nstatic const unsigned char %s[] = %s;" % (var.upper(), len(sp[binary]), var, c_bytes(packed)))
    # the variants without MP4 header sites: how many of their design's spans they hold (the others they leave stock)
    for k, (n, st) in enumerate(MP_DESIGNS):
        var = lay([nometa[st]], av, lm)[0]
        held = stock_n = 0
        for binary, data in (("av-cam.bin", av), ("libmpr.so", lm)):
            for o, stock, alts in sp[binary]:
                if alts[k] is None:
                    continue
                b = bytes(var[binary].get(x, data[x]) for x in range(o, o + len(stock)))
                held += b == alts[k]
                stock_n += b == stock
                assert b in (alts[k], stock), "the variant leaves a span in neither state"
        per_design[k]["no_meta"] = {"design": MP_NO_META[st][0], "step": MP_NO_META[st][1], "spans_held": held, "spans_stock": stock_n}
    av_spans = [(o, len(s)) for o, s, _ in sp["av-cam.bin"]]
    free = lambda k: all(DESC + DSIZE * (k + 4) <= so or so + sn <= DESC + DSIZE * k for so, sn in av_spans)
    d0 = next(k for k in range(NDESC - 4) if free(k))
    guards = (("unit_rows_0_2", UNIT, 0x30), ("clip_rows_2_7", CLIP + 0x20, 0x60), (f"descriptors_{d0}_{d0 + 3}", DESC + DSIZE * d0, 4 * DSIZE))
    rows, av_hi = [], max(so + sn for so, sn in av_spans)
    for name, o, n in guards:
        assert all(o + n <= so or so + sn <= o for so, sn in av_spans), name
        rows.append(f'    {{"{name}", {o:#x}UL, {n}, {c_bytes(hashlib.sha256(av[o:o + n]).digest())}}},')
        av_hi = max(av_hi, o + n)
    out.append("static const struct av_guard av_guards[] = {\n" + "\n".join(rows) + "\n};")
    av_lo = min([so for so, _ in av_spans] + [o for _, o, _ in guards]) & ~0xFFF
    assert av_hi <= 0x1000000, "av-cam.bin's tables lie outside the 16 MB reservation"
    out.append(f"#define AV_LO {av_lo:#x}UL\n#define AV_HI {av_hi:#x}UL")
    # ---- the dump's pages: the fixed ranges, the register shadow's pages, the display pages
    matrix = []
    for k in range(MATRIX_ROWS):
        a = struct.unpack_from("<I", cp, MATRIX - BASE + MROW * k)[0]
        matrix.append([a, cp[MATRIX - BASE + MROW * k + 4:MATRIX - BASE + MROW * k + MROW].hex()])
    assert not any(cp[MATRIX - BASE + MROW * MATRIX_ROWS:MATRIX - BASE + MROW * (MATRIX_ROWS + 1)]) and MATRIX + MROW * (MATRIX_ROWS + 1) == COLMAP
    assert (min(a for a, _ in matrix), max(a for a, _ in matrix)) == SHADOW            # first and last register of the shadow
    assert (COLMAP + 4 * NMODES - 1) & ~0xFFF == MATRIX & ~0xFFF == 0x105C000
    shadow_pages = sorted({a & ~0xFFF for a, _ in matrix})
    assert len(shadow_pages) <= 3 and all(CP_LO <= p < CP_HI for p in shadow_pages)
    assert (RECS + REC * NMODES - 1) & ~0xFFF == 0x21A7000 + 3 * 4096 and SIZE_TABLE & ~0xFFF == 0x15FE000 and UNIT_COUNT & ~0xFFF == 0x15FF000
    for a in (DMM_WORKSPACE, DMM_UNITS):
        assert a & ~0xFFF == 0x1638000
    assert all(int(s["ram_address"], 16) & ~0xFFF == 0x214D000 for s in dm["sites"])
    assert all(int(g["ram_address"], 16) & ~0xFFF == 0x214B000 for g in dm["parent_guards"])
    assert (RESIZE_WORK & ~0xFFF, (RESIZE_WORK + 0xDC) & ~0xFFF, RESIZE_SETTINGS & ~0xFFF, (RESIZE_SETTINGS + 0x20) & ~0xFFF) == (0x1329000,) * 2 + (0x1617000,) * 2
    lcd = json.loads((HERE / "lcd_regions_zve10m2.json").read_text(encoding="utf8"))["dump_decoder"]
    assert int(lcd["panel_type_rear"], 16) == PANEL_REAR and int(lcd["panel_type_second"], 16) == PANEL_SECOND
    disp_pages = sorted(int(p, 16) for p in lcd["pages"])
    dump_ranges = list(DUMP_FIXED) + [(f"shadow{k}", p, 1) for k, p in enumerate(shadow_pages)] + [(f"display{k}", p, 1) for k, p in enumerate(disp_pages)]
    rows = [f'    {{"{n}", {a:#x}, {k}}},' for n, a, k in dump_ranges]
    assert all(CP_LO <= a and a + 4096 * k <= CP_HI for _, a, k in dump_ranges)
    starts = sorted((a, a + 4096 * k) for _, a, k in dump_ranges)
    assert all(e <= s for (_, e), (s, _) in zip(starts, starts[1:])), "two dump ranges overlap"
    covered = lambda x: any(a <= x < a + 4096 * k for _, a, k in dump_ranges)
    assert all(covered(x) for x in (PANEL_REAR, PANEL_SECOND, UNIT_COUNT, SIZE_TABLE, RESIZE_WORK, RESIZE_SETTINGS, DMM_WORKSPACE, DMM_UNITS, COLMAP))
    assert all(covered(int(s["ram_address"], 16)) for s in k16["sites"] + sc["sites"] + oz["sites"])
    out.append("#if DUMP\nstatic const struct dump_range dump_ranges[] = {\n" + "\n".join(rows) + "\n};\n#endif")
    text = ("/* Generated by gen_zve10m2.py from the ZV-E10 II 1.02 files and the port designs. Do not edit. */\n#ifndef DUMP\n#define DUMP 0\n#endif\n"
            + "\n".join(blobs) + "\n" + "\n".join(out) + "\n")
    (HERE / "zve10m2_expected.h").write_text(text, encoding="utf8", newline="\n")
    names = [d["design"] for d in (og, oga, dm, oz, k16, sc)] + [n for n, _ in MP_DESIGNS] + [n for n, _ in MP_NO_META.values()]
    facts = {"label": LABEL, "model": MODEL, "cp_lo": CP_LO, "cp_hi": CP_HI, "avcam_phys": AVCAM_PHYS, "avcam_reserve": AVCAM_RESERVE,
             "id_files": {n: hashlib.sha256((EX / p).read_bytes()).hexdigest() for n, p in ID_FILES.items()},
             "id_pages": {hex(a): hashlib.sha256(cp[a - BASE:a - BASE + 4096]).hexdigest() for a in ID_PAGES},
             "id_pages_unique_against_builds": n_others,
             "cp_sites": [{"name": n, "address": hex(a), "length": len(o), "soft": s,
                           "targeta": "own bytes" if al is not None else ("same as TARGET" if a in alt_at else "stays STOCK" if not s and n.startswith(("cell", "record_")) else "none")}
                          for n, a, o, _, al, s in sites],
             "sensor_designs": {"L5": SENSOR, "W5 (TARGETA)": SENSORA, "cell_only_L5_changes": only_l5[0]["addr"]},
             "panel_type": {"rear": hex(PANEL_REAR), "second": hex(PANEL_SECOND), "expected_rear": 3, "codes": {"1": "16:9", "2": "4:3", "3": "3:2"}},
             "lm_sites": len(sp["libmpr.so"]), "av_sites": len(sp["av-cam.bin"]), "mp_designs": per_design,
             "av_guards": [g[0] for g in guards], "dump_ranges": [[n, hex(a), k] for n, a, k in dump_ranges],
             "designs": {n: hashlib.sha256((DES / (n + ".json")).read_bytes()).hexdigest() for n in names}}
    (HERE / "zve10m2_expected.json").write_text(json.dumps(facts, indent=1) + "\n", encoding="utf8", newline="\n")
    # ---- what the PC needs to read a dump without the firmware files
    emu = {"ntsc": json.loads((ROOT / "evidence/zve10m2/sensor/drvparam_stock_zve10m2_102.json").read_text(encoding="utf8"))["modes"],
           "pal": json.loads((ROOT / "evidence/zve10m2/sensor/drvparam_stock_zve10m2_102_pal.json").read_text(encoding="utf8"))["modes"]}
    assert all(len(v) == NMODES and not any(r["error"] for r in v.values()) for v in emu.values())
    cells = []
    for d, step in ((og, "L5"), (oga, "W5")):
        for p in d["patches"]:
            a = int(p["addr"], 16)
            if MATRIX <= a < MATRIX + MROW * MATRIX_ROWS:
                row, col = divmod(a - MATRIX, MROW)
                assert col >= 4 and len(p["old"]) == 2
                cells.append({"row": row, "column": col - 4, "stock": int(p["old"], 16), "new": int(p["new"], 16), "step": step})
    assert {c["column"] for c in cells} == {1}
    # where the stored record holds the window: found from the stock and design records of mode 0x8c0, not assumed
    st, dz = bytes.fromhex(og["stored_records"]["0x8c0"]["ntsc"]["stock"]), bytes.fromhex(og["stored_records"]["0x8c0"]["ntsc"]["design"])
    sw, srow = og["summary"]["stock_window"][1], og["summary"]["stock_window_row"]
    dw, drow = og["summary"]["window"][1], og["summary"]["window_row"]
    u = lambda b, o: struct.unpack_from("<H", b, o)[0]
    find = lambda a, b: [o for o in range(0, REC - 1, 2) if u(st, o) == a and u(dz, o) == b]
    off_h, off_row, off_pd = find(sw, dw), find(srow, drow), find(68, og["summary"]["pdaf"]["pdaf_rows"])
    assert len(off_h) >= 1 and len(off_row) >= 1 and len(off_pd) >= 1, (off_h, off_row, off_pd)
    srd = lambda d: {m: {"index": v["index"], "offsets_that_differ": v["offsets_that_differ"], "ntsc": v["ntsc"], "pal": v["pal"]} for m, v in d["stored_records"].items()}
    # the frame tables: 3 rows x 5 aspect columns; the 16:9 entry (column 3) of row r at table + 8 * (5 * r + 3); the screen sites are row 1's
    for t in FRAME_TABLES.values():
        assert struct.unpack_from("<4H", cp, t + 8 * (5 * 1 + 3) - BASE) == (0, 38, 640, 404)
    assert sorted(int(s["ram_address"], 16) for s in sc["sites"] if int(s["ram_address"], 16) >= 0xE37000) == \
        sorted(t + 8 * (5 * 1 + 3) + k for t in FRAME_TABLES.values() for k in (0, 4))
    ref = {"about": "ZV-E10 II 1.02 reference data for reading a zve10m2read dump; from cpapp-b.bin, the designs and build/emu_drvparam.py zve10m2_102",
           "matrix_address": hex(MATRIX), "matrix_row_bytes": MROW, "matrix_columns": 14, "matrix": matrix,
           "column_map": list(struct.unpack_from("<%dI" % NMODES, cp, COLMAP - BASE)), "matrix_design_cells": cells,
           "mode_ids": [hex(x) for x in ids], "records_address": hex(RECS), "record_size": REC,
           "emulated_stock_records": {s: {m: v["record"] for m, v in e.items()} for s, e in emu.items()}, "size_table_address": hex(SIZE_TABLE),
           "unit_count_setting": hex(UNIT_COUNT),
           "stored_records_design": srd(og), "stored_records_design_alt": srd(oga),
           "window": {"stock_row": srow, "stock_height": sw, "design_row": drow, "design_height": dw,
                      "design_alt": [oga["summary"]["window"][1], oga["summary"]["window_row"]],
                      "record_offsets": {"height": hex(off_h[0]), "row": hex(off_row[0]), "pdaf_rows": hex(off_pd[0])}},
           "raw_write_buffer": [{"address": s["ram_address"], "stock": s["old"], "new": s["new"]} for s in dm["sites"]],
           "output_words": [{"address": s["ram_address"], "stock": s["old"], "new": s["new"]} for s in oz["sites"]],
           "k16_words": [{"address": s["ram_address"], "stock": s["old"], "new": s["new"], "note": s.get("note", "")} for s in k16["sites"]],
           "screen_words": [{"address": s["ram_address"], "stock": s["old"], "new": s["new"], "note": s.get("note", "")} for s in sc["sites"]],
           "screen_design": sc["design"],
           "panel_type": {"rear": lcd["panel_type_rear"], "second": lcd["panel_type_second"], "codes": {"1": "16:9", "2": "4:3", "3": "3:2"},
                          "expected": {"rear": 3}, "note": "no viewfinder on this body; the second output's byte is printed as it is"},
           "fit_words": {"on_4x3_panel": lcd["fit_words_169"][0], "on_3x2_panel": lcd["fit_words_169"][1]},
           "ratio_169_constants": lcd["ratio_169_constants"],
           "frame_tables": [{"name": n, "address": hex(a), "bytes": 0x78, "rect_offsets": [8 * (5 * r + 3) for r in range(3)]} for n, a in FRAME_TABLES.items()],
           "ram": {"resize_work": hex(RESIZE_WORK), "resize_settings": hex(RESIZE_SETTINGS), "dmm_workspace_pointer": hex(DMM_WORKSPACE),
                   "dmm_units_pointer": hex(DMM_UNITS), "shadow_pages": [hex(p) for p in shadow_pages]},
           "logs": {"kprint": "0xe0000 (tomco.txt klog_addr, 0x20000 bytes)", "bootlog": "0xc0000 (tomco.txt boottime_addr; the dump reads 8 of 32 pages)"}}
    (HERE / "zve10m2_reference.json").write_text(json.dumps(ref) + "\n", encoding="utf8", newline="\n")
    print(f"zve10m2_expected.h: {len(sites)} coprocessor sites ({sum(1 for s in sites if not s[5])} counted, {sum(1 for s in sites if s[4] is not None)} with TARGETA), "
          f"{len(sp['libmpr.so'])} libmpr.so spans, {len(sp['av-cam.bin'])} av-cam.bin spans, {len(dump_ranges)} dump ranges "
          f"({sum(k for _, _, k in dump_ranges)} pages), {len(text)} bytes of header; identity pages unique against {n_others} builds")
    print("record offsets: height %s, row %s, phase-detect rows %s; designs' spans: %s"
          % (hex(off_h[0]), hex(off_row[0]), hex(off_pd[0]), ", ".join("%s %d+%d (%s holds %d, leaves %d stock)" % (
              d["step"], d["lm_spans"], d["av_spans"], d["no_meta"]["step"], d["no_meta"]["spans_held"], d["no_meta"]["spans_stock"]) for d in per_design)))


if __name__ == "__main__":
    main()
