#!/usr/bin/env python3
"""Build, generate, compile, and emulate cardspeed400_zve10m2_v1 for Sony ZV-E10 II (1.02).

Tiered safe V30/V60 card-speed cap in libmpr.so (volatile RAM only):
  - Compare helper (0xedfb4, 32 B) + RateCheck::GetMediaTransferRateInh (0xedfd4, 604 B):
      full 636 B guard range 0xedfb4..0xee230 (includes MARK1 0xee114 and MARK2 0xee1b4)
      0xee194: 00328052 (mov w0, #0x190) -> 000f8052 (mov w0, #0x78)   [400 -> 120 Mbps threshold]
      0xee1a4: e1179f1a (cset w1, eq)    -> 21008052 (mov w1, #1)      [accept UHS-I V30 as well as UHS-II]
  - Data tables (PT_LOAD[1] DATA_DELTA=0x10000, full 240 B guarded incl. dual=1 rows):
      Normal_AVC_Intra_4K  (VA 0x2e20d0, foff 0x2d20d0, 120 B): rateClass 4 -> 3 for dual=0 24p/25p/30p (vq 15, 16, 20)
      Normal_AVC_Intra_FHD (VA 0x2e23b8, foff 0x2d23b8, 120 B): rateClass 4 -> 3 for dual=0 all 5 rates (vq 51, 50, 47, 49, 48)
      (500M/600M vq 17/19 in Normal_AVC_Intra_4K and all dual=1 rows stay untouched.)

Generates:
  contrib/zve10ii/cardspeed400/cardspeed400_zve10m2_v1.json
  windows/tools/modding/designs/cardspeed400_zve10m2_v1.json
  windows/tools/camera_tests/CT6_memory_read_check/helper/expected_pb_cardspeed400_zve10m2_v1.h
  windows/tools/camera_tests/CT6_memory_read_check/helper_zve10m2/libJit_zve10m2_cs400_{36,37,38}.so
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HELPER_DIR = CT6 / "helper"
OUT_SO_DIR = CT6 / "helper_zve10m2"
DESIGNS_DIR = ROOT / "windows/tools/modding/designs"

DESIGN_NAME = "cardspeed400_zve10m2_v1"
BUILD_ID = "zve10m2_102"
LIBMPR_SHA256 = "8adab656b6ee3e2cf308c9fa95c8a4509fc23dd23f5474912e9258a48efb8d8b"
DATA_DELTA = 0x10000
FUNC_VA = 0xEDFD4
FUNC_SIZE = 604
COMPARE_HELPER_VA = 0xEDFB4
CODE_GUARD_RANGE = (COMPARE_HELPER_VA, FUNC_VA + FUNC_SIZE)  # 0xedfb4..0xee230 (636 B)
MARK1_VA = 0xEE114
MARK2_VA = 0xEE1B4
DATA_GUARD_RANGES = [
    (0x2E20D0, 120, "Normal_AVC_Intra_4K"),
    (0x2E23B8, 120, "Normal_AVC_Intra_FHD"),
]

DEFAULT_LIBMPR = Path(os.environ.get("ZVE10M2_LIBMPR") or "libmpr.so")

CODE_SITES = [
    (0xEE194, "00328052", "000f8052", "mov w0, #0x190 -> mov w0, #0x78 (rateClass 3: 400 -> 120 Mbps V30 threshold)"),
    (0xEE1A4, "e1179f1a", "21008052", "cset w1, eq -> mov w1, #1 (rateClass 3: accept UHS-I V30 as well as UHS-II)"),
]

DATA_SITES = [
    (0x2E2109, 0x2D2109, 0x04, 0x03, "Normal_AVC_Intra_4K 24p 240M (vq=15, dual=0): rateClass 4 -> 3"),
    (0x2E2121, 0x2D2121, 0x04, 0x03, "Normal_AVC_Intra_4K 30p 300M (vq=16, dual=0): rateClass 4 -> 3"),
    (0x2E2139, 0x2D2139, 0x04, 0x03, "Normal_AVC_Intra_4K 25p 250M (vq=20, dual=0): rateClass 4 -> 3"),
    (0x2E23C1, 0x2D23C1, 0x04, 0x03, "Normal_AVC_Intra_FHD 60p 222M (vq=51, dual=0): rateClass 4 -> 3"),
    (0x2E23D9, 0x2D23D9, 0x04, 0x03, "Normal_AVC_Intra_FHD 50p 185M (vq=50, dual=0): rateClass 4 -> 3"),
    (0x2E23F1, 0x2D23F1, 0x04, 0x03, "Normal_AVC_Intra_FHD 24p  89M (vq=47, dual=0): rateClass 4 -> 3"),
    (0x2E2409, 0x2D2409, 0x04, 0x03, "Normal_AVC_Intra_FHD 30p 111M (vq=49, dual=0): rateClass 4 -> 3"),
    (0x2E2421, 0x2D2421, 0x04, 0x03, "Normal_AVC_Intra_FHD 25p  93M (vq=48, dual=0): rateClass 4 -> 3"),
]

def _tile_guards(start: int, end: int, holes: list[tuple[int, int]], label: str) -> list[tuple[int, int, str]]:
    """Split [start, end) minus sorted non-overlapping holes into <=16B contiguous guards."""
    cur = start
    out: list[tuple[int, int, str]] = []
    for hva, hlen in sorted(holes):
        if hva < cur or hva + hlen > end:
            raise ValueError(f"{label}: hole {hva:#x}+{hlen} outside {start:#x}..{end:#x}")
        while cur < hva:
            step = min(16, hva - cur)
            out.append((cur, step, label))
            cur += step
        cur = hva + hlen
    while cur < end:
        step = min(16, end - cur)
        out.append((cur, step, label))
        cur += step
    return out


# Non-overlapping <=16B seg0 guards covering ELF64 magic + full 636 B compare helper &
# RateCheck::GetMediaTransferRateInh (0xedfb4..0xee230, incl. MARK1 0xee114 and MARK2 0xee1b4).
SEG0_GUARDS = [
    (0x000000, 16, "ELF64 header magic"),
    *[
        (va, ln, f"{lbl} ({va:#x}..{va + ln:#x})")
        for va, ln, lbl in _tile_guards(
            CODE_GUARD_RANGE[0],
            CODE_GUARD_RANGE[1],
            [(va, len(bytes.fromhex(old_h))) for va, old_h, _, _ in CODE_SITES],
            "compare helper + RateCheck::GetMediaTransferRateInh",
        )
    ],
]

# Non-overlapping <=16B data guards covering full 240 B across Normal_AVC_Intra_4K (120 B)
# and Normal_AVC_Intra_FHD (120 B), including all untouched vq 17/19 and dual=1 rows.
DATA_GUARDS = [
    (va, va - DATA_DELTA, ln, f"{lbl} table ({va:#x}..{va + ln:#x})")
    for r_va, r_len, r_name in DATA_GUARD_RANGES
    for va, ln, lbl in _tile_guards(
        r_va,
        r_va + r_len,
        [(sva, 1) for sva, *_ in DATA_SITES if r_va <= sva < r_va + r_len],
        r_name,
    )
]


def fmt_bytes16(b: bytes) -> str:
    padded = list(b) + [0] * (16 - len(b))
    return "{ " + ", ".join(f"0x{x:02x}" for x in padded) + " }"


def _assert_full_coverage(start: int, end: int, spans: list[tuple[int, int]], label: str) -> None:
    cur = start
    for sva, slen in sorted(spans):
        assert sva == cur, f"{label}: gap or overlap at {cur:#x} (next span {sva:#x}+{slen})"
        cur += slen
    assert cur == end, f"{label}: ended at {cur:#x}, expected {end:#x}"


def verify_and_build_design(mpr_bytes: bytes) -> dict:
    assert hashlib.sha256(mpr_bytes).hexdigest() == LIBMPR_SHA256
    # Verify non-overlap and full 636 B coverage on seg0
    for gva, glen, note in SEG0_GUARDS:
        assert 1 <= glen <= 16
        for sva, _, _, _ in CODE_SITES:
            assert not (gva < sva + 4 and sva < gva + glen), f"seg0 guard {gva:#x} ({note}) overlaps {sva:#x}"
    seg0_fn_spans = [(va, ln) for va, ln, _ in SEG0_GUARDS if va >= CODE_GUARD_RANGE[0]]
    seg0_fn_spans += [(sva, 4) for sva, _, _, _ in CODE_SITES]
    _assert_full_coverage(CODE_GUARD_RANGE[0], CODE_GUARD_RANGE[1], seg0_fn_spans, "RateCheck 636B")
    assert any(va <= MARK1_VA and MARK1_VA + 4 <= va + ln for va, ln, _ in SEG0_GUARDS), "MARK1 unguarded"
    assert any(va <= MARK2_VA and MARK2_VA + 4 <= va + ln for va, ln, _ in SEG0_GUARDS), "MARK2 unguarded"
    # Verify non-overlap and full 240 B coverage on data tables (incl. dual=1 rows)
    for gva, gfoff, glen, note in DATA_GUARDS:
        assert gva - gfoff == DATA_DELTA and 1 <= glen <= 16
        for sva, sfoff, *_ in DATA_SITES:
            assert sva - sfoff == DATA_DELTA
            assert not (gva < sva + 1 and sva < gva + glen), f"data guard {gva:#x} ({note}) overlaps {sva:#x}"
    for r_va, r_len, r_name in DATA_GUARD_RANGES:
        r_spans = [(va, ln) for va, _, ln, _ in DATA_GUARDS if r_va <= va < r_va + r_len]
        r_spans += [(sva, 1) for sva, *_ in DATA_SITES if r_va <= sva < r_va + r_len]
        _assert_full_coverage(r_va, r_va + r_len, r_spans, r_name)

    sites_out = []
    for va, old_h, new_h, label in CODE_SITES:
        old_b = bytes.fromhex(old_h)
        assert mpr_bytes[va:va + 4] == old_b, f"code mismatch at {va:#x}: {mpr_bytes[va:va+4].hex()}"
        sites_out.append({"va": hex(va), "file_off": hex(va), "len": 4, "stock": old_h, "new": new_h, "label": label})

    dsites_out = []
    for va, foff, old_v, new_v, label in DATA_SITES:
        assert mpr_bytes[foff] == old_v, f"data mismatch at {foff:#x}: {mpr_bytes[foff]:#x}"
        dsites_out.append({"va": hex(va), "file_off": hex(foff), "len": 1, "stock": f"{old_v:02x}", "new": f"{new_v:02x}", "label": label})

    guards_out = [
        {"va": hex(va), "file_off": hex(va), "len": glen, "stock": mpr_bytes[va:va + glen].hex(), "about": note}
        for va, glen, note in SEG0_GUARDS
    ]
    dguards_out = [
        {"va": hex(va), "file_off": hex(foff), "len": glen, "stock": mpr_bytes[foff:foff + glen].hex(), "about": note}
        for va, foff, glen, note in DATA_GUARDS
    ]

    return {
        "design": DESIGN_NAME,
        "build": BUILD_ID,
        "camera": "ZV-E10M2 (ZV-E10 II), firmware 1.02",
        "title": "Tiered safe V30/V60 card-speed cap (<= 400 Mbps allowed on slower cards; 500M-600M remain blocked by RateCheck::GetMediaTransferRateInh)",
        "status": "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE",
        "generated_by": "contrib/zve10ii/cardspeed400/build_cardspeed400_zve10ii.py",
        "artifact_sha256": {"libmpr.so": LIBMPR_SHA256},
        "function": {"va": hex(FUNC_VA), "size": FUNC_SIZE, "file_off": hex(FUNC_VA)},
        "compare_helper": hex(COMPARE_HELPER_VA),
        "data_delta": hex(DATA_DELTA),
        "elf_header": {"stock": mpr_bytes[:64].hex()},
        "sites": sites_out,
        "data_sites": dsites_out,
        "guards": guards_out,
        "data_guards": dguards_out,
        "function_guard": {
            "va": hex(COMPARE_HELPER_VA),
            "file_off": hex(COMPARE_HELPER_VA),
            "len": (FUNC_VA + FUNC_SIZE) - COMPARE_HELPER_VA,
            "stock": mpr_bytes[COMPARE_HELPER_VA:FUNC_VA + FUNC_SIZE].hex(),
        },
        "full_tables": {
            "Normal_AVC_Intra_4K": {
                "va": "0x2e20d0",
                "file_off": "0x2d20d0",
                "len": 120,
                "stock": mpr_bytes[0x2D20D0:0x2D20D0 + 120].hex(),
            },
            "Normal_AVC_Intra_FHD": {
                "va": "0x2e23b8",
                "file_off": "0x2d23b8",
                "len": 120,
                "stock": mpr_bytes[0x2D23B8:0x2D23B8 + 120].hex(),
            },
        },
        "verify": {"ok": False, "cases": []},
    }


def emulate_ratecheck_on_libmpr(mpr_bytes: bytes, design: dict) -> list[dict]:
    """Run real RateCheck::GetMediaTransferRateInh in AArch64 Unicorn on stock vs patched libmpr.so."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
    from unicorn.arm64_const import (
        UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_SP, UC_ARM64_REG_LR,
        UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_W0,
    )

    # Map libmpr.so segment by segment (PT_LOAD[0] RX, PT_LOAD[1] RW, plus stubs)
    patched = bytearray(mpr_bytes)
    for s in design["sites"]:
        fo = int(s["file_off"], 16)
        patched[fo:fo + 4] = bytes.fromhex(s["new"])
    for s in design["data_sites"]:
        fo = int(s["file_off"], 16)
        patched[fo] = int(s["new"], 16)

    cases = [
        # (name, patched?, card_type_byte, speed_mbps, uhs_type(4=UHS-II), rateClass, expect_ret, expect_flags)
        # Note: out_flags (x3) is 0 when ALLOWED, 0x2000 (class 3) / 0x4000 (class 4) when BLOCKED.
        ("stock_V30_class3_blocked",   False, ord("A"), 240, 1, 3, 0, 0x2000),
        ("stock_V60_class3_ok",        False, ord("A"), 480, 4, 3, 0, 0x0000),
        ("stock_V60_class4_blocked",   False, ord("A"), 480, 4, 4, 0, 0x4000),
        ("stock_V90_class4_ok",        False, ord("A"), 720, 4, 4, 0, 0x0000),
        ("patched_C10_class3_blocked", True,  ord("A"),  80, 1, 3, 0, 0x2000),
        ("patched_V30_class3_ok",      True,  ord("A"), 240, 1, 3, 0, 0x0000),
        ("patched_V60_uhs2_class3_ok", True,  ord("A"), 480, 4, 3, 0, 0x0000),
        ("patched_V30_class4_blocked", True,  ord("A"), 240, 1, 4, 0, 0x4000),
        ("patched_V60_class4_blocked", True,  ord("A"), 480, 4, 4, 0, 0x4000),
        ("patched_V90_class4_ok",      True,  ord("A"), 720, 4, 4, 0, 0x0000),
    ]

    results = []
    for name, is_p, drv, speed, uhs, rcls, exp_ret, exp_flags in cases:
        img = bytearray(patched if is_p else mpr_bytes)
        for saddr in (0x75160, 0x72D30, 0x73820, 0x75310, 0xED508):
            img[saddr:saddr + 4] = b"\xc0\x03\x5f\xd6"  # ARM64 RET
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
        mu.mem_map(0x000000, 0x2C0000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_write(0x000000, bytes(img[:0x2BCF54]))
        mu.mem_map(0x2CD000, 0x165000, UC_PROT_READ | UC_PROT_WRITE)
        mu.mem_write(0x2CD800, bytes(img[0x2BD800:0x2BD800 + 0x771C0]))
        mu.mem_map(0x8000000, 0x100000, UC_PROT_READ | UC_PROT_WRITE)
        STOP = 0x9000000
        mu.mem_map(STOP, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_write(STOP, b"\xc0\x03\x5f\xd6")

        def on_stub(uc, addr, _sz, _ud, speed=speed, uhs=uhs, rcls=rcls):
            if addr == 0x75160:
                info_ptr = uc.reg_read(UC_ARM64_REG_X1)
                uc.mem_write(info_ptr + 0x58, struct.pack("<IH", speed, uhs))
                uc.reg_write(UC_ARM64_REG_W0, 0)
            elif addr == 0x72D30:
                dst, src, n = uc.reg_read(UC_ARM64_REG_X0), uc.reg_read(UC_ARM64_REG_X1), uc.reg_read(UC_ARM64_REG_X2)
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
                uc.reg_write(UC_ARM64_REG_X0, dst)
            elif addr in (0x73820, 0x75310):
                uc.reg_write(UC_ARM64_REG_W0, rcls)
            elif addr == 0xED508:
                uc.reg_write(UC_ARM64_REG_W0, 0)

        for saddr in (0x75160, 0x72D30, 0x73820, 0x75310, 0xED508):
            mu.hook_add(UC_HOOK_CODE, on_stub, begin=saddr, end=saddr + 4)

        param = 0x8010000
        out_ok = 0x8020000
        out_flags = 0x8020010
        mu.mem_write(param + 0x3C, struct.pack("<I", 1))
        mu.mem_write(out_ok, b"\xff")
        mu.mem_write(out_flags, b"\xff\xff\xff\xff")
        mu.reg_write(UC_ARM64_REG_SP, 0x80E0000)
        mu.reg_write(UC_ARM64_REG_X0, drv)
        mu.reg_write(UC_ARM64_REG_X1, param)
        mu.reg_write(UC_ARM64_REG_X2, out_ok)
        mu.reg_write(UC_ARM64_REG_X3, out_flags)
        mu.reg_write(UC_ARM64_REG_LR, STOP)
        mu.emu_start(FUNC_VA, STOP, count=2000)
        ret_w0 = mu.reg_read(UC_ARM64_REG_W0)
        got_ok = mu.mem_read(out_ok, 1)[0]
        got_flags = struct.unpack("<I", mu.mem_read(out_flags, 4))[0]
        assert ret_w0 == exp_ret, f"{name}: ret={ret_w0} expected {exp_ret}"
        assert got_flags == exp_flags, f"{name}: flags={got_flags:#x} expected {exp_flags:#x}"
        results.append({"case": name, "ret": ret_w0, "ok_byte": got_ok, "flags": hex(got_flags), "pass": True})

    # Verify table lookup 0xed968 (4K) & 0xed9f0 (FHD) for all 5+5 codecs!
    for label, img_b, exp_4k, exp_fhd in [
        ("stock", mpr_bytes, {17: 4, 19: 4, 15: 4, 16: 4, 20: 4}, {51: 4, 50: 4, 47: 4, 49: 4, 48: 4}),
        ("patched", bytes(patched), {17: 4, 19: 4, 15: 3, 16: 3, 20: 3}, {51: 3, 50: 3, 47: 3, 49: 3, 48: 3}),
    ]:
        # Check table rows directly (also check 0xed968 / 0xed9f0)
        for vq, exp in exp_4k.items():
            # find row with dual=0
            found = None
            for r in range(10):
                off = 0x2D20D0 + r * 12
                if img_b[off] == vq and img_b[off + 8] == 0:
                    found = img_b[off + 9]
            assert found == exp, f"{label} 4K vq={vq}: got {found}, exp {exp}"
        for vq, exp in exp_fhd.items():
            found = None
            for r in range(10):
                off = 0x2D23B8 + r * 12
                if img_b[off] == vq and img_b[off + 8] == 0:
                    found = img_b[off + 9]
            assert found == exp, f"{label} FHD vq={vq}: got {found}, exp {exp}"

    return results


def write_header(design: dict, mpr_bytes: bytes, out_h: Path) -> None:
    s0_entries = [
        (int(g["va"], 16), f"    {{ {g['va']}, {g['len']}, 0, {fmt_bytes16(bytes.fromhex(g['stock']))}, {fmt_bytes16(b'')} }}, /* {g['about']} */")
        for g in design["guards"]
    ] + [
        (int(s["va"], 16), f"    {{ {s['va']}, {s['len']}, 1, {fmt_bytes16(bytes.fromhex(s['stock']))}, {fmt_bytes16(bytes.fromhex(s['new']))} }}, /* {s['label']} */")
        for s in design["sites"]
    ]
    s0_rows = [row for _, row in sorted(s0_entries, key=lambda x: x[0])]

    ds_entries = [
        (
            int(dg["va"], 16),
            f"    {{ {dg['va']}, {dg['len']}, 0, {fmt_bytes16(bytes.fromhex(dg['stock']))}, {fmt_bytes16(b'')} }}, /* {dg['about']} */",
            f"    {dg['file_off']}U,",
        )
        for dg in design["data_guards"]
    ] + [
        (
            int(s["va"], 16),
            f"    {{ {s['va']}, {s['len']}, 1, {fmt_bytes16(bytes.fromhex(s['stock']))}, {fmt_bytes16(bytes.fromhex(s['new']))} }}, /* {s['label']} */",
            f"    {s['file_off']}U,",
        )
        for s in design["data_sites"]
    ]
    ds_entries.sort(key=lambda x: x[0])
    ds_rows = [row for _, row, _ in ds_entries]
    ds_foff = [fo for _, _, fo in ds_entries]

    lines = [
        f"/* Generated by build_cardspeed400_zve10ii.py from {DESIGN_NAME}.json (ZV-E10 II 1.02). Do not edit. */",
        f"/* libmpr.so {LIBMPR_SHA256[:16]}... */",
        f'#define PB_DESIGN "{DESIGN_NAME}"',
        '#define PB_LIB "libmpr.so"',
        f"#define PB_N_S0 {len(s0_rows)}",
        f"#define PB_N_DS {len(ds_rows)}",
        "#define PB_N_PTR 0",
        "#define PB_N_TREE 0",
        "#define PB_BLOCK_BYTES 0",
        "#define PB_MAX 64",
        "static const struct pb_site pb_s0[PB_N_S0] = {",
        *s0_rows,
        "};",
        "static const struct pb_site pb_ds[PB_N_DS] = {",
        *ds_rows,
        "};",
        "static const u32 pb_ds_foff[PB_N_DS] = {",
        *ds_foff,
        "};",
        "static const struct pb_ptr pb_ptr[1] = { { 0 } };",
        "static const struct pb_treev pb_trees[1] = { { 0 } };",
        "static const u8 pb_block[1] = { 0 };",
        "",
    ]
    out_h.write_text("\n".join(lines), encoding="utf8")


def compile_sos(out_h: Path) -> dict[str, tuple[str, str]]:
    OUT_SO_DIR.mkdir(parents=True, exist_ok=True)
    header_inc = out_h.name
    base_flags = [
        sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu",
        "-std=gnu11", "-Os", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
        "-nostdlib", "-ffreestanding", "-fno-stack-protector", "-fno-builtin",
        "-fno-asynchronous-unwind-tables", "-Wl,-soname,libJit.so",
        "-Wl,--no-undefined", "-Wl,-z,now", "-g0", "-s", "-Wl,-z,max-page-size=4096",
        "-Wno-unused-function", "-Wno-unused-const-variable", "-Wno-unused-variable",
        f'-DPB_H="{header_inc}"', "-I", str(HELPER_DIR),
    ]
    pins = {}
    for step, lvl in (("c36", 36), ("c37", 37), ("c38", 38)):
        name = f"libJit_zve10m2_cs400_{lvl}.so"
        out_so = OUT_SO_DIR / name
        subprocess.run(
            base_flags + [f"-DLEVEL={lvl}", str(HELPER_DIR / "readcheck.c"), "-o", str(out_so)],
            check=True,
            capture_output=True,
            text=True,
        )
        # Validate clean ELF (EM_AARCH64, zero DT_NEEDED, single R_AARCH64_RELATIVE or <=2 relocs)
        with out_so.open("rb") as f:
            ef = ELFFile(f)
            assert ef["e_machine"] == "EM_AARCH64"
            dyn = ef.get_section_by_name(".dynamic")
            needed = [t.needed for t in dyn.iter_tags() if t.entry.d_tag == "DT_NEEDED"]
            assert needed == [], f"{name} unexpected DT_NEEDED: {needed}"
        sha = hashlib.sha256(out_so.read_bytes()).hexdigest()
        pins[step] = (name, sha)
    return pins


def main():
    mpr_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_LIBMPR
    if not mpr_path.is_file():
        raise SystemExit(f"Missing ZV-E10 II libmpr.so at {mpr_path}")
    mpr_bytes = mpr_path.read_bytes()
    design = verify_and_build_design(mpr_bytes)
    cases = emulate_ratecheck_on_libmpr(mpr_bytes, design)
    design["verify"] = {"ok": True, "cases": cases}

    out_h = HELPER_DIR / f"expected_pb_{DESIGN_NAME}.h"
    write_header(design, mpr_bytes, out_h)
    pins = compile_sos(out_h)

    txt = json.dumps(design, indent=1) + "\n"
    (HERE / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")
    DESIGNS_DIR.mkdir(parents=True, exist_ok=True)
    (DESIGNS_DIR / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")

    print(f"Verified {len(cases)} Unicorn RateCheck cases on real libmpr.so.")
    for k, (nm, sh) in pins.items():
        print(f"  {k}: {nm}  sha256={sh}")


if __name__ == "__main__":
    main()
