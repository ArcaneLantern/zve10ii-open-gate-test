# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# The saved 5.7K setting (kit 0.4): its cause was found by jeromykovatana (https://github.com/jeromykovatana; fx30-open-gate-test issue 31; see NOTICE).
# Their zve10ii-open-gate-test pull request 15 has the same one-instruction form, for that camera.
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Run the built ZV-E10 II 1.02 write libraries (build_zve10m2_write.sh) in Unicorn against a model camera. Offline; no camera. (ZV-E10 II port, 2026-11-30)

  C:\\Python313\\python.exe -B emu_zve10m2_write.py

Made from helper_a6700/emu_a6700_write.py with this camera's models and steps:
  - coprocessor transfers must be whole 64-byte lines to or from the allocated buffer; a transfer TOWARDS the coprocessor may change only
    bytes of a listed site, and only to that site's stock or new bytes;
  - L5/L6 (MULTI_REC, ogsq_zve10m2_v1): the sensor object 0x1459c00 -> control -> +0x69c -> parameter object {vtable 0xd5ce50+8, 31, ids
    0xd5bb48, system, records 0x21a7e44, crop 0xd5bbc4} -> the 0x170-byte stored records, those of modes 0x830/0x890/0x880/0x8d0/0x8c0
    (indices 2, 4, 5, 6, 7) holding the ZV-E10 II's stock records of an NTSC or of a PAL camera, computed here by the ZV-E10 II's own
    calculator (build/emu_drvparam.py zve10m2_102; PAL = the 50 Hz timing table in place of the 60 Hz one), not taken from the designs;
  - W5/W6 (ogsqa_zve10m2_v1): the A6700 contributor's window at L5's places: the same cases, and L5 and W5 refusing each other;
  - L13/L14: the memory manager's pages as the ZV-E10 II's OWN DMM code leaves them after parsing its DmmCfg.bin (build/emu_dmm_server.py
    --build zve10m2_102; groups 0x88/0x8c, parents 0x6fa/0x74d); after L13 the same code must hand out units of the new size;
  - L16/L17, K16/K17, S16/S17: the movie size table as the ZV-E10 II's set-up fills it (build/emu_size_table.py zve10m2_102), the memory
    manager's id rows and key lists from the same DMM model, and the loaded image for the screen words. The stock bytes of the words in
    RAM tables come from those models, NOT from the designs: a design whose stock bytes were wrong would be refused here;
  - level 19/20 steps (L19/L20, N19, K19/K20, J19): av-cam.bin at its physical address and libmpr.so in the process's own mapping.
No playback steps (levels 29/30) on this kit.
Cases per library: apply on stock, apply again (nothing to do), put back (byte for byte), a site holding foreign bytes, a lost write
(undo), a guard wrong; which steps refuse on top of which; and the other kits' libraries of the same steps (A6700, FX30), which must
write nothing here.
"""
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "helper"))
sys.path.insert(0, str(ROOT / "build"))
import emu_built as E  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402
import emu_dmm_server  # noqa: E402
import emu_drvparam  # noqa: E402
import emu_size_table  # noqa: E402
import parse_dmmcfg  # noqa: E402

BUILD = "zve10m2_102"
BASE, CP_HI = 0x108000, 0x10000000
DES = ROOT / "modding/designs"
IMAGER, CTRL, OBJ, CTRL_DRVPARAM = 0x1459C00, 0x1500000, 0x1500800, 0x69C
IDS, RECS, REC, COUNT, VTABLE, CROP = 0xD5BB48, 0x21A7E44, 0x170, 31, 0xD5CE50, 0xD5BBC4
MODES = ("0x830", "0x890", "0x880", "0x8d0", "0x8c0")          # index order 2, 4, 5, 6, 7
DESC, DSIZE = 0x3A8538, 0x88                                    # av-cam.bin descriptors (gen_zve10m2_write_mp.py): the profile key at +0x28
LM_AT = 0x7F82D15000
RESULT = E.RESULT
DEFAULT_DESIGN = E.DESIGN
A67_IMAGER, FX30_IMAGER = 0x17FAB08, 0x13BD0D8                  # where the A6700 (+0x684) and the FX30 (+0x690) have their sensor object


def ex(rel, build=BUILD):
    return (ROOT / f"work/extracted/{build}/0700_part_image/dev" / rel).read_bytes()


def design(name):
    return json.loads((DES / f"{name}.json").read_text(encoding="utf8"))


def lib(name, folder="helper_zve10m2", prefix="zve10m2"):
    return (HERE.parent / folder / f"libJit_{prefix}_{name}.so").read_bytes()


class Mem:
    """Coprocessor memory: the image at 0x108000, zeros elsewhere, with what the model camera adds."""

    def __init__(self, image):
        self.pages, self.image = {}, image

    def page(self, a):
        a &= ~0xFFF
        if a not in self.pages:
            p = bytearray(4096)
            if BASE <= a < BASE + len(self.image):
                chunk = self.image[a - BASE:a - BASE + 4096]
                p[:len(chunk)] = chunk
            self.pages[a] = p
        return self.pages[a]

    def read(self, a, n):
        return bytes(self.page(a + k)[(a + k) & 0xFFF] for k in range(n))

    def write(self, a, data):
        for k, v in enumerate(data):
            self.page(a + k)[(a + k) & 0xFFF] = v

    def snapshot(self):
        return {a: bytes(p) for a, p in self.pages.items()}


class Run(E.Run):
    """emu_c2_write.py's run: every import is modelled here, against Mem."""

    def __init__(self, libbytes, files, dirs, mem, allowed, lose=None):
        saved, E.DESIGN = E.DESIGN, DEFAULT_DESIGN
        super().__init__(libbytes, 5, files, dirs, cp=b"")
        E.DESIGN = saved
        self.mem, self.allowed, self.lose, self.n_writes = mem, allowed, lose, 0

    def go(self):
        self.uc.reg_write(R.UC_ARM64_REG_SP, E.STACK - 0x1000)
        self.uc.reg_write(R.UC_ARM64_REG_X30, E.RET)
        self.uc.emu_start(self.ctor, E.RET, count=4_000_000_000)
        if not self.bad and self.uc.reg_read(R.UC_ARM64_REG_PC) != E.RET:
            self.bad = "the constructor did not return"
        return self

    def on_import(self, uc, address, size, _):
        x = lambda n: uc.reg_read(getattr(R, "UC_ARM64_REG_X%d" % n))
        name, ret = self.imports.get(address), 0
        if name == "_Z9dmm_allocjPj":
            uc.mem_write(x(1), struct.pack("<I", E.BUF_HANDLE))
            ret = self.buf
        elif name == "_Z8dmm_freej":
            pass
        elif name == "sen_dma_transfer":
            d, src, dst, n = x(0) & 0xFFFFFFFF, x(1), x(2), x(3) & 0xFFFFFFFF
            cp = src if d == 0 else dst
            if d not in (0, 1) or (dst if d == 0 else src) != self.buf or cp & 63 or n & 63 or not 0 < n <= 4096 or cp < BASE or cp + n > CP_HI:
                self.bad = "a transfer that is not whole lines to or from the buffer: dir %d src %#x dst %#x size %d" % (d, src, dst, n)
                uc.emu_stop()
                return
            va = next(v for v, off in self.map_phys.items() if v in self.maps and off <= self.buf < off + self.maps[v]) + self.buf % 4096
            if d == 0:
                uc.mem_write(va, self.mem.read(cp, n))
            else:
                data, now = bytes(uc.mem_read(va, n)), self.mem.read(cp, n)
                for k in range(n):
                    if data[k] != now[k] and data[k] not in self.allowed.get(cp + k, ()):
                        self.bad = "a write that changes %#x to %#x, which is not a listed site's stock or new byte" % (cp + k, data[k])
                        uc.emu_stop()
                        return
                self.n_writes += 1
                if self.lose != self.n_writes:
                    self.mem.write(cp, data)
        else:
            self.bad = "call of an unexpected import %r" % name
            uc.emu_stop()
            return
        uc.reg_write(R.UC_ARM64_REG_X0, ret)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_X30))


