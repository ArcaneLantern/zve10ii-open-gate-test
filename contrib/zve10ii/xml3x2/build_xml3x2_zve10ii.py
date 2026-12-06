#!/usr/bin/env python3
"""Build, generate, compile, and emulate xml3x2_zve10m2_v1 for Sony ZV-E10 II (1.02).

Scoped NRT XML 3:2 metadata (AspectRatio/ImageSize) + Long-GOP AVC level fix in libmpr.so:
  - 84-byte AArch64 cave at 0x67128..0x6717c (within 4 whole 24-byte R_AARCH64_ABS64 records
    in .rela.dyn 0x67128..0x67188), hooked by one branch at 0x22d938 inside NrtMetaWrapper::Init:
      - Activates ONLY when [x20, #0x5c..0x5e] == 3840x2160 AND live g_videoParamComb[0] (0x2a7f84)
        has height > 2160 (e.g. 3840x2560 from ogfile2560_hs_s or 5760x3840 from ogfile57r300m1).
      - Updates VideoLayout.pixel & numOfVerticalLine to live (w, h) and clears b_aspectValid = 0.
      - Leaves 1280x720, 1920x1080, 4096x2160, and stock 3840x2160 untouched.
  - SITE_LVL_AVC at 0x1fd250 (`20040054` b.eq -> `22040054` b.hs): Long-GOP AVC level >= 5.1 for h > 2160.

Generates:
  contrib/zve10ii/xml3x2/xml3x2_zve10m2_v1.json
  windows/tools/modding/designs/xml3x2_zve10m2_v1.json
  windows/tools/camera_tests/CT6_memory_read_check/helper/expected_mp_xml3x2_zve10m2_v1.h
  windows/tools/camera_tests/CT6_memory_read_check/helper_zve10m2/libJit_zve10m2_xml{19,20}.so
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from elftools.elf.elffile import ELFFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HELPER_DIR = CT6 / "helper"
OUT_SO_DIR = CT6 / "helper_zve10m2"
DESIGNS_DIR = ROOT / "windows/tools/modding/designs"

DESIGN_NAME = "xml3x2_zve10m2_v1"
BUILD_ID = "zve10m2_102"
LIBMPR_SHA256 = "8adab656b6ee3e2cf308c9fa95c8a4509fc23dd23f5474912e9258a48efb8d8b"
AVCAM_SHA256 = "e5c82df3a5f4e43fd6f60b958589967bfada9fc7ab57e6a46f7fa9763cb6c766"
AVCAM_PHYS = 0x401000000

CAVE = 0x67128
CAVE_RECS = 4
CAVE_WINDOW = CAVE_RECS * 24  # 96 bytes (0x67128..0x67188); cave is 84 bytes (0x67128..0x6717c)
HOOK_NRT = 0x22D938
HOOK_NRT_RET = 0x22D950
SITE_LVL_AVC = 0x1FD250
COMB_ROW0 = 0x2A7F84

FW_BASE = Path(os.environ.get("ZVE10M2_FW_DEV") or "__missing_ZVE10M2_FW_DEV__")
DEFAULT_LIBMPR = Path(os.environ.get("ZVE10M2_LIBMPR", str(FW_BASE / "nflasha15_unpacked/lib/libmpr.so")))
DEFAULT_AVCAM = Path(os.environ.get("ZVE10M2_AVCAM", str(FW_BASE / "nflasha3_unpacked/av-cam.bin")))


def hx(b: bytes) -> str:
    return ", ".join(f"0x{x:02x}" for x in b)


def enc_b(pc: int, target: int) -> bytes:
    delta = target - pc
    assert delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27)
    return struct.pack("<I", 0x14000000 | ((delta >> 2) & 0x03FFFFFF))


def enc_bcond(pc: int, target: int, cond: int) -> bytes:
    delta = target - pc
    assert delta % 4 == 0 and -(1 << 20) <= delta < (1 << 20)
    return struct.pack("<I", 0x54000000 | (((delta >> 2) & 0x7FFFF) << 5) | (cond & 0xF))


def enc_adrp(pc: int, page: int, rd: int) -> bytes:
    assert (page & 0xFFF) == 0
    diff = (page - (pc & ~0xFFF)) >> 12
    assert -(1 << 20) <= diff < (1 << 20)
    return struct.pack("<I", 0x90000000 | ((diff & 3) << 29) | (((diff >> 2) & 0x7FFFF) << 5) | (rd & 0x1F))


def build_cave(cave_va: int = CAVE) -> tuple[bytes, bytes]:
    done = cave_va + 16 * 4
    insns = [
        bytes.fromhex("80be4079"),                                # ldrh w0, [x20, #0x5e]
        struct.pack("<I", 0x52800029),                            # mov w9, #1
        struct.pack("<I", 0x7121C01F),                            # cmp w0, #0x870 (2160)
        enc_bcond(cave_va + 0x0C, done, 1),                       # b.ne done
        struct.pack("<I", 0x7940BA88),                            # ldrh w8, [x20, #0x5c]
        struct.pack("<I", 0x713C011F),                            # cmp w8, #0xf00 (3840)
        enc_bcond(cave_va + 0x18, done, 1),                       # b.ne done
        enc_adrp(cave_va + 0x1C, COMB_ROW0 & ~0xFFF, 10),         # adrp x10, #0x2a7000
        struct.pack("<I", 0xB9400000 | (((COMB_ROW0 & 0xFFF) // 4) << 10) | (10 << 5) | 8),  # ldr w8, [x10, #0xf84]
        struct.pack("<I", 0x53107D0A),                            # lsr w10, w8, #16 (live_h)
        struct.pack("<I", 0x7121C15F),                            # cmp w10, #0x870 (2160)
        enc_bcond(cave_va + 0x2C, done, 9),                       # b.ls done
        struct.pack("<I", 0x53003D08),                            # uxth w8, w8 (live_w)
        struct.pack("<I", 0xB90073A8),                            # str w8, [x29, #0x70]
        struct.pack("<I", 0x2A0A03E0),                            # mov w0, w10
        struct.pack("<I", 0x52800009),                            # mov w9, #0 (b_aspectValid = 0)
        # done:
        bytes.fromhex("bf030239"),                                # strb wzr, [x29, #0x80]
        bytes.fromhex("a07700b9"),                                # str w0, [x29, #0x74]
        bytes.fromhex("bfa30239"),                                # strb wzr, [x29, #0xa8]
        struct.pack("<I", 0x3901E3A9),                            # strb w9, [x29, #0x78]
        enc_b(cave_va + 0x50, HOOK_NRT_RET),                      # b 0x22d950
    ]
    cave = b"".join(insns)
    assert len(cave) == 84 and len(cave) <= CAVE_WINDOW
    hook = enc_b(HOOK_NRT, cave_va)
    return cave, hook


def verify_and_build_design(mpr_bytes: bytes, av_bytes: bytes) -> dict:
    assert hashlib.sha256(mpr_bytes).hexdigest() == LIBMPR_SHA256
    assert hashlib.sha256(av_bytes).hexdigest() == AVCAM_SHA256

    cave, hook_nrt = build_cave(CAVE)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    replayed = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(mpr_bytes[HOOK_NRT:HOOK_NRT_RET], HOOK_NRT)]
    assert replayed == [
        "ldrh w0, [x20, #0x5e]",
        "strb wzr, [x29, #0x80]",
        "str w0, [x29, #0x74]",
        "mov w0, #1",
        "strb wzr, [x29, #0xa8]",
        "strb w0, [x29, #0x78]",
    ], replayed

    # Verify R_AARCH64_ABS64 records in .rela.dyn
    for k in range(CAVE_RECS):
        off, info, add = struct.unpack_from("<QQq", mpr_bytes, CAVE + 24 * k)
        assert (info & 0xFFFFFFFF) == 0x101 and add == 0, f"not ABS64 at rec {k}"

    assert mpr_bytes[SITE_LVL_AVC:SITE_LVL_AVC + 4] == bytes.fromhex("20040054")
    assert mpr_bytes[HOOK_NRT:HOOK_NRT + 4] == bytes.fromhex("80be4079")

    av_guards = [
        {"va": "0x0", "len": 16, "kind": 0, "stock": av_bytes[:16].hex(), "about": "av-cam.bin header guard (read-only)"},
    ]
    lm_guards = [
        {"va": "0x0",                   "len": 16, "kind": 0, "stock": mpr_bytes[0:16].hex(),                                "about": "ELF64 header magic"},
        {"va": hex(CAVE - 16),          "len": 16, "kind": 0, "stock": mpr_bytes[CAVE - 16:CAVE].hex(),                      "about": "pre-cave .rela.dyn guard"},
        {"va": hex(CAVE + CAVE_WINDOW), "len": 16, "kind": 0, "stock": mpr_bytes[CAVE + CAVE_WINDOW:CAVE + CAVE_WINDOW + 16].hex(), "about": "post-cave .rela.dyn guard"},
        {"va": hex(SITE_LVL_AVC - 16),  "len": 16, "kind": 0, "stock": mpr_bytes[SITE_LVL_AVC - 16:SITE_LVL_AVC].hex(),      "about": "L2-lvl-avc pre-site guard"},
        {"va": hex(SITE_LVL_AVC + 4),   "len": 16, "kind": 0, "stock": mpr_bytes[SITE_LVL_AVC + 4:SITE_LVL_AVC + 20].hex(),  "about": "L2-lvl-avc post-site guard"},
        {"va": hex(HOOK_NRT - 16),      "len": 16, "kind": 0, "stock": mpr_bytes[HOOK_NRT - 16:HOOK_NRT].hex(),              "about": "NrtMetaWrapper::Init pre-hook guard"},
        {"va": hex(HOOK_NRT + 4),       "len": 16, "kind": 0, "stock": mpr_bytes[HOOK_NRT + 4:HOOK_NRT + 20].hex(),          "about": "NrtMetaWrapper::Init replayed body post-hook guard"},
    ]

    # Exact APPLY order (putback level 20 reverses via #define MP_LM_ORDERED 1)
    patches = []
    for o in range(0, len(cave), 16):
        n = min(16, len(cave) - o)
        patches.append({
            "kind": "X-cave",
            "va": hex(CAVE + o),
            "file_off": hex(CAVE + o),
            "len": n,
            "stock": mpr_bytes[CAVE + o:CAVE + o + n].hex(),
            "new": cave[o:o + n].hex(),
            "note": f"scoped NRT XML cave chunk +{o} (.rela.dyn)",
        })
    patches.append({
        "kind": "L2-lvl-avc",
        "va": hex(SITE_LVL_AVC),
        "file_off": hex(SITE_LVL_AVC),
        "len": 4,
        "stock": "20040054",
        "new": "22040054",
        "note": "Long-GOP AVC level b.eq -> b.hs (height >= 2160)",
    })
    patches.append({
        "kind": "X-hook",
        "va": hex(HOOK_NRT),
        "file_off": hex(HOOK_NRT),
        "len": 4,
        "stock": mpr_bytes[HOOK_NRT:HOOK_NRT + 4].hex(),
        "new": hook_nrt.hex(),
        "note": f"NrtMetaWrapper::Init hook -> cave {CAVE:#x} (COMMIT LAST)",
    })

    for g in lm_guards:
        ga, gl = int(g["va"], 16), g["len"]
        for p in patches:
            pa, pl = int(p["va"], 16), p["len"]
            assert not (ga < pa + pl and pa < ga + gl), f"guard {ga:#x} overlaps site {pa:#x}"

    return {
        "design": DESIGN_NAME,
        "build": BUILD_ID,
        "camera": "ZV-E10M2 (ZV-E10 II), firmware 1.02",
        "title": "Scoped 3:2 NRT XML sidecar (AspectRatio/ImageSize) + Long-GOP AVC level fix",
        "status": "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE",
        "generated_by": "contrib/zve10ii/xml3x2/build_xml3x2_zve10ii.py",
        "artifact_sha256": {"libmpr.so": LIBMPR_SHA256, "av-cam.bin": AVCAM_SHA256},
        "cave": {"va": hex(CAVE), "size": len(cave), "window_bytes": CAVE_WINDOW, "rela_records": CAVE_RECS},
        "hook_nrt": {"va": hex(HOOK_NRT), "resume_va": hex(HOOK_NRT_RET)},
        "site_lvl_avc": {"va": hex(SITE_LVL_AVC)},
        "comb_row0": {"va": hex(COMB_ROW0)},
        "av_guards": av_guards,
        "lm_guards": lm_guards,
        "patches": patches,
        "windows": {
            "nrt": {"va": "0x22d920", "bytes": mpr_bytes[0x22D920:0x22D960].hex()},
            "avc_lvl": {"va": "0x1fd214", "bytes": mpr_bytes[0x1FD214:0x1FD320].hex()},
        },
        "verify": {"ok": False, "cases": []},
    }


def emulate_xml3x2_on_libmpr(mpr_bytes: bytes, design: dict) -> list[dict]:
    """Execute NrtMetaWrapper::Init hook + cave and AVC level check directly in AArch64 Unicorn."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
    from unicorn.arm64_const import (
        UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1,
        UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X22, UC_ARM64_REG_X29, UC_ARM64_REG_LR, UC_ARM64_REG_W0,
    )

    cave, hook_nrt = build_cave(CAVE)
    patched = bytearray(mpr_bytes)
    for p in design["patches"]:
        fo = int(p["file_off"], 16)
        patched[fo:fo + p["len"]] = bytes.fromhex(p["new"])

    # 1. NrtMetaWrapper::Init layout cases
    nrt_cases = [
        # (name, patched?, x20_w, x20_h, comb0_w, comb0_h, exp_w, exp_h, exp_asp_valid)
        ("stock_3840x2160",          False, 3840, 2160, 3840, 2560, 3840, 2160, 1),
        ("patched_3840x2560_og",     True,  3840, 2160, 3840, 2560, 3840, 2560, 0),
        ("patched_5760x3840_og57",   True,  3840, 2160, 5760, 3840, 5760, 3840, 0),
        ("patched_stock_4k_untouched", True, 3840, 2160, 3840, 2160, 3840, 2160, 1),
        ("patched_1920x1080_untouched", True, 1920, 1080, 3840, 2560, 1920, 1080, 1),
        ("patched_4096x2160_untouched", True, 4096, 2160, 3840, 2560, 4096, 2160, 1),
    ]
    results = []
    for name, is_p, x20w, x20h, combw, combh, exp_w, exp_h, exp_av in nrt_cases:
        img = bytearray(patched if is_p else mpr_bytes)
        struct.pack_into("<I", img, COMB_ROW0, (combh << 16) | combw)
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
        mu.mem_map(0x000000, 0x2C0000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_write(0x000000, bytes(img[:0x2BCF54]))
        mu.mem_map(0x8000000, 0x100000, UC_PROT_READ | UC_PROT_WRITE)

        x20 = 0x8010000
        x21 = 0x8011000
        x22 = 0x8012000
        x29 = 0x8020000
        mu.mem_write(x20 + 0x5C, struct.pack("<HH", x20w, x20h))
        mu.mem_write(x20 + 0x48, struct.pack("<I", 123))
        mu.mem_write(x22 + 8, struct.pack("<Q", 0x8013000))
        mu.reg_write(UC_ARM64_REG_X20, x20)
        mu.reg_write(UC_ARM64_REG_X21, x21)
        mu.reg_write(UC_ARM64_REG_X22, x22)
        mu.reg_write(UC_ARM64_REG_X29, x29)
        mu.reg_write(UC_ARM64_REG_SP, x29)
        # Run from 0x22d928 (ldrh w0, [x20,#0x5c]) through 0x22d95c
        mu.emu_start(0x22D928, 0x22D95C, count=100)
        got_w = struct.unpack("<I", mu.mem_read(x29 + 0x70, 4))[0]
        got_h = struct.unpack("<I", mu.mem_read(x29 + 0x74, 4))[0]
        got_av = mu.mem_read(x29 + 0x78, 1)[0]
        assert (got_w, got_h, got_av) == (exp_w, exp_h, exp_av), f"{name}: got {(got_w, got_h, got_av)}, exp {(exp_w, exp_h, exp_av)}"
        results.append({"case": name, "w": got_w, "h": got_h, "aspectValid": got_av, "pass": True})

    # 2. Long-GOP AVC level function at 0x1fd214 ([x1,#0xc]="avc1", [x1,#0x34]=0 Long-GOP, [x1,#0x28]=height, [x1,#0x20]=rate)
    for name, is_p, h, rate, exp_lvl in [
        ("avc_lvl_stock_2560",   False, 2560, 0x3BF0A6, 0x28),
        ("avc_lvl_patched_2560", True,  2560, 0x3BF0A6, 0x34),
        ("avc_lvl_patched_3840", True,  3840, 0x3BF0A6, 0x34),
        ("avc_lvl_patched_1080", True,  1080, 0x1E8480, 0x28),
    ]:
        img = bytes(patched if is_p else mpr_bytes)
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
        mu.mem_map(0x1F0000, 0x20000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_write(0x1F0000, img[0x1F0000:0x210000])
        mu.mem_map(0x8000000, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
        STOP = 0x9000000
        mu.mem_map(STOP, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_write(STOP, b"\xc0\x03\x5f\xd6")
        x1 = 0x8001000
        mu.mem_write(x1 + 0x0C, b"1cva")  # "avc1" LE = 0x61766331
        mu.mem_write(x1 + 0x20, struct.pack("<I", rate))
        mu.mem_write(x1 + 0x28, struct.pack("<H", h))
        mu.mem_write(x1 + 0x34, struct.pack("<I", 0))
        mu.reg_write(UC_ARM64_REG_X1, x1)
        mu.reg_write(UC_ARM64_REG_SP, 0x800E000)
        mu.reg_write(UC_ARM64_REG_LR, STOP)
        mu.emu_start(0x1FD214, STOP, count=200)
        got_lvl = mu.reg_read(UC_ARM64_REG_W0)
        assert got_lvl == exp_lvl, f"{name}: got {got_lvl:#x}, exp {exp_lvl:#x}"
        results.append({"case": name, "level": hex(got_lvl), "pass": True})

    return results


def write_header(design: dict, out_h: Path) -> None:
    av_rows = []
    for g in design["av_guards"]:
        b = bytes.fromhex(g["stock"])
        pad = b + b"\x00" * (16 - len(b))
        av_rows.append(f"    {{ {g['va']}, {g['len']}, 0, {{ {hx(pad)} }}, {{ {hx(bytes(16))} }} }}, /* {g['about']} */")

    lm_rows = []
    for g in design["lm_guards"]:
        b = bytes.fromhex(g["stock"])
        pad = b + b"\x00" * (16 - len(b))
        lm_rows.append(f"    {{ {g['va']}, {g['len']}, 0, {{ {hx(pad)} }}, {{ {hx(bytes(16))} }} }}, /* {g['about']} */")
    for p in design["patches"]:
        sb = bytes.fromhex(p["stock"])
        nb = bytes.fromhex(p["new"])
        sp = sb + b"\x00" * (16 - len(sb))
        np = nb + b"\x00" * (16 - len(nb))
        lm_rows.append(f"    {{ {p['va']}, {p['len']}, 1, {{ {hx(sp)} }}, {{ {hx(np)} }} }}, /* {p['kind']}: {p['note']} */")

    lines = [
        f"/* Generated by build_xml3x2_zve10ii.py {DESIGN_NAME}, verified against libmpr.so {LIBMPR_SHA256[:16]}... (ZV-E10 II 1.02). */",
        "/* Guards first, then cave chunks, L2-lvl-avc, and NRT hook LAST (putback level 20 reverses). */",
        f'#define MP_DESIGN "{DESIGN_NAME}"',
        '#define MP_LIB "libmpr.so"',
        "#define MP_LM_ORDERED 1",
        "#define MP_AV_FIRST 0x0UL",
        "#define MP_AV_BYTES 0x1000UL",
        "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };",
        "static const struct mp_site mp_av[] = {",
        *av_rows,
        "};",
        "static const struct mp_site mp_lm[] = {",
        *lm_rows,
        "};",
        "",
    ]
    out_h.write_text("\n".join(lines), encoding="utf8")


def compile_sos(out_h: Path) -> dict[str, tuple[str, str]]:
    OUT_SO_DIR.mkdir(parents=True, exist_ok=True)
    header_inc = out_h.name
    base_flags = [
        sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu",
        "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
        "-nostdlib", "-ffreestanding", "-fno-stack-protector", "-fno-builtin",
        "-fno-asynchronous-unwind-tables", "-Wl,-soname,libJit.so",
        "-Wl,--no-undefined", "-Wl,-z,now", "-g0", "-s", "-Wl,-z,max-page-size=4096",
        "-Wno-unused-function", "-Wno-unused-const-variable", "-Wno-unused-variable",
        f"-DAVCAM_PHYS={AVCAM_PHYS}UL", f'-DMP_H="{header_inc}"', "-I", str(HELPER_DIR),
    ]
    pins = {}
    for step, lvl in (("X19", 19), ("X20", 20)):
        name = f"libJit_zve10m2_xml{lvl}.so"
        out_so = OUT_SO_DIR / name
        subprocess.run(
            base_flags + [f"-DLEVEL={lvl}", str(HELPER_DIR / "readcheck.c"), "-o", str(out_so)],
            check=True, capture_output=True, text=True,
        )
        with out_so.open("rb") as f:
            ef = ELFFile(f)
            assert ef["e_machine"] == "EM_AARCH64"
            dyn = ef.get_section_by_name(".dynamic")
            needed = [t.needed for t in dyn.iter_tags() if t.entry.d_tag == "DT_NEEDED"]
            assert needed == [], f"{name} unexpected DT_NEEDED: {needed}"
        pins[step] = (name, hashlib.sha256(out_so.read_bytes()).hexdigest())
    return pins


def main():
    mpr_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_LIBMPR
    av_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_AVCAM
    if not mpr_path.is_file() or not av_path.is_file():
        raise SystemExit(f"Missing firmware files: {mpr_path}, {av_path}")
    mpr_bytes = mpr_path.read_bytes()
    av_bytes = av_path.read_bytes()

    design = verify_and_build_design(mpr_bytes, av_bytes)
    cases = emulate_xml3x2_on_libmpr(mpr_bytes, design)
    design["verify"] = {"ok": True, "cases": cases}

    out_h = HELPER_DIR / f"expected_mp_{DESIGN_NAME}.h"
    write_header(design, out_h)
    pins = compile_sos(out_h)

    txt = json.dumps(design, indent=1) + "\n"
    (HERE / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")
    DESIGNS_DIR.mkdir(parents=True, exist_ok=True)
    (DESIGNS_DIR / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")

    print(f"Verified {len(cases)} Unicorn xml3x2 cases on real libmpr.so.")
    for k, (nm, sh) in pins.items():
        print(f"  {k}: {nm}  sha256={sh}")


if __name__ == "__main__":
    main()
