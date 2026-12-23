# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II 1.02: function-level emulation of the encoder-side designs, stock against changed, in the ZV-E10 II's own av-cam.bin and libmpr.so
(2026-11-30, ZV-E10 II port, modding/ZVE10M2_PORT_ENCODER.md). The changes are applied in emulated memory only. Nothing here is hardware;
nothing was run on a camera. Made from build/run_og4224_emu_zv.py (the ZV-E1's, whose av-cam.bin compile this one is).

  ogfile2560_hs_s_zve10m2_v1 / _v2         build/build_ogfile.py --build zve10m2_102 [--meta]            (3840x2560, step L19 / N19)
  ogfile57r300m1_zve10m2_v4 / _v3          build/build_og57.py --build zve10m2_102 --rate300 --m1all [--meta]   (5760x3840, step K19)

The ZV-E10 II's av-cam.bin has the ZV-E1's 0x88-byte descriptors (644 of them; the fields from +0x5c on 8 lower than the A7 IV's), so the A7 IV's
matcher, memory function and start-block builder are not found as whole bodies (build/avcam_fnport.py). They are located by what they read and by
the ZV-E1's bodies (avcam_fnport.normalise over the first 32 words, one hit each), and asserted in located():
  matcher        0x232220   = ZV-E1 0x220e84 by its first 32 words; the descriptor table 0x3a8538 is formed 0x20 before it and at +0xfc (ZV-E1 +0x124:
                            another compile of the body; the controls below run it)
  memory fn      0x22a14c   the unit-type table 0x3a8498 is formed at +0xe4 (as the ZV-E1's 0x218e1c)
  clip format    0x1a1cc8   the clip table 0x3a643c is formed at +0x18 (ZV-E1 +0x10)
  start block    0x22df58   called 0x18 after the A7 IV's six instructions of the command fill (one place, 0x22bc6c); = ZV-E1 0x21cbd4 by its first 32 words
  allocator / log 0x239cb8 / 0x289904 (the A7 IV's whole bodies, avcam_fnport); log head 0x40 before, memcpy / memset wrappers 0x51c / 0x534 after
Each is first run on STOCK requests as a control (the request and context layouts used are the A7 IV's): the matcher finds every one of the 644 stock
descriptors for its own request; the clip function gives 23 / 3 / 26 for 3840x2160 / 8192x4320 / 1920x1080; the memory function asks the 4K row's
four blocks for a stock 4K request; the start-block builder accepts every stock 4K profile. A control that fails is reported and its checks are left out.
NOT emulated: the codec firmware's own memory calculation. The ZV-E10 II's vcd_firmware_imola2.bin is the ZV-E1's (another file than the A7 IV's, for
which build/emu_vcd_chmem.py was made); the need printed is the A7 IV firmware's for the same descriptor fields, as an estimate.
Static comparison: after the change each design's descriptors and profiles equal, profile key for profile key, those of a design of the same name
on another body: the 4K designs the ZV-E1's ogfile2560_hs_s_zv_v1 / _v2 (the same 0x88 shape; _v2 is the contributed design that recorded on a
ZV-E1), the 5.7K designs the FX30's ogfile57r300m1_fx30_v4 / _v3 (0x90 shape: compared without the 8 bytes at +0x54).

  C:\\Python313\\python.exe -B build/run_ogfile_emu_zve10m2.py     writes evidence/zve10m2/encoder/ogfile_emu_zve10m2.json
"""
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import avcam_fnport  # noqa: E402
import capstone  # noqa: E402
import emu_mp4_meta  # noqa: E402
import emu_vcd_chmem as V  # noqa: E402
import locate_file  # noqa: E402
import parse_dmmcfg  # noqa: E402
import run_ogfile_emu as E  # noqa: E402
from run_og4224_emu_zv import forms  # noqa: E402

AVB, BUILD = E.AVB, "zve10m2_102"
DESC, NDESC, DSIZE, UNIT, CLIPT = 0x3A8538, 644, 0x88, 0x3A8498, 0x3A643C
PROFILES = ((0x3BDB58, 348), (0x3D3758, 298))
COMB = 0x2A7F80
FN_OFF = {"MATCH": 0x232220, "CLIPFN": 0x1A1CC8, "UNITFN": 0x22A14C, "BUILDER": 0x22DF58, "DMM_OPEN": 0x239CB8, "LOGF": 0x289904,
          "LOGH": 0x289904 - 0x40, "MEMCPY": 0x289904 + 0x51C, "MEMSET": 0x289904 + 0x534}
ZV_FN = {"MATCH": 0x220E84, "BUILDER": 0x21CBD4, "DMM_OPEN": 0x228288, "LOGF": 0x277D1C, "MEMCPY": 0x277D1C + 0x51C, "MEMSET": 0x277D1C + 0x534}
FN = dict({"DESC": AVB + DESC}, **{k: AVB + v for k, v in FN_OFF.items()})
D = ROOT / "modding" / "designs"
W0, H0 = 3840, 2160
DEST = ROOT / "evidence/zve10m2/encoder/ogfile_emu_zve10m2.json"
NAMES = ("ogfile2560_hs_s_zve10m2_v1", "ogfile2560_hs_s_zve10m2_v2", "ogfile57r300m1_zve10m2_v3", "ogfile57r300m1_zve10m2_v4")
REFERENCE = {"ogfile2560_hs_s_zve10m2_v1": ("ogfile2560_hs_s_zv_v1", "zve1_202"), "ogfile2560_hs_s_zve10m2_v2": ("ogfile2560_hs_s_zv_v2", "zve1_202"),
             "ogfile57r300m1_zve10m2_v3": ("ogfile57r300m1_fx30_v3", "fx30_601"), "ogfile57r300m1_zve10m2_v4": ("ogfile57r300m1_fx30_v4", "fx30_601")}
REF_TABLES = {"zve1_202": (0x38F8E8, 0x88, ((0x3A50A0, 350), (0x3BAEA0, 299))),
              "fx30_601": (0x38393C + 0xEE1C, 0x90, ((0x39BCCC + 0xEE1C, 373), (0x3B32CC + 0xEE1C, 316)))}
df = lambda off: off - 8 if off >= 0x5C else off


class Cam(E.AvCam):
    """The A7 IV's request and context layouts; the ZV-E10 II's 0x88-byte descriptors."""

    def __init__(self, img):
        super().__init__(img, FN)

    def desc(self, k):
        o = DESC + k * DSIZE
        codec, infr, codfr, f0c, f10, chroma, bitl = struct.unpack_from("<7I", self.img, o)
        w, h = struct.unpack_from("<HH", self.img, o + df(0x7E))
        return {"codec": codec, "infr": infr, "codfr": codfr, "f0c": f0c, "f10": f10, "chroma": chroma, "bitl": bitl, "w": w, "h": h,
                "key": struct.unpack_from("<I", self.img, o + 0x28)[0], "list": struct.unpack_from("<7I", self.img, o + 0x40)}

    def request(self, d, w, h):
        """The A7 IV's request with +0x88 = 3 (the A7 IV's run uses 2). This compile's matcher (0x2323e4..) treats +0x88 = 2 with list value 0xa
        (+0x8c) apart: it then skips every descriptor whose +0x24 is 1, and that is every stock XAVC S 4K / XAVC HS 4K descriptor (with 2, none
        of the 29 of the design is found even for its stock 3840x2160 request, and no long-GOP 4K descriptor at all: only the codec 0x18 rows
        have +0x24 = 0). The camera records those formats, so their requests do not take that branch; 3 and 4 give the same answers (586 own,
        58 equal earlier, 0 none). Inferred from the code, not traced to the caller."""
        req = super().request(d, w, h)
        struct.pack_into("<I", req, 0x88, 3)
        return req

    def unit_ids(self, d, w, h):
        """The A7 IV's call with this compile's context: the fields from +0xe000 on sit 8 lower (codec +0xe128 -> +0xe120, +0xe46c -> +0xe464,
        as the memory function's own loads show: `mov w8, #0xe120`, `#0xe464`, `#0xe108`; the ZV-E1's compile has the same)."""
        ctx = bytearray(0x10000)
        for off in (0x106C, 0x107C, 0x108C, 0x109C, 0xE464):
            struct.pack_into("<i", ctx, off, -1)
        struct.pack_into("<I", ctx, 0xE120, d["codec"])
        self.uc.mem_write(E.CTX, bytes(ctx))
        self.uc.mem_write(E.REQ, bytes(self.request(d, w, h)))
        ret = self.call(self.fn["UNITFN"], E.CTX, E.REQ, 0, 0)
        return {"returned": ret & 0xFF, "memory_ids_asked": [hex(i) for i in self.opened], "errors_logged": self.errors()}

    def start_block(self, profile, d, w, h, ten_bit):
        """The A7 IV's call (run_ogfile_emu.AvCam.start_block) with this compile's context: codec +0xe120 (the builder's `mov w8, #0xe120` at
        0x22df94; the A7 IV +0xe128), the flag +0xe130 (A7 IV +0xe138); the profile pointers 8 lower too: the AVC block (class 1) reads +0xdff0
        (0x22e3a4; A7 IV +0xdff8), the HEVC block (class 2) +0xdff8 (0x22e420; A7 IV +0xe000)."""
        self.uc.mem_write(E.PROF, profile)
        ctx = bytearray(0x20000)
        struct.pack_into("<I", ctx, 0xE120, d["codec"])
        struct.pack_into("<QQ", ctx, 0xDFF0, E.PROF, E.PROF)
        struct.pack_into("<I", ctx, 0xE130, 1)
        self.uc.mem_write(E.CTX, bytes(ctx))
        req = bytearray(0x200)
        struct.pack_into("<I", req, 0x28, 1)
        struct.pack_into("<I", req, 0xCC, 1)
        struct.pack_into("<10H", req, 0xE0, w, h, 0, 0, w, h, 0, 0, w, h)
        struct.pack_into("<III", req, 0xF4, 1 if ten_bit else 0, 0, 1)
        self.uc.mem_write(E.REQ, bytes(req))
        self.uc.mem_write(E.OUT3, b"\0" * 0x40)
        self.uc.mem_write(E.OUT4, b"\0" * 0x400)
        ret = self.call(self.fn["BUILDER"], E.CTX, E.REQ, E.OUT3, E.OUT4)
        sb, seq = bytes(self.uc.mem_read(E.OUT3, 0x40)), bytes(self.uc.mem_read(E.OUT4, 0x1C0))
        f = struct.unpack_from("<BBBx4I4IIBBB", sb, 0)
        return {"returned": ret & 0xFF, "errors_logged": self.errors(), "crop_size": list(f[5:7]), "belts": list(f[7:11]), "InputBufferWidth": f[11],
                "InputFormat": f[12]}, seq

    def clip(self, w, h):
        """This compile's clip function takes two arguments: x0 the request (its +0x08 context, read only on the error path) and x1 the
        request's parameter block at +0x38 (raster +0x68/+0x6a = request +0xa0/+0xa2, flag +0x81 = request +0xb9), where the ZV-E1's and the
        A7 IV's take the request alone and read +0xa0 / +0xb9 from it (0x1a1cc8: mov x19, x1; ldrb w9, [x19, #0x81]; ldrh w10, [x19, #0x68])."""
        req = bytearray(0x100)
        struct.pack_into("<Q", req, 0x08, E.CTX)
        self.uc.mem_write(E.CTX, struct.pack("<Q", E.CTX) + b"\0" * 0x18)
        struct.pack_into("<HH", req, 0xA0, w, h)
        req[0xB9] = 1
        self.uc.mem_write(E.REQ, bytes(req))
        return self.call(self.fn["CLIPFN"], E.REQ, E.REQ + 0x38) & 0xFFFFFFFF


def located(av, a7, zv):
    """Assert the docstring's facts about where the functions are."""
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    for name in ("MATCH", "CLIPFN", "UNITFN", "BUILDER", "LOGH", "MEMCPY", "MEMSET"):
        at = FN_OFF[name]
        before = next(md.disasm(av[at - 4:at], at - 4))
        first = next(md.disasm(av[at:at + 4], at))
        assert before.mnemonic in ("ret", "b") and (first.mnemonic in ("sub", "stp")) and "sp" in first.op_str, (name, before.mnemonic, first.mnemonic, first.op_str)
    assert forms(av, 0x200000, 0x240000, DESC) == [0x22B13C, FN_OFF["MATCH"] - 0x20, FN_OFF["MATCH"] + 0xFC]
    assert forms(av, 0x200000, 0x240000, UNIT)[0] == FN_OFF["UNITFN"] + 0xE4
    assert forms(av, 0x180000, 0x1B0000, CLIPT) == [FN_OFF["CLIPFN"] + 0x18]
    seq = struct.unpack_from("<6I", a7, 0x2151D4)
    sites = [x for x in range(0x200000, 0x260000, 4) if struct.unpack_from("<6I", av, x) == seq]
    w = struct.unpack_from("<I", av, sites[0] + 0x18)[0]
    assert sites == [0x22BC6C] and w & 0xFC000000 == 0x94000000 and sites[0] + 0x18 + 4 * ((w & 0x3FFFFFF) - ((w & 0x2000000) << 1)) == FN_OFF["BUILDER"]
    exact = avcam_fnport.port(BUILD, [0x222BD0, 0x27278C], a7, av)
    assert {k: v[0] for k, v in exact.items()} == {0x222BD0: FN_OFF["DMM_OPEN"], 0x27278C: FN_OFF["LOGF"]}, exact
    for name, z in ZV_FN.items():                         # the ZV-E1's bodies, first 32 words with relocated fields masked
        assert avcam_fnport.normalise(struct.unpack_from("<32I", zv, z)) == avcam_fnport.normalise(struct.unpack_from("<32I", av, FN_OFF[name])), name
    return {k: hex(v) for k, v in FN_OFF.items()}


def apply(data, binary, name):
    out = bytearray(data)
    for off, nb in E.pokes(D / f"{name}_pokes_{binary}.txt"):
        out[off:off + len(nb)] = nb
    return bytes(out)


def profile_offsets(av, tables=PROFILES):
    prof = {}
    for base, n in tables:
        for k in range(n):
            prof.setdefault(struct.unpack_from("<I", av, base + k * 0x100 + 0x20)[0], base + k * 0x100)
    return prof


def controls(av):
    """Each function on stock requests. Returns {name: (passed, detail)}."""
    s = Cam(av)
    out = {}
    own = other = none = 0
    for k in range(NDESC):
        d = s.desc(k)
        r = s.select(d, d["w"], d["h"])
        own, other, none = own + (r == k), other + (r is not None and r != k), none + (r is None)
    out["matcher"] = (none == 0 and own > NDESC * 0.8, "every stock descriptor found for its own request: own index %d, an equal earlier one %d, none %d" % (own, other, none))
    clips = [s.clip(w, h) for w, h in ((3840, 2160), (8192, 4320), (1920, 1080))]
    out["clip"] = (clips == [23, 3, 26], "3840x2160, 8192x4320, 1920x1080 -> %s" % clips)
    k4 = next(k for k in range(NDESC) if (s.desc(k)["w"], s.desc(k)["h"], s.desc(k)["codec"], s.desc(k)["codfr"], s.desc(k)["infr"]) == (W0, H0, 0xE, 5, 0))
    try:
        u = s.unit_ids(s.desc(k4), W0, H0)
        out["memory"] = (u["memory_ids_asked"][:4] == ["0x486", "0x474", "0x47a", "0x477"] and not u["errors_logged"], "stock XAVC HS 4K 24p request (descriptor %d): %s" % (k4, u))
    except Exception as e:
        out["memory"] = (False, "the memory function did not run with the A7 IV's context layout: %s" % e)
    prof = profile_offsets(av)
    try:
        good, n = True, 0
        for k in range(NDESC):
            d = s.desc(k)
            if (d["w"], d["h"]) != (W0, H0) or d["codec"] not in (4, 0xE) or d["infr"] or d["codfr"] not in (3, 5) or d["key"] not in prof:
                continue
            a, _ = s.start_block(av[prof[d["key"]]:prof[d["key"]] + 0x100], d, W0, H0, d["bitl"] == 1)
            good &= a["returned"] == 1 and not a["errors_logged"] and a["crop_size"] == [W0, H0]
            n += 1
        out["start_block"] = (good and n > 0, "%d stock 4K profiles at 23.98p / 25p accepted with crop 3840x2160: %s" % (n, good))
    except Exception as e:
        out["start_block"] = (False, "the start-block builder did not run with the A7 IV's context layout: %s" % e)
    return out


def fw_fields(img, k):
    """The codec command's fields of descriptor k (emu_vcd_chmem.descriptors' names), read at the 0x88 shape's offsets."""
    o = DESC + k * DSIZE
    b = img[o:o + DSIZE]
    w, h = struct.unpack_from("<HH", b, df(0x7E))
    return {"w": w, "h": h, "use_core": b[df(0x78)], "enc_cd_mode": b[df(0x7A)], "bit_depth": b[df(0x82)], "chroma": b[df(0x83)], "codec_type": b[df(0x84)],
            "pred_mode": b[df(0x85)], "ebc_ld": b[df(0x86)], "ebc_cd": b[df(0x87)], "scan_mode": b[df(0x89)], "roi": b[df(0x8A)]}


def static_reference(name, avc, prof):
    """The changed descriptors and profiles against the reference design of another body, profile key for profile key."""
    ref, rb = REFERENCE[name]
    dr = json.loads((D / f"{ref}.json").read_text(encoding="utf8"))
    dz = json.loads((D / f"{name}.json").read_text(encoding="utf8"))
    rav = bytearray(locate_file.locate(rb, "av-cam.bin").read_bytes())
    for q in dr["patches"]:                               # from the design itself (the ZV-E1's v2 has no poke list)
        if q["binary"] == "av-cam.bin":
            off, nb = int(q["file_off"], 16), bytes.fromhex(q["new"])
            assert rav[off:off + len(nb)] == bytes.fromhex(q["old"])
            rav[off:off + len(nb)] = nb
    rdesc, rsize, rtabs = REF_TABLES[rb]
    rprof = profile_offsets(rav, rtabs)
    by_key = {p["profile_key"]: p["descriptor"] for p in dr["descriptors"]}
    same = len(dz["descriptors"]) == len(dr["descriptors"]) == 29 and {p["profile_key"] for p in dz["descriptors"]} == set(by_key)
    diffs = []
    for p in dz["descriptors"] if same else ():
        key = p["profile_key"]
        zo, so = DESC + p["descriptor"] * DSIZE, rdesc + by_key[key] * rsize
        zd = avc[zo:zo + DSIZE]
        sd = bytes(rav[so:so + 0x54]) + bytes(rav[so + 0x5C:so + 0x90]) if rsize == 0x90 else bytes(rav[so:so + 0x88])
        if zd != sd:
            diffs.append({"key": key, "what": "descriptor", "offsets": [hex(i) for i in range(DSIZE) if zd[i] != sd[i]][:12]})
        zp, sp = avc[prof[key]:prof[key] + 0x100], bytes(rav[rprof[key]:rprof[key] + 0x100])
        if zp != sp:
            diffs.append({"key": key, "what": "profile", "offsets": [hex(i) for i in range(0x100) if zp[i] != sp[i]][:12]})
    return same and not diffs, {"reference": ref, "reference_build": rb, "differences": diffs}


def check(name, av, lm, ctl, size_of, fw):
    dz = json.loads((D / f"{name}.json").read_text(encoding="utf8"))
    assert dz["build"] == BUILD
    W1, H1 = dz["raster"]
    big = f"{W1}x{H1}"
    five7 = W1 == 5760
    res, checks = {"design": name}, {}
    # ---- libmpr
    lmc = apply(lm, "libmpr", name)
    rows = sorted({int(re.search(r"row (\d+)", p["note"]).group(1)) for p in dz["patches"] if p["kind"] == "L1-comb"})
    others = [r for r in (1, 3, 4, 6, 8, 9, 10, 11, 12, 13) if r not in rows]
    comb = {r: {"stock": list(struct.unpack_from("<HH", lm, COMB + 0x18 * r + 4)), "changed": list(struct.unpack_from("<HH", lmc, COMB + 0x18 * r + 4))} for r in rows + others}
    checks["encoder request raster: rows %s 3840x2160 -> %s, rows %s unchanged" % (rows, big, others)] = (
        rows == [0, 2, 5, 7] and all(comb[r]["stock"] == [W0, H0] and comb[r]["changed"] == [W1, H1] for r in rows) and all(comb[r]["stock"] == comb[r]["changed"] for r in others))
    meta = any(p["kind"] == "L4-mp4size" for p in dz["patches"])
    want = [W1, H1] if meta else [W0, H0]
    libs = {"stock": emu_mp4_meta.Lib(lm, BUILD), "changed": emu_mp4_meta.Lib(lmc, BUILD)}
    mrows = []
    for cb in (0, 2, 5, 7):
        for rate_code in (0, 2):
            for rate_index in range(2, 0x36):
                row = {"comb": cb, "rate_code": rate_code, "rate_index": rate_index}
                for k, lib in libs.items():
                    r, cfg = lib.config(cb, rate_code, rate_index)
                    rs, sz = lib.stsd(cfg)
                    rp, pf = lib.prof(cfg)
                    row[k] = {"config": [struct.unpack_from("<H", cfg, 0x2A)[0], struct.unpack_from("<H", cfg, 0x28)[0]], "stsd": [rs, list(sz)], "prof": [rp, pf]}
                if row["stock"]["stsd"][0] == 0 and row["stock"]["prof"][0] == 0:
                    mrows.append(row)
    checks["MP4 track config, stsd and PROF of every request the stock writer accepts: %s with the stock profile id%s" % (
        "x".join(map(str, want)), "" if meta else " (no header sites: the headers keep 3840x2160)")] = bool(mrows) and all(
        r["stock"]["config"] == [W0, H0] and r["changed"]["config"] == want and r["changed"]["stsd"] == [0, want] and r["changed"]["prof"][0] == 0
        and r["changed"]["prof"][1]["profile_id"] == r["stock"]["prof"][1]["profile_id"] for r in mrows)
    res["libmpr"] = {"comb_rows": {str(k): v for k, v in comb.items()}, "mp4_requests_checked": len(mrows)}
    # ---- av-cam
    avc = apply(av, "avcam", name)
    s, c = Cam(av), Cam(avc)
    changed = {p["descriptor"] for p in dz["descriptors"]}
    if ctl["matcher"][0]:
        sel, good = [], True
        for p in dz["descriptors"]:
            k = p["descriptor"]
            d = s.desc(k)
            row = {"descriptor": k, "format": p["format"], "rate": p["rate"], "key": d["key"], "stock_3840x2160": s.select(d, W0, H0), f"stock_{big}": s.select(d, W1, H1),
                   f"changed_{big}": c.select(d, W1, H1), "changed_3840x2160": c.select(d, W0, H0)}
            row["as_designed"] = row["stock_3840x2160"] == k and row[f"stock_{big}"] is None and row[f"changed_{big}"] == k and row["changed_3840x2160"] is None
            good &= row["as_designed"]
            sel.append(row)
        checks["matcher: each of the %d changed descriptors is found for %s, no longer for 3840x2160" % (len(sel), big)] = good and len(sel) == 29
        untouched = []
        for k in range(NDESC):
            d = s.desc(k)
            if d["infr"] or k in changed or d["codec"] not in (4, 0xE, 0x18):
                continue
            if (d["w"], d["h"]) == (W0, H0) or d["w"] >= W1:
                untouched.append({"descriptor": k, "stock": s.select(d, d["w"], d["h"]), "changed": c.select(d, d["w"], d["h"]), "at": c.select(d, W1, H1)})
        checks["matcher: every other 3840x2160 and wider AVC, HEVC, S-I request: the same answer; none finds a descriptor at %s" % big] = (
            bool(untouched) and all(u["stock"] == u["changed"] and u["at"] is None for u in untouched))
        res["encoder_selection"] = {"changed": sel, "untouched_checked": len(untouched)}
    if ctl["clip"][0]:
        clips = [{"raster": [w, h], "stock": s.clip(w, h), "changed": c.clip(w, h)} for w, h in ((W1, H1), (W0, H0), (8192, 4320), (1920, 1080))]
        res["clip_code"] = clips
        checks["clip-format code: %s 0 -> 23 (the 4K code), 3840x2160 23 kept, 8192x4320 3 -> 0 (its row rewritten), 1920x1080 kept" % big] = (
            [x["stock"] for x in clips] == [0, 23, 3, 26] and [x["changed"] for x in clips] == [23, 23, 0, 26])
    table = [struct.unpack_from("<4I", avc, UNIT + 0x10 * k) for k in range(5)]
    r3 = table[3]
    assert r3 == ((0x477, 0x486, 0x474, 0x47A) if five7 else (0x486, 0x474, 0x477, 0x47A)), r3
    if ctl["memory"][0]:
        firsts = {}
        for q in dz["descriptors"]:
            firsts.setdefault(s.desc(q["descriptor"])["codec"], q["descriptor"])
        ok_ids, mem_ids = True, {}
        for cd, k in sorted(firsts.items()):
            d = s.desc(k)
            ch, st0, ch0 = c.unit_ids(d, W1, H1), s.unit_ids(d, W0, H0), c.unit_ids(d, W0, H0)
            mem_ids[hex(cd)] = {"descriptor": k, big: ch, "3840x2160_stock": st0, "3840x2160_changed": ch0}
            ok_ids &= ch["memory_ids_asked"][:4] == [hex(r3[0]), hex(r3[1]), hex(r3[3]), hex(r3[2])] and not ch["errors_logged"] and st0 == ch0
        checks["memory function: a %s request asks row 3 (CD, LD, ES, multi = %s); 3840x2160 asks as stock" % (big, [hex(x) for x in (r3[0], r3[1], r3[3], r3[2])])] = ok_ids
        res["memory_ids_by_codec"] = mem_ids
    prof = profile_offsets(av)
    if ctl["start_block"][0]:
        sgood, starts = True, []
        for p in dz["descriptors"]:
            d = s.desc(p["descriptor"])
            o, ten = prof[d["key"]], d["bitl"] == 1
            a, seq_a = s.start_block(av[o:o + 0x100], d, W0, H0, ten)
            b, seq_b = c.start_block(avc[o:o + 0x100], d, W1, H1, ten)
            first = struct.unpack_from("<H", seq_b, 0xC)[0]
            sgood &= a["returned"] == 1 and not a["errors_logged"] and b["returned"] == 1 and not b["errors_logged"] and b["crop_size"] == [W1, H1]
            if five7:
                sgood &= first == H1 // 2
            starts.append({"descriptor": p["descriptor"], "key": d["key"], big: b, "rows_for_first_core_in_the_block": first})
        checks["start-block builder: every changed profile accepted at %s (crop%s)" % (big, ", rows for the first core = %d, half the picture" % (H1 // 2) if five7 else "")] = sgood
        res["start_block"] = starts
    # ---- static, whatever the controls say: against the reference design of another body
    ok, info = static_reference(name, avc, prof)
    res["static_reference"] = info
    checks["static: after the change every one of the 29 descriptors and its profile equal %s's (%s) of the same profile key, byte for byte%s" % (
        info["reference"], info["reference_build"], " (less the 8 bytes this shape dropped)" if info["reference_build"] == "fx30_601" else "")] = ok
    # ---- codec memory: an estimate (the A7 IV firmware's calculation on these fields; the ZV-E10 II's firmware is another file)
    have = [size_of(i) for i in r3]
    need = {"cd": 0, "ld": 0, "multi": 0}
    for p in dz["descriptors"]:
        n = fw.need(fw_fields(avc, p["descriptor"]))
        for k in need:
            need[k] = max(need[k], n[k])
    fits = need["cd"] <= (have[0] or 0) and need["ld"] <= (have[1] or 0) and need["multi"] <= (have[2] or 0)
    res["codec_memory_estimate"] = {"row_3": {"ids": [hex(i) for i in r3], "bytes": have}, "largest_need_by_the_a7iv_codec_firmware": need, "would_fit": fits,
                                    "note": "NOT the ZV-E10 II codec firmware's own calculation (its vcd_firmware_imola2.bin is the ZV-E1's file); an estimate"}
    checks["codec memory (estimate only): the A7 IV firmware's need for these fields fits the blocks of row 3 %s" % have] = fits
    res["checks"] = checks
    return res


def main():
    av = locate_file.locate(BUILD, "av-cam.bin").read_bytes()
    lm = locate_file.locate(BUILD, "libmpr.so").read_bytes()
    a7 = locate_file.locate("a7iv_602", "av-cam.bin").read_bytes()
    zv = locate_file.locate("zve1_202", "av-cam.bin").read_bytes()
    assert locate_file.locate(BUILD, "vcd_firmware_imola2.bin").read_bytes() == locate_file.locate("zve1_202", "vcd_firmware_imola2.bin").read_bytes()
    fns = located(av, a7, zv)
    ctl = controls(av)
    cfg = parse_dmmcfg.Config(parse_dmmcfg.find_file(BUILD, "setting"), BUILD)
    fw = V.Firmware()

    def size_of(i):
        units = [u for kk in cfg.id_json(i).get("keys", []) for u in kk["units"]] if i else []
        return max(u["size_bytes"] for u in units) if units else None

    out = {"about": "ZV-E10 II 1.02: function-level emulation of the encoder-side designs in the ZV-E10 II's own av-cam.bin and libmpr.so "
                    "(build/run_ogfile_emu_zve10m2.py; see its header for how the functions were located and what is not emulated). Nothing was run on a camera.",
           "functions": fns, "controls_on_stock": {k: {"passed": v[0], "detail": v[1]} for k, v in ctl.items()}, "designs": []}
    print("controls on stock:")
    for k, (okk, detail) in ctl.items():
        print("   %s  %s: %s" % ("PASS" if okk else "FAIL", k, detail[:200]))
    bad = []
    for name in NAMES:
        r = check(name, av, lm, ctl, size_of, fw)
        out["designs"].append(r)
        print("==", name)
        for k, v in r["checks"].items():
            print("   %s  %s" % ("PASS" if v else "FAIL", k[:230]))
            if not v:
                bad.append(f"{name}: {k[:60]}")
        if r["static_reference"]["differences"]:
            print("      static differences:", r["static_reference"]["differences"][:4])
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    print("wrote", DEST)
    n = sum(len(r["checks"]) for r in out["designs"])
    print(("ALL CHECKS PASS (%d)" % n if not bad else "FAILED: " + "; ".join(bad)) + "; controls that did not run: %s" % ([k for k, v in ctl.items() if not v[0]] or "none"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
