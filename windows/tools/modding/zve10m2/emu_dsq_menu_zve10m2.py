# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Sony's menu code of the ZV-E10 II 1.02 (zve10m2_102) over its own start-up containers in Unicorn: stage M1 (and the design check of M2) of
modding/ZVE10M2_PORT_DSQMENU.md (2026-11-30).

The A7C II's machine (build/emu_dsq_menu_c2.py: Machine, node_of, nodes_of; imported, not changed) pointed at this appFw.so: both segments
mapped, every RELATIVE relocation applied, menu_tables_static_init 0x162726c run, then the static initializer 0x16c6194 (the two hash
maps the model lock's per-key mutex cache lives in: 0xa77ad08 / 0xa77ad40). Stood in for besides the A7C II machine's .plt list:
std::_Hash_bytes (libstdc++'s 64-bit hash), and the thread calls (condition_variable, pthread mutex / cond) as no-ops; the model lock
itself (0x2b8284c / 0x2b82458) runs as Sony's code. The util_instance object (vtable 0x4eec698, 341 slots) runs with the product-index
global 0x50fd3b8 = 3 (PRODUCT_MODEL_NE's feature index: build/find_dsqmenu_zve10m2_host.py), so slot 151 gives column 3.

States:
  stock          Sony's code as it is
  planned        M1: the site list written straight into memory with stand-ins in a page of ours (availability 0, condition 1, traced
                 get / set / commit), to test the mapping before the block exists
  design:<name>  M2: the design's real sites, tree values, pointers and its real block (modding/designs/<name>.json, as CT6 level 37
                 applies them); set and commit traced; the commit stood in, except in one run where it is the block's own (its dlsym finds
                 nothing in the machine, so it reads no coprocessor line and returns 0: what is checked is that Sony's code calls it)
Probes, movie (3), stills (2) and playback (4): slot 2 (leaf of group 969), slot 50 (the leaf shown in the column: Brightness Setup 965
as the shown reference), slot 88 (the rows the item's page lists), slots 51 / 52 (row shown), slot 70 (row greyed: the rows' inhibit functions; slot 69 reported beside it), slot 7 (pick:
the value staged), slot 11 (Enter: the commit with the alias), and which fields of the block's row array Sony's code reads.

  C:\\Python313\\python.exe -B build/emu_dsq_menu_zve10m2.py                         writes evidence/zve10m2/dsqmenu_zve10m2_m1_menu_emu.json
  C:\\Python313\\python.exe -B build/emu_dsq_menu_zve10m2.py design:dsqmenu_zve10m2_v1   writes evidence/zve10m2/dsqmenu_zve10m2_v1_menu_emu.json
"""
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import emu_dsq_menu_c2 as C2  # noqa: E402
import locate_file  # noqa: E402

BUILD = "zve10m2_102"
INIT, INITS = 0x162726C, (0x16C6194,)
VT, PRODUCT_INDEX, PRODUCT, COLUMN = 0x4EEC698, 0x50FD3B8, 3, 3
SYSMODE = 0x268C6DC
OI, NOPT = 0x4656140, 5169
GROUP_CONTAINER = 0x938B860
HOST, HOST_GROUP, SHOWN_REF = 0x4F4F098, 969, 965
ALIASES = (2974, 2975, 2968, 2969, 2970, 2971, 2972, 2973, 2979)
DONOR_GROUP = {2968: 968, 2969: 968, 2970: 968, 2971: 968, 2972: 968, 2973: 968, 2979: 971}
SLOT = {"leaf_of_group": 2, "pick": 7, "enter": 11, "leaf_shown": 50, "row_shown_a": 51, "row_shown_b": 52, "grey_a": 69, "grey_b": 70,
        "page_list": 88, "column": 151}
NOOP = ("condition_variable", "pthread_mutex", "pthread_cond", "notify_all", "notify_one")
BLOCK, DATA = C2.BLOCK, C2.DATA
STUB = {"avail": 0x000, "cond": 0x010, "get": 0x020, "set": 0x030, "commit": 0x040}
CODE = {"avail": (0x52800000, 0xD65F03C0), "cond": (0x52800020, 0xD65F03C0), "get": (0x52800000, 0xD65F03C0),
        "set": (0x52800020, 0xD65F03C0), "commit": (0x52800020, 0xD65F03C0)}
ROWS_ARRAY = 0x400
ROW_READS = set()

# the A7C II machine, pointed at this build (its use() reads these keys)
_T = dict(C2.BUILDS["a7c2_201"])
_T.update(INIT=INIT, VTABLE=VT, PRODUCT_INDEX=PRODUCT_INDEX, PRODUCT=PRODUCT, COLUMN=COLUMN, LOCKS=(), NOTIFY=0, SYSMODE=SYSMODE, DLSYM=0x16106C0,
          GROUP_CONTAINER=GROUP_CONTAINER, EVENT_CONTAINER=0x938B920, OPTION_INDEX=OI, OPTIONS=NOPT)
C2.BUILDS[BUILD] = _T
C2.use(BUILD)
M64 = (1 << 64) - 1
MUL = (0xC6A4A793 << 32) + 0x5BD1E995


def hash_bytes(b, seed):
    """libstdc++'s 64-bit std::_Hash_bytes."""
    sm = lambda v: v ^ (v >> 47)
    h = (seed ^ (len(b) * MUL)) & M64
    n8 = len(b) & ~7
    for i in range(0, n8, 8):
        h = ((h ^ ((sm((struct.unpack_from("<Q", b, i)[0] * MUL) & M64) * MUL) & M64)) * MUL) & M64
    if len(b) & 7:
        d = 0
        for c in reversed(b[n8:]):
            d = ((d << 8) + c) & M64
        h = ((h ^ d) * MUL) & M64
    return sm((sm(h) * MUL) & M64)


_plt = C2.Machine.plt


def plt(self, u, addr, size, _):
    nm = self.names.get(addr, "") if (addr - self.pltr[0]) % 16 == 0 else ""
    if nm == "_ZSt11_Hash_bytesPKvmm":
        return self.ret(hash_bytes(bytes(u.mem_read(self.x(0), self.x(1))), self.x(2)))
    if nm and any(k in nm for k in NOOP):
        return self.ret(0)
    return _plt(self, u, addr, size, _)


C2.Machine.plt = plt
APP = locate_file.locate(BUILD, "appFw.so").read_bytes()


def put_plan(m):
    """M1's sites (the design's, with stand-ins), straight into memory."""
    rows = {a: m.q(OI + 16 * a + 8) for a in ALIASES}
    for k, (a, b) in CODE.items():
        m.uc.mem_write(BLOCK + STUB[k], struct.pack("<II", a, b))
    for i, a in enumerate(ALIASES):
        p = rows[a]
        if a in DONOR_GROUP:
            m.wq(p + 0x50, BLOCK + STUB["cond"])
        m.w32(p + 0x58, i), m.w32(p + 0x5C, 0x7A4)
        m.uc.mem_write(p + 0x1C + 2 * COLUMN, struct.pack("<H", 1))
        m.wq(p + 0x90, BLOCK + STUB["avail"])
    m.uc.mem_write(BLOCK + ROWS_ARRAY, b"".join(bytes(m.uc.mem_read(rows[a], 0xB0)) for a in ALIASES))
    for a, g in DONOR_GROUP.items():
        n = C2.node_of(m, GROUP_CONTAINER, a)
        assert n and m.r32(n + 0x24) == g, (a, g)
        m.uc.mem_write(n + 0x24, struct.pack("<i", HOST_GROUP))
    m.wq(HOST + 0x58, BLOCK + ROWS_ARRAY)
    for off, k in ((0x78, "get"), (0x80, "set"), (0x88, "commit"), (0xA8, "avail")):
        m.wq(HOST + off, BLOCK + STUB[k])
    m.w32(HOST, 0x21C60DF), m.w32(HOST + 0xC, 0x21C60E0)
    m.uc.mem_write(HOST + 0x2C + 2 * COLUMN, struct.pack("<H", 1))
    m.w32(HOST + 0x50, 9)
    return STUB


def put_design(m, design):
    """The design as CT6 level 37 applies it: tree values, the block (base 0, its data page), the pointers, the data-segment sites."""
    for tv in design["trees"]:
        ns = C2.nodes_of(m, int(tv["container"], 16), tv["key"])
        assert len(ns) == 1 and m.r32(ns[0] + 0x24) == tv["old"], tv
        m.uc.mem_write(ns[0] + 0x24, struct.pack("<i", tv["new"]))
    b = design["block"]
    img = bytearray(bytes.fromhex(b["image"]))
    struct.pack_into("<QQ", img, 8, 0, DATA)
    m.uc.mem_write(BLOCK, bytes(img))
    m.uc.mem_write(DATA, bytes(0x40))
    for p in design["pointers"]:
        va = int(p["va"], 16)
        assert m.q(va) == int(p["old_target"], 16), p
        m.wq(va, BLOCK + p["new"]["block"])
    for p in design["patches"]:
        va = int(p["va"], 16)
        assert bytes(m.uc.mem_read(va, len(bytes.fromhex(p["old"])))) == bytes.fromhex(p["old"]), p
        m.uc.mem_write(va, bytes.fromhex(p["new"]))
    return b["entries"]


def machine(state, mode, real_commit=False):
    m = C2.Machine(APP)
    m.call(INIT)
    for f in INITS:
        m.call(f)
    obj = m.brk
    m.brk += 0x400
    m.wq(obj, VT)
    m.w32(PRODUCT_INDEX, PRODUCT)
    m.w32(m.call(SYSMODE), mode)
    trace, ent, design = [], None, None
    if state == "planned":
        ent = put_plan(m)
    elif state.startswith("design:"):
        design = json.loads((ROOT / ("modding/designs/%s.json" % state[7:])).read_text(encoding="utf8"))
        ent = put_design(m, design)
        ra, rb = BLOCK + design["block"]["rows_off"], design["block"]["row_bytes"]

        def rd(u, access, addr, size, value, _):
            ROW_READS.add((addr - ra) % rb)
        m.uc.hook_add(UC_HOOK_MEM_READ, rd, begin=ra, end=ra + rb * len(design["aliases"]) - 1)
    if ent is not None:
        for k in ("set", "commit"):
            def hk(u, a, s, _, k=k):
                trace.append([k, m.x(0) & 0xFFFFFFFF])
                if k == "commit" and not real_commit:
                    m.ret(1)
            m.uc.hook_add(UC_HOOK_CODE, hk, begin=BLOCK + ent[k], end=BLOCK + ent[k])
    return m, obj, trace, design


def call(m, obj, slot, *a):
    return m.call(m.q(VT + 8 * SLOT[slot]), obj, *a)


def listed(m, obj, group):
    out = m.brk
    m.brk += 0x800
    n = call(m, obj, "page_list", group, out, 0x4B) & 0xFFFFFFFF
    return list(struct.unpack("<%di" % n, m.uc.mem_read(out, 4 * n))) if n else []


def run(state, mode):
    m, obj, trace, design = machine(state, mode)
    r = {"state": state, "system_mode": mode, "column": call(m, obj, "column") & 0xFF,
         "leaf_of_group_969": hex(call(m, obj, "leaf_of_group", HOST_GROUP)),
         "leaf_shown": {str(n): call(m, obj, "leaf_shown", n) & 0xFF for n in (HOST_GROUP, SHOWN_REF)},
         "listed": listed(m, obj, HOST_GROUP)}
    for k in ("row_shown_a", "row_shown_b", "grey_a", "grey_b"):
        r[k] = {str(a): call(m, obj, k, a) & 0xFF for a in ALIASES}
    if state != "stock":
        for k in ("pick", "enter"):
            res = {}
            for a in ALIASES:
                trace.clear()
                try:
                    call(m, obj, k, a)
                except RuntimeError as ex:
                    trace.append(["error", str(ex)[:120]])
                res[str(a)] = list(trace)
            r[k] = res
        r["title"], r["help"] = hex(m.r32(HOST)), hex(m.r32(HOST + 0xC))
    return r, design


def main():
    state = next((a for a in sys.argv[1:] if a.startswith("design:")), None)
    states = ["stock", "planned"] if state is None else ["stock", state]
    out, fails = {"generated_by": "build/emu_dsq_menu_zve10m2.py", "states": []}, []

    def ok(cond, what):
        (lambda: None)() if cond else fails.append(what)
        out.setdefault("checks", []).append({"check": what, "ok": bool(cond)})
    runs = {}
    for st in states:
        for mode in ((3, 2, 4) if st != "stock" else (3, 2)):
            r, design = run(st, mode)
            runs[(st, mode)] = r
            out["states"].append(r)
    for mode in (3, 2):
        s = runs[("stock", mode)]
        ok(s["column"] == COLUMN, "mode %d: the ZV-E10 II's menu column is 3 (slot 151 with PRODUCT_MODEL_NE's feature index 3)" % mode)
        ok(s["leaf_of_group_969"] == hex(HOST), "mode %d: group 969's leaf is Viewfinder Magnifi.'s (slot 2)" % mode)
        ok(s["leaf_shown"] == {"969": 0, "965": 1} and s["listed"] == [], "stock, mode %d: the host leaf hidden (slot 50), Brightness Setup shown; "
                                                                           "no row of the host listed (slot 88)" % mode)
        ok(all(v == 0 for v in s["row_shown_a"].values()), "stock, mode %d: none of the nine rows shown" % mode)
    st = states[1]
    for mode in (3, 2, 4):
        p = runs[(st, mode)]
        ok(p["leaf_shown"] == {"969": 1, "965": 1}, "%s, mode %d: the item is shown in its page (slot 50), as Brightness Setup" % (st, mode))
        ok(p["listed"] == list(ALIASES), "%s, mode %d: the page lists the nine choices in order (slot 88)" % (st, mode))
        ok((p["title"], p["help"]) == ("0x21c60df", "0x21c60e0"), "%s, mode %d: the item's title and help are De-Squeeze Display's" % (st, mode))
        ok(all(v == 1 for v in p["row_shown_a"].values()) and all(v == 1 for v in p["row_shown_b"].values()),
           "%s, mode %d: every row shown (slots 51, 52)" % (st, mode))
        if st.startswith("design:") and mode == 4:           # the block's availability greys the item outside the shooting modes
            ok(all(v == 1 for v in p["grey_b"].values()) and all(v == 0 for v in p["grey_a"].values()),
               "%s, playback: every row greyed by slot 70 (the rows' inhibit = the block's availability: 1 outside movie and stills); slot 69 0" % st)
            ok(all(p["pick"][str(a)] == [] and p["enter"][str(a)] == [] for a in ALIASES),
               "%s, playback: pick and Enter reach neither the block's set nor its commit" % st)
            continue
        ok(all(v == 0 for v in p["grey_a"].values()) and all(v == 0 for v in p["grey_b"].values()),
           "%s, mode %d: no row greyed (slots 69, 70)" % (st, mode))
        ok(all(p["pick"][str(a)] == [["set", i]] for i, a in enumerate(ALIASES)), "%s, mode %d: pick stages 0..8 in order (slot 7 -> set)" % (st, mode))
        ok(all(p["enter"][str(a)] == [["commit", a]] for a in ALIASES), "%s, mode %d: Enter commits each alias (slot 11 -> commit)" % (st, mode))
    if st.startswith("design:"):
        m, obj, trace, design = machine(st, 3, real_commit=True)
        trace.clear()
        call(m, obj, "enter", ALIASES[1])
        d = struct.unpack("<8I", m.uc.mem_read(DATA, 32))
        ok(trace == [["commit", ALIASES[1]]] and d[2] == 1 and d[6] == 0,
           "design, movie, Enter on 2:1 with the block's own commit: called once (data page commits 1, native 0); with no dmm_alloc in the machine "
           "it reads no coprocessor line")
        out["row_fields_read"] = sorted(hex(x) for x in ROW_READS)
        ok(set(ROW_READS) <= {0x0, 0x4, 0x58}, "Sony's code reads only +0x00, +0x04 and +0x58 of the block's row array (alias, text, value): %s"
           % out["row_fields_read"])
    name = "dsqmenu_zve10m2_m1_menu_emu.json" if st == "planned" else "%s_menu_emu.json" % st[7:]
    dst = ROOT / "evidence/zve10m2" / name
    dst.write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    for c in out["checks"]:
        print(("PASS  " if c["ok"] else "FAIL  ") + c["check"])
    if fails:
        raise SystemExit("%d check(s) failed" % len(fails))
    print("%d checks pass; %s written" % (len(out["checks"]), dst.relative_to(ROOT)))


if __name__ == "__main__":
    main()