def dmm_server(opens=(), frees=()):
    emu_dmm_server.use_build(BUILD)
    cfg = parse_dmmcfg.Config(parse_dmmcfg.find_file(BUILD), BUILD)
    srv = emu_dmm_server.Server(cfg.data, cfg)
    assert srv.init() == 0
    for i in opens:
        assert srv.open(i)["ok"]
    for n in frees:
        assert srv.free(n)["ok"]
    return srv


def stock_records(image):
    """{system: {hex(mode id): record}} from the ZV-E10 II's own calculator (build/emu_drvparam.py zve10m2_102): NTSC with the 60 Hz timing
    table, PAL with the 50 Hz one put in its place (as build/build_og_zve10m2.py's stored() does)."""
    f = emu_drvparam.CONSTS[BUILD]["fields"]
    pal = [(f[0x2C], image[f[0x30] - BASE:f[0x30] - BASE + 24 * COUNT])]
    out = {}
    for system, patches in (("ntsc", []), ("pal", pal)):
        recs, log = emu_drvparam.records(BUILD, patches)
        assert not log and all(v[2] is None for v in recs.values()), (system, log)
        out[system] = {hex(mid): v[1] for mid, v in recs.items()}
    return out


def main():
    fail, cases = [], []
    ok = lambda cond, text: (print(("PASS  " if cond else "FAIL  ") + text), cases.append(text), fail.append(text) if not cond else None)
    image = ex("nflasha8/cpapp-b.bin")
    files = E.tree()
    files["/dev/mem"] = b""
    dirs = {"/tmp_wbshd", "/sys/module/liro/parameters", "/proc/driver/pcie"}

    def go(libbytes, mem, allowed, **kw):
        r = Run(libbytes, files, dirs, mem, allowed, **kw).go()
        return r, r.writes.get(RESULT, b"").decode("utf8", "replace")

    def changed_only(mem, before, allowed):
        """No byte outside `allowed` differs from `before` (pages the run only read were added to mem.pages: compared with the image or zeros)."""
        for a, p in mem.pages.items():
            b = before.get(a)
            if b is None:
                b = image[a - BASE:a - BASE + 4096].ljust(4096, b"\0") if BASE <= a < BASE + len(image) else bytes(4096)
            if any(p[k] != b[k] and (a + k) not in allowed for k in range(4096)):
                return False
        return True

    def state(mem, allowed):
        vals = [(mem.read(a, 1)[0], pr) for a, pr in allowed.items()]
        return "stock" if all(v == pr[0] for v, pr in vals) else "new" if all(v == pr[1] for v, pr in vals) else "mixed"

    # ---- L5 / L6 and W5 / W6: the sensor sites and the five stored records (MULTI_REC), NTSC and PAL
    emu_drvparam_vt = emu_drvparam.CONSTS[BUILD]["fields"]
    assert emu_drvparam_vt[0x0] == VTABLE + 8 and emu_drvparam_vt[0x8] == IDS and emu_drvparam_vt[0x10] == RECS and emu_drvparam_vt[0x14] == CROP
    d = design("ogsq_zve10m2_v1")
    dw = design("ogsqa_zve10m2_v1")
    stock_all = stock_records(image)
    ids = struct.unpack_from("<%dI" % COUNT, image, IDS - BASE)
    ok([ids.index(int(m, 16)) for m in MODES] == [2, 4, 5, 6, 7] and all(d["stored_records"][m]["index"] == ids.index(int(m, 16)) == dw["stored_records"][m]["index"] for m in MODES),
       "the five modes sit at indices 2, 4, 5, 6, 7 of the ZV-E10 II's id table, as both sensor designs say")

    def sites_of(dsg):
        al = {}
        for p in dsg["patches"]:
            a = int(p["addr"], 16)
            for k, (o, n) in enumerate(zip(bytes.fromhex(p["old"]), bytes.fromhex(p["new"]))):
                if o != n:
                    al[a + k] = (o, n)
        return al

    def allowed_of(dsg, system):
        al = sites_of(dsg)
        for m in MODES:
            sr = dsg["stored_records"][m]
            st, nw = bytes.fromhex(sr[system]["stock"]), bytes.fromhex(sr[system]["design"])
            for k in range(REC):
                if st[k] != nw[k]:
                    al[RECS + sr["index"] * REC + k] = (st[k], nw[k])
        return al

    allowed_for = lambda system: allowed_of(d, system)
    allowedw = lambda system: allowed_of(dw, system)

    def camera(system="ntsc", img=image, imager=IMAGER):
        """The pointer chain and all 31 stored records as the ZV-E10 II's own calculator gives them for this system (emulated)."""
        m = Mem(img)
        m.write(imager, struct.pack("<I", CTRL))
        m.write(CTRL + CTRL_DRVPARAM, struct.pack("<I", OBJ))
        m.write(OBJ, struct.pack("<6I", VTABLE + 8, COUNT, IDS, 1 if system == "pal" else 0, RECS, CROP))
        for i, mid in enumerate(ids):
            m.write(RECS + i * REC, stock_all[system][hex(mid)])
        return m

    # the designs' stock records are the emulated ones at every site offset (the calculator's output, not the design, seeds the model)
    for dsg, label in ((d, "ogsq_zve10m2_v1"), (dw, "ogsqa_zve10m2_v1")):
        same = all(bytes.fromhex(dsg["stored_records"][m][s]["stock"])[int(o, 16)] == stock_all[s][m][int(o, 16)]
                   for m in MODES for s in ("ntsc", "pal") for o in dsg["stored_records"][m]["offsets_that_differ"])
        whole = all(bytes.fromhex(dsg["stored_records"][m][s]["stock"]) == stock_all[s][m] for m in MODES for s in ("ntsc", "pal"))
        ok(same, f"{label}: its stock stored-record bytes equal the ZV-E10 II calculator's output at every site offset (5 modes, NTSC and PAL)"
           + ("; the whole records too" if whole else "; NOTE: not the whole records"))
    L5, L6, W5, W6 = lib("L5"), lib("L6"), lib("W5"), lib("W6")
    for dsg, A, B, nm in ((d, L5, L6, "L"), (dw, W5, W6, "W")):
        n_sites = len(dsg["patches"])
        for system in ("ntsc", "pal"):
            al = allowed_of(dsg, system)
            mem = camera(system)
            before = mem.snapshot()
            r, t = go(A, mem, al)
            ok(not r.bad and "DONE: all %d sites hold the target bytes (apply)" % (n_sites + 5) in t and state(mem, al) == "new" and changed_only(mem, before, al)
               and ("NTSC" if system == "ntsc" else "PAL") in t.split("the stored records are the ")[-1].split("\n")[0],
               f"{nm}5 ({dsg['design']}) on a stock {system.upper()} ZV-E10 II: {n_sites} sites and the five stored records new, nothing else changed, the variant named ({r.n_writes} line writes)"
               + ("" if not r.bad else " [%s]" % r.bad))
            r, t = go(A, mem, al)
            ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{nm}5 again ({system.upper()}): nothing to do, no write")
            r, t = go(B, mem, al)
            ok(not r.bad and "(put back)" in t and "DONE" in t and state(mem, al) == "stock" and changed_only(mem, before, {}), f"{nm}6 ({system.upper()}): everything stock again, byte for byte")
            r, t = go(B, mem, al)
            ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{nm}6 on a stock camera ({system.upper()}): nothing to do, no write")
        al = allowed_of(dsg, "ntsc")
        mem = camera()
        before = mem.snapshot()
        mem.write(int(dsg["patches"][0]["addr"], 16), b"\x55")
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "holds neither the stock nor the new bytes; nothing is written" in t, f"{nm}5 with a site holding other bytes: nothing is written")
        mem = camera()
        mem.write(int(dsg["patches"][-1]["addr"], 16), b"\x55")
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "nothing is written" in t, f"{nm}5 with its last (register matrix) site holding other bytes: nothing is written")
        for lose in (1, 7, n_sites + 5):
            mem = camera()
            before = mem.snapshot()
            r, t = go(A, mem, al, lose=lose)
            ok(not r.bad and "NOT DONE: a step failed; every site this run touched was put back" in t and state(mem, al) == "stock" and changed_only(mem, before, {}),
               f"{nm}5 with line write {lose} lost: reported, every site put back")
        mem = camera()
        mem.write(OBJ + 0x10, bytes(4))
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "was not found" in t, f"{nm}5 with a null records pointer: nothing is written")
        mem = camera()
        mem.write(IDS + 4 * dsg["stored_records"]["0x890"]["index"], struct.pack("<I", 0x1234))
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0, f"{nm}5 when one of the five modes is not in the id table: nothing is written")
        mem = camera()                                      # one record of the other system among the five: no variant fits all
        sr = dsg["stored_records"]["0x880"]
        mem.write(RECS + sr["index"] * REC, bytes.fromhex(sr["pal"]["stock"]))
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "neither timing variant" in t, f"{nm}5 with one stored record of the other system: nothing is written")
        mem = camera(imager=A67_IMAGER)                     # the pointer where the A6700 has it, not where the ZV-E10 II has it
        mem.write(IMAGER, bytes(4))
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "was not found" in t, f"{nm}5 with the ZV-E10 II's sensor object empty (the chain at the A6700's address): nothing is written")
        mem = camera()                                      # the pointer at the A6700's offset (+0x684) only
        mem.write(CTRL + CTRL_DRVPARAM, bytes(4))
        mem.write(CTRL + 0x684, struct.pack("<I", OBJ))
        r, t = go(A, mem, al)
        ok(not r.bad and r.n_writes == 0 and "was not found" in t, f"{nm}5 with the drive-parameter pointer at the A6700's +0x684 and not at +0x69c: nothing is written")
    # L5 and W5: the same places, different bytes; each refuses the other's state
    for system in ("ntsc", "pal"):
        al, alw = allowed_for(system), allowedw(system)
        both = {a: tuple(sorted(set(al.get(a, ())) | set(alw.get(a, ())))) for a in set(al) | set(alw)}
        mem = camera(system)
        before = mem.snapshot()
        go(W5, mem, alw)
        snap = mem.snapshot()
        r, t = go(L5, mem, both)
        ok(not r.bad and r.n_writes == 0 and "nothing is written" in t and changed_only(mem, snap, {}), f"L5 on a camera holding W5's state ({system.upper()}): refused, nothing written")
        r, t = go(L6, mem, both)
        ok(not r.bad and r.n_writes == 0 and changed_only(mem, snap, {}), f"L6 on a camera holding W5's state ({system.upper()}): nothing written (W6 is its put back)")
        r, t = go(W6, mem, alw)
        ok(not r.bad and "DONE" in t and changed_only(mem, before, {}), f"W6 then gives stock again ({system.upper()}), byte for byte")
        go(L5, mem, al)
        snap = mem.snapshot()
        r, t = go(W5, mem, both)
        ok(not r.bad and r.n_writes == 0 and "nothing is written" in t and changed_only(mem, snap, {}), f"W5 on a camera holding L5's state ({system.upper()}): refused, nothing written")
        r, t = go(W6, mem, both)
        ok(not r.bad and r.n_writes == 0 and changed_only(mem, snap, {}), f"W6 on a camera holding L5's state ({system.upper()}): nothing written (L6 is its put back)")
        r, t = go(L6, mem, al)
        ok(not r.bad and "DONE" in t and changed_only(mem, before, {}), f"L6 then gives stock again ({system.upper()}), byte for byte")
    # the other kits' sensor steps on a ZV-E10 II: they must write nothing
    for label, path, their_imager in (("A6700 kit L5 (ogsq_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_L5.so", A67_IMAGER),
                                      ("A6700 kit T5 (ogsq32_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_T5.so", A67_IMAGER),
                                      ("A6700 kit Q5 (ogsq50_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_Q5.so", A67_IMAGER),
                                      ("FX30 kit L5 (ogsq_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_L5.so", FX30_IMAGER)):
        if not path.is_file():
            print("NOTE  %s not built: skipped" % label)
            continue
        for system in ("ntsc", "pal"):
            mem = camera(system, imager=their_imager)       # even with its pointer chain made to reach the ZV-E10 II's real parameter object
            for off in (0x684, 0x690, 0x69C):
                mem.write(CTRL + off, struct.pack("<I", OBJ))
            before = mem.snapshot()
            r, t = go(path.read_bytes(), mem, {})
            ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{label} on a {system.upper()} ZV-E10 II, its chain led to the ZV-E10 II's records: nothing is written")

    # ---- L13 / L14: the memory manager
    dd = design("dmmwb_zve10m2_v1")
    E.DESIGN = "dmmwb_zve10m2_v1"
    sites = [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in dd["sites"]]
    d_allowed = {a + k: (o[k], n[k]) for a, o, n in sites for k in range(4)}

    def dmm_mem(srv):
        m = Mem(image)
        for a, b in srv.snapshot().values():
            m.write(a, b)
        # On the ZV-E10 II the server's two pointers (unit objects 0x1638278, workspace 0x1638724) share the snapshot's page of globals; the
        # 5.76K step reads the id rows and key lists (0x2183ce0.., 0x2185ce0..), which the snapshot does not hold: they come from the same emulator.
        for a, n in ((0x2183000, 0x5000),):
            m.write(a, bytes(srv.uc.mem_read(a, n)))
        return m

    emu_dmm_server.use_build(BUILD)
    ok(emu_dmm_server.G_UNITS == 0x1638278 and emu_dmm_server.G_WS == 0x1638724,
       "the DMM model's pointers are those the L13 build names (globals 0x1638000: unit objects +0x278, workspace +0x724)")
    srv = dmm_server()
    mem = dmm_mem(srv)
    ok(all(mem.read(a, 4) == o for a, o, _ in sites), "the ZV-E10 II's own DMM set-up leaves the stock sizes at the four words of dmmwb_zve10m2_v1 (the model is not seeded from the design)")
    ok(all(mem.read(int(g["ram_address"], 16), 20) == bytes.fromhex(g["file_hex"]) for g in dd["parent_guards"] + dd["unit_record_guards"]),
       "the same set-up leaves the design's unit records and the parents' records (0x6fa, 0x6fa, 0x74d) as the design lists them")
    before = mem.snapshot()
    L13, L14 = lib("L13"), lib("L14")
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and "DONE" in t and "three units of the new size fit" in t and all(mem.read(a, 4) == n for a, _, n in sites) and changed_only(mem, before, d_allowed),
       f"L13 on the ZV-E10 II's own DMM state (nothing open): the four words new, nothing else changed ({r.n_writes} line writes)" + ("" if not r.bad else " [%s]" % r.bad))
    srv2 = dmm_server()
    for a, _, n in sites:
        srv2.uc.mem_write(a, n)
    o = srv2.open(0x43E)
    ok(o["ok"] and [e["size"] for e in o["extents"]] == [dd["summary"]["unit_size"]], "after L13 the ZV-E10 II's allocator code hands out a write buffer of %s bytes" % format(dd["summary"]["unit_size"], ","))
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and r.n_writes == 0 and ("NOTHING TO DO" in t or "already" in t), "L13 again: no write")
    r, t = go(L14, mem, d_allowed)
    ok(not r.bad and "DONE" in t and all(mem.read(a, 4) == o_ for a, o_, _ in sites) and changed_only(mem, before, {}), "L14: the four words stock again, byte for byte")
    r, t = go(L14, mem, d_allowed)
    ok(not r.bad and r.n_writes == 0, "L14 on a stock camera: no write")
    busy = dmm_server(opens=(0x43E,))
    mem = dmm_mem(busy)
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and r.n_writes == 0 and "nothing is written" in t, "L13 while a movie write buffer is open (a block divided as the old layout): refused, nothing written")
    freed = dmm_server(opens=(0x43E,), frees=(0,))
    mem = dmm_mem(freed)
    before = mem.snapshot()
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and "DONE" in t and changed_only(mem, before, d_allowed), "L13 after that buffer was freed again: applied")
    mem = dmm_mem(dmm_server())
    a0 = sites[0][0]
    mem.write(a0 - 12 + 4, b"\x99")                          # a byte of the record that is not the site: not as in the file
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and r.n_writes == 0 and "nothing is written" in t, "L13 with a unit record not as in the file: nothing is written")
    mem = dmm_mem(dmm_server())
    mem.write(a0, b"\x00\x00\x55\x01")                       # a size that is neither stock nor new
    r, t = go(L13, mem, d_allowed)
    ok(not r.bad and r.n_writes == 0 and "nothing is written" in t, "L13 with a size word holding other bytes: nothing is written")
    for k, g in enumerate(dd["parent_guards"]):
        mem = dmm_mem(dmm_server())
        pa = int(g["ram_address"], 16)
        mem.write(pa + 12, struct.pack("<I", 3 * dd["summary"]["unit_size"] - 128))
        r, t = go(L13, mem, d_allowed)
        ok(not r.bad and r.n_writes == 0 and "nothing is written" in t, f"L13 with parent record {k} ({g['key']}) changed (too small for three units): nothing is written")
    for lose in (1, 2, 3):
        mem = dmm_mem(dmm_server())
        r, t = go(L13, mem, d_allowed, lose=lose)
        ok(not r.bad and "NOT DONE" in t and all(mem.read(a, 4) == o_ for a, o_, _ in sites), f"L13 with line write {lose} lost: everything put back")
    for label, path in (("A6700 kit L13 (dmmwb_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_L13.so"),
                        ("FX30 kit L13", HERE.parent / "helper_fx30/libJit_fx30_L13.so")):
        if path.is_file():
            mem = dmm_mem(dmm_server())
            before = mem.snapshot()
            r, t = go(path.read_bytes(), mem, {})
            ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{label} on a ZV-E10 II's DMM state: nothing is written")
        else:
            print("NOTE  %s not built (that kit has no such step): skipped" % label)

    # ---- L16 / L17 (output size), K16 / K17 (5.76K words), S16 / S17 (screen words)
    E.DESIGN = DEFAULT_DESIGN
    t_, srows, _ = emu_size_table.table(BUILD)
    ok(t_ == 0x15FEE5C, "the size table the ZV-E10 II's set-up fills is at 0x15fee5c, the designs' size-table region")

    def words_mem():
        m = dmm_mem(dmm_server())                           # the memory manager's id rows and key lists, as its own set-up leaves them
        for k, (w, h, mid) in enumerate(srows):
            m.write(t_ + 8 * k, struct.pack("<2HI", w, h, mid))
        return m
    wd = {}
    for name, s_apply, s_back in (("outsz2560_zve10m2_v1", "L16", "L17"), ("og57cp_zve10m2_v2", "K16", "K17"), ("lcdfill_zve10m2_v1", "S16", "S17")):
        dwd = design(name)
        w_allowed = {}
        for s in dwd["sites"]:
            a = int(s["ram_address"], 16)
            for k, (o, n) in enumerate(zip(bytes.fromhex(s["old"]), bytes.fromhex(s["new"]))):
                w_allowed[a + k] = (o, n)
        wd[s_apply] = (dwd, w_allowed)
        La, Lb = lib(s_apply), lib(s_back)
        mem = words_mem()
        ok(all(mem.read(int(s["ram_address"], 16), 4) == bytes.fromhex(s["old"]) for s in dwd["sites"])
           and all(mem.read(int(g["ram_address"], 16), len(g["bytes"]) // 2) == bytes.fromhex(g["bytes"]) for g in dwd["guards"]),
           f"{name}: the ZV-E10 II's own set-ups (size table, memory manager) and its image hold the design's stock words and guards")
        before = mem.snapshot()
        r, t = go(La, mem, w_allowed)
        ok(not r.bad and "DONE" in t and state(mem, w_allowed) == "new" and changed_only(mem, before, w_allowed),
           f"{s_apply} ({name}) on the model: {len(dwd['sites'])} word(s) new, nothing else changed ({r.n_writes} line writes)" + ("" if not r.bad else " [%s]" % r.bad))
        r, t = go(La, mem, w_allowed)
        ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{s_apply} again: nothing to do")
        r, t = go(Lb, mem, w_allowed)
        ok(not r.bad and "DONE" in t and state(mem, w_allowed) == "stock" and changed_only(mem, before, {}), f"{s_back}: stock again, byte for byte")
        r, t = go(Lb, mem, w_allowed)
        ok(not r.bad and r.n_writes == 0, f"{s_back} on a stock camera: no write")
        bad_guard = None
        for g in dwd["guards"]:
            mem = words_mem()
            ga = int(g["ram_address"], 16)
            mem.write(ga, bytes([mem.read(ga, 1)[0] ^ 1]))
            r, t = go(La, mem, w_allowed)
            if r.bad or r.n_writes:
                bad_guard = ga
                break
        ok(bad_guard is None, f"{s_apply} with any one of its {len(dwd['guards'])} guards wrong: nothing is written" + ("" if bad_guard is None else " (guard %#x let it write)" % bad_guard))
        for s in dwd["sites"]:                               # each word (not only the first) holding other bytes
            mem = words_mem()
            mem.write(int(s["ram_address"], 16), b"\x5a\x5a\x5a\x5a")
            r, t = go(La, mem, w_allowed)
            if r.bad or r.n_writes:
                break
        ok(not r.bad and r.n_writes == 0, f"{s_apply} with any one of its {len(dwd['sites'])} word(s) holding other bytes: nothing is written")
        mem = words_mem()
        r, t = go(La, mem, w_allowed, lose=1)
        ok(not r.bad and "NOT DONE" in t and state(mem, w_allowed) == "stock", f"{s_apply} with the first line write lost: everything put back")
    # ---- 2026-12-23: the unit-count byte that the camera saves: K16 leaves it alone, the clear step UC16 puts 0 back for a 3
    import emu_saved57
    emu_saved57.cases(ok, go, words_mem, image, 0x15FF090, ("UC16 (units0_zve10m2_v1)", design("units0_zve10m2_v1"), lib("UC16")),
                      [("K16 / K17 (og57cp_zve10m2_v2)", design("og57cp_zve10m2_v2"), lib("K16"), lib("K17"))])
    both = {a: tuple(sorted(set(wd["L16"][1].get(a, ())) | set(wd["K16"][1].get(a, ())))) for a in set(wd["L16"][1]) | set(wd["K16"][1])}
    mem = words_mem()
    go(lib("L16"), mem, wd["L16"][1])
    snap = mem.snapshot()
    r, t = go(lib("K16"), mem, both)
    ok(not r.bad and r.n_writes == 0 and "nothing is written" in t and changed_only(mem, snap, {}), "K16 on a camera holding L16's output size: refused, nothing written (the two states cannot be mixed)")
    r, t = go(lib("K17"), mem, both)
    ok(not r.bad and r.n_writes == 0 and changed_only(mem, snap, {}), "K17 on a camera holding L16's output size: nothing written (L17 is its put back)")
    mem = words_mem()
    go(lib("K16"), mem, wd["K16"][1])
    snap = mem.snapshot()
    r, t = go(lib("L16"), mem, both)
    ok(not r.bad and r.n_writes == 0 and "nothing is written" in t and changed_only(mem, snap, {}), "L16 on a camera holding K16's words: refused, nothing written")
    r, t = go(lib("L17"), mem, both)
    ok(not r.bad and r.n_writes == 0 and changed_only(mem, snap, {}), "L17 on a camera holding K16's words: nothing written (K17 is its put back)")
    mem = words_mem()                                       # the screen step beside either size state: disjoint places
    before = mem.snapshot()
    al_s = {**wd["L16"][1], **wd["S16"][1]}
    r1, t1 = go(lib("L16"), mem, al_s)
    r2, t2 = go(lib("S16"), mem, al_s)
    ok(not r1.bad and not r2.bad and "DONE" in t1 and "DONE" in t2 and state(mem, al_s) == "new" and changed_only(mem, before, al_s), "L16 then S16: both applied (disjoint places)")
    for label, path in (("A6700 kit S16 (lcdfill_a6700_v2)", HERE.parent / "helper_a6700/libJit_a6700_S16.so"),
                        ("A6700 kit L16 (outsz2560_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_L16.so"),
                        ("A6700 kit K16 (og57cp_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_K16.so"),
                        ("FX30 kit S16 (lcd32dsq_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_S16.so"),
                        ("FX30 kit L16 (outsz2560_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_L16.so"),
                        ("FX30 kit K16", HERE.parent / "helper_fx30/libJit_fx30_K16.so")):
        if path.is_file():
            mem = words_mem()
            before = mem.snapshot()
            r, t = go(path.read_bytes(), mem, {})
            ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{label} on a ZV-E10 II: nothing is written")
        else:
            print("NOTE  %s not built: skipped" % label)

    # ---- the level 19/20 steps: encoder side
    av, lm = ex("nflasha3/av-cam.bin"), ex("nflasha15/lib/libmpr.so")
    av = bytes([0x5A]) * 0x1000 + av[0x1000:]
    phoff, phentsize, phnum = struct.unpack_from("<Q", lm, 0x20)[0], *struct.unpack_from("<HH", lm, 0x36)
    span = next(struct.unpack_from("<IIQQQQQQ", lm, phoff + k * phentsize) for k in range(phnum) if struct.unpack_from("<I", lm, phoff + k * phentsize)[0] == 1)[5]
    lspan = (span + 0xFFF) & ~0xFFF
    lm0 = lm[:span].ljust(lspan, b"\0")
    mfiles = dict(files)
    mfiles["/proc/self/mem"] = b""
    mfiles["/proc/self/maps"] = (b"00400000-00409000 r-xp 00000000 fc:8f 81970                              /usr/bin/im.elf\n"
                                 + b"%x-%x r-xp 00000000 fc:8f 55354                          /usr/lib/libmpr.so\n" % (LM_AT, LM_AT + lspan)
                                 + b"%x-%x ---p %08x fc:8f 55354                          /usr/lib/libmpr.so\n" % (LM_AT + lspan, LM_AT + lspan + 0x10000, lspan)
                                 + b"7f8b936000-7f8b991000 r-xp 00000000 fc:8f 55344                          /usr/lib/libsencore.so\n")
    V2, V1, K57, K57N = ("ogfile2560_hs_s_zve10m2_v2", "ogfile2560_hs_s_zve10m2_v1", "ogfile57r300m1_zve10m2_v4", "ogfile57r300m1_zve10m2_v3")
    sts = {}
    for dn in (V2, V1, K57, K57N):
        fl = design(dn)
        sts[dn] = {"av-cam.bin": [], "libmpr.so": []}
        for p in fl["patches"]:
            sts[dn][p["binary"]].append((int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])))
    ok(all(av[o:o + len(old)] == old for dn in sts for o, old, _ in sts[dn]["av-cam.bin"]) and all(lm[o:o + len(old)] == old for dn in sts for o, old, _ in sts[dn]["libmpr.so"]),
       "the four encoder designs' stock bytes are the 1.02 av-cam.bin's and libmpr.so's at every site")

    def applied(blob, dn, which):
        b = bytearray(blob)
        for o, old, new in sts[dn][which]:
            b[o:o + len(new)] = new
        return bytes(b)

    def mp(step, av_mem, lm_mem, libpath=None, **wrong):
        r = E.Run(libpath.read_bytes() if libpath else lib(step), int(step[1:]), mfiles, dirs, {E.AVCAM_PHYS: av_mem}, own={LM_AT: lm_mem})
        r.kview_fail = False
        r.stale = {E.AVCAM_PHYS + o for o in wrong.get("stale", ())}
        r.pwrite_lost = {LM_AT + o for o in wrong.get("pwrite_lost", ())}
        r.go()
        return r, r.writes.get(RESULT, b"").decode("utf8", "replace"), bytes(r.phys[E.AVCAM_PHYS]), bytes(r.uc.mem_read(LM_AT, lspan))

    def on(dn, a=av, m=lm0):
        return applied(a, dn, "av-cam.bin"), applied(m, dn, "libmpr.so")
    av2, lm2 = on(V2)
    av1, lm1 = on(V1)
    avk, lmk = on(K57)
    avj, lmj = on(K57N)
    ok(av1 == av2 and lm1 != lm2 and len(sts[V2]["libmpr.so"]) - len(sts[V1]["libmpr.so"]) == 2,
       "the two 4K encoder designs differ only in libmpr.so (the two MP4 header heights)")
    ok(avj == avk and lmj != lmk and len(sts[K57]["libmpr.so"]) - len(sts[K57N]["libmpr.so"]) == 9,
       "the two 5.76K encoder designs differ only in libmpr.so (the nine MP4 size sites)")
    for apply_, back, dn in (("L19", "L20", V2), ("K19", "K20", K57)):
        a_new, m_new = on(dn)
        r, t, a, m = mp(apply_, av, lm0)
        ok(not r.bad and a == a_new and m == m_new and "DONE" in t, f"{apply_} ({dn}): {len(sts[dn]['av-cam.bin'])} + {len(sts[dn]['libmpr.so'])} sites new, every other byte unchanged"
           + ("" if not r.bad else " [%s]" % r.bad))
        r, t, a, m = mp(apply_, a_new, m_new)
        ok(not r.bad and a == a_new and m == m_new and not r.pwrites and not r.map_writes, f"{apply_} again: no write")
        r, t, a, m = mp(back, a_new, m_new)
        ok(not r.bad and a == av and m == lm0 and "DONE" in t, f"{back}: both stock again, byte for byte")
        r, t, a, m = mp(back, av, lm0)
        ok(not r.bad and a == av and m == lm0 and not r.pwrites and not r.map_writes, f"{back} on a stock camera: no write")
        r, t, a, m = mp(apply_, av, lm0, pwrite_lost=[sts[dn]["libmpr.so"][0][0]])
        ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, f"{apply_} with a libmpr.so write lost: everything put back")
        r, t, a, m = mp(apply_, av, lm0, pwrite_lost=[sts[dn]["libmpr.so"][-1][0]])
        ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, f"{apply_} with its last libmpr.so write lost: everything put back")
        r, t, a, m = mp(apply_, av, lm0, stale=[sts[dn]["av-cam.bin"][3][0]])
        ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, f"{apply_} with the kernel's view not following a write: everything put back")
        x = bytearray(av)                                   # an av-cam.bin site holding foreign bytes
        o0, old0, _ = sts[dn]["av-cam.bin"][0]
        x[o0] ^= 0xFF
        r, t, a, m = mp(apply_, bytes(x), lm0)
        ok(not r.bad and a == bytes(x) and m == lm0 and not r.pwrites and not r.map_writes and "nothing is written" in t, f"{apply_} with an av-cam.bin site holding other bytes: nothing is written")
        y = bytearray(lm0)                                  # a libmpr.so site holding foreign bytes
        o0, old0, _ = sts[dn]["libmpr.so"][0]
        y[o0] ^= 0xFF
        r, t, a, m = mp(apply_, av, bytes(y))
        ok(not r.bad and a == av and m == bytes(y) and not r.pwrites and not r.map_writes and "nothing is written" in t, f"{apply_} with a libmpr.so site holding other bytes: nothing is written")
    r, t, a, m = mp("N19", av, lm0)
    ok(not r.bad and a == av1 and m == lm1 and "DONE" in t, f"N19 ({V1}, --no-meta): its {len(sts[V1]['av-cam.bin'])} + {len(sts[V1]['libmpr.so'])} sites new, the heights stock")
    r, t, a, m = mp("N19", av1, lm1)
    ok(not r.bad and a == av1 and m == lm1 and not r.pwrites and not r.map_writes, "N19 again: no write")
    r, t, a, m = mp("N19", av2, lm2)
    ok(not r.bad and a == av2 and m == lm2 and not r.pwrites and not r.map_writes, "N19 on a camera holding L19's state: no write (L19's heights are not N19's sites)")
    r, t, a, m = mp("L20", av1, lm1)
    ok(not r.bad and a == av and m == lm0 and "DONE" in t, "L20 on a camera holding N19's state: both stock again, byte for byte")
    r, t, a, m = mp("L19", av1, lm1)
    ok(not r.bad and a == av2 and m == lm2 and "DONE" in t and len(r.pwrites) == 2 and not r.map_writes, "L19 on a camera holding N19's state: only the two heights written")
    r, t, a, m = mp("J19", av, lm0)
    ok(not r.bad and a == avj and m == lmj and "DONE" in t, f"J19 ({K57N}, --no-meta): its {len(sts[K57N]['av-cam.bin'])} + {len(sts[K57N]['libmpr.so'])} sites new, the nine MP4 size sites stock")
    r, t, a, m = mp("J19", avj, lmj)
    ok(not r.bad and a == avj and m == lmj and not r.pwrites and not r.map_writes, "J19 again: no write")
    r, t, a, m = mp("J19", avk, lmk)
    ok(not r.bad and a == avk and m == lmk and not r.pwrites and not r.map_writes, "J19 on a camera holding K19's state: no write")
    r, t, a, m = mp("K20", avj, lmj)
    ok(not r.bad and a == av and m == lm0 and "DONE" in t, "K20 on a camera holding J19's state: both stock again, byte for byte")
    r, t, a, m = mp("K19", avj, lmj)
    ok(not r.bad and a == avk and m == lmk and "DONE" in t and not r.map_writes, f"K19 on a camera holding J19's state: only the nine MP4 size sites written ({len(r.pwrites)} libmpr.so writes)")
    r, t, a, m = mp("J19", av, lm0, pwrite_lost=[sts[K57N]["libmpr.so"][0][0]])
    ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, "J19 with a libmpr.so write lost: everything put back")
    # which encoder states refuse each other: L19 (and N19) and K19 (and J19) share rows
    for step, am, mm, label in (("K19", av2, lm2, "L19's state"), ("L19", avk, lmk, "K19's state"), ("J19", av2, lm2, "L19's state"), ("N19", avk, lmk, "K19's state"),
                                ("K19", av1, lm1, "N19's state"), ("L19", avj, lmj, "J19's state"), ("J19", av1, lm1, "N19's state"), ("N19", avj, lmj, "J19's state"),
                                ("L20", avk, lmk, "K19's state"), ("K20", av2, lm2, "L19's state")):
        r, t, a, m = mp(step, am, mm)
        ok(not r.bad and a == am and m == mm and not r.pwrites and not r.map_writes and "nothing is written" in t, f"{step} on a camera holding {label}: refused, nothing written")
    for step in ("L19", "N19", "K19", "J19"):
        dn = {"L19": V2, "N19": V1, "K19": K57, "J19": K57N}[step]
        x = bytearray(av)
        x[DESC + design(dn)["descriptors"][0]["descriptor"] * DSIZE + 0x28] ^= 1
        r, t, a, m = mp(step, bytes(x), lm0)
        ok(not r.bad and a == bytes(x) and m == lm0 and not r.pwrites and not r.map_writes, f"{step} with a guard of av-cam.bin wrong (a descriptor's profile key): nothing is written")
        y = bytearray(lm0)
        y[3] ^= 1                                           # the file's first 16 bytes are a libmpr.so guard
        r, t, a, m = mp(step, av, bytes(y))
        ok(not r.bad and a == av and m == bytes(y) and not r.pwrites and not r.map_writes, f"{step} with a guard of libmpr.so wrong (its ELF header): nothing is written")
    for label, path in (("A6700 kit L19 (ogfile2560_hs_s_a6700_v2)", HERE.parent / "helper_a6700/libJit_a6700_L19.so"),
                        ("A6700 kit N19 (ogfile2560_hs_s_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_N19.so"),
                        ("A6700 kit K19 (ogfile57r260_a6700_v1)", HERE.parent / "helper_a6700/libJit_a6700_K19.so"),
                        ("FX30 kit L19 (ogfile2560_hs_s_fx30_v2)", HERE.parent / "helper_fx30/libJit_fx30_L19.so"),
                        ("FX30 kit N19", HERE.parent / "helper_fx30/libJit_fx30_N19.so"),
                        ("FX30 kit K19", HERE.parent / "helper_fx30/libJit_fx30_K19.so")):
        if path.is_file():
            r, t, a, m = mp("L19", av, lm0, libpath=path)
            ok(not r.bad and a == av and m == lm0 and not r.pwrites and not r.map_writes, f"{label} on a ZV-E10 II: nothing is written")
        else:
            print("NOTE  %s not built: skipped" % label)

    print("%d cases: " % len(cases) + ("ALL PASS" if not fail else "FAILED: %d" % len(fail)))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
