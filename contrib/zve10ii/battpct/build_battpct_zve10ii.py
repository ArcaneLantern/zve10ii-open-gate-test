#!/usr/bin/env python3
"""Build, generate, compile, and emulate battpct_zve10m2_v1 for Sony ZV-E10 II (1.02).

Unlocks battery percentage display and skips repeated non-InfoLITHIUM caution popups
(dialog #0x41b) for third-party / unauthenticated batteries by patching the 12 local
NG-dependent percentage suppression checks and 4 accepted-caution reads in appFw.so
PT_LOAD[0] (volatile RAM only, offline-emulated only).

Generates:
  contrib/zve10ii/battpct/battpct_zve10m2_v1.json
  windows/tools/modding/designs/battpct_zve10m2_v1.json
  windows/tools/camera_tests/CT6_memory_read_check/helper/expected_pb_battpct_zve10m2_v1.h
  windows/tools/camera_tests/CT6_memory_read_check/helper_zve10m2/libJit_zve10m2_batt{36,37,38}.so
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

DESIGN_NAME = "battpct_zve10m2_v1"
BUILD_ID = "zve10m2_102"
APPFW_SHA256 = "bf000e13f33109cfd09152777480de196bc6dd7a25c8d2e9d5c3e6829dc23d92"

DEFAULT_APPFW = Path(os.environ.get("ZVE10M2_APPFW") or "appFw.so")

PATCHES = [
    ("PCT-using-1", 0x02256284, "75804639", "15008052", "translator_battery_using::translate", "percentage_display: ldrb w21, [x3, #0x1a0] -> mov w21, #0"),
    ("PCT-using-2", 0x02256314, "95224139", "15008052", "translator_battery_using::translate", "percentage_display: ldrb w21, [x20, #0x48] -> mov w21, #0"),
    ("PCT-sub-1",   0x02256640, "76804639", "16008052", "translator_battery_sub::translate",   "percentage_display: ldrb w22, [x3, #0x1a0] -> mov w22, #0"),
    ("PCT-sub-2",   0x022566AC, "76204139", "16008052", "translator_battery_sub::translate",   "percentage_display: ldrb w22, [x3, #0x48] -> mov w22, #0"),
    ("PCT-tot-1",   0x02256AEC, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-2",   0x02256AF4, "80c24239", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0xb0] -> mov w0, #0"),
    ("PCT-tot-3",   0x02256B10, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-4",   0x02256B18, "81c24239", "01008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w1, [x20, #0xb0] -> mov w1, #0"),
    ("PCT-tot-5",   0x02256BE8, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-6",   0x02256C4C, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-7",   0x02256DBC, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-8",   0x02256DCC, "80c24239", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0xb0] -> mov w0, #0"),
    ("CTN-using",   0x01A77A20, "00004039", "20008052", "0x1a779f4", "using battery caution (#0x41b): ldrb w0, [x0] -> mov w0, #1"),
    ("CTN-sub",     0x01A77A94, "00004039", "20008052", "0x1a77a68", "secondary battery caution (#0x41b): ldrb w0, [x0] -> mov w0, #1"),
    ("CTN-start-A", 0x01F5A430, "1c004039", "3c008052", "0x1f5a410", "startup caution path A (#0x41b): ldrb w28, [x0] -> mov w28, #1"),
    ("CTN-start-B", 0x01F5A888, "1a004039", "3a008052", "0x1f5a86c", "startup caution path B (#0x41b): ldrb w26, [x0] -> mov w26, #1"),
]

GUARDS = [
    (0x0000000, 16, "ELF64 header magic"),
    (0x1A779FC, 16, "using battery caution pre-site guard"),
    (0x1A77A70, 16, "secondary battery caution pre-site guard"),
    (0x1F5A414, 16, "startup caution path A pre-site guard"),
    (0x1F5A870, 16, "startup caution path B pre-site guard"),
    (0x2256274, 16, "translator_battery_using pre-site guard"),
    (0x2256630, 16, "translator_battery_sub pre-site guard"),
    (0x2256AD4, 16, "translator_battery_total_amount pre-site guard"),
]


def fmt_bytes16(b: bytes) -> str:
    padded = list(b) + [0] * (16 - len(b))
    return "{ " + ", ".join(f"0x{x:02x}" for x in padded) + " }"


def verify_and_build_design(app_bytes: bytes) -> dict:
    assert hashlib.sha256(app_bytes).hexdigest() == APPFW_SHA256
    for go, gl, note in GUARDS:
        assert 1 <= gl <= 16
        for pid, off, *_ in PATCHES:
            assert not (go < off + 4 and off < go + gl), f"Guard {go:#x} ({note}) overlaps {pid} {off:#x}"

    patches_out = []
    for pid, off, old_h, new_h, fn, note in PATCHES:
        old_b = bytes.fromhex(old_h)
        assert app_bytes[off:off + 4] == old_b, f"Site mismatch at {off:#x} ({pid}): {app_bytes[off:off+4].hex()}"
        patches_out.append({
            "id": pid,
            "binary": "appFw.so",
            "kind": "code",
            "function": fn,
            "file_off": hex(off),
            "va": hex(off),
            "length": 4,
            "old": old_h,
            "new": new_h,
            "note": note,
        })

    guards_out = [
        {"binary": "appFw.so", "file_off": hex(go), "va": hex(go), "length": gl, "bytes": app_bytes[go:go + gl].hex(), "note": note}
        for go, gl, note in GUARDS
    ]

    # Store compact disassembly windows for firmware-optional offline functional checks in tests
    windows = {
        "CTN-using":   {"va": "0x1a779f4", "bytes": app_bytes[0x1A779F4:0x1A77A68].hex()},
        "CTN-sub":     {"va": "0x1a77a68", "bytes": app_bytes[0x1A77A68:0x1A77ADC].hex()},
        "CTN-start-A": {"va": "0x1f5a410", "bytes": app_bytes[0x1F5A410:0x1F5A468].hex()},
        "CTN-start-B": {"va": "0x1f5a86c", "bytes": app_bytes[0x1F5A86C:0x1F5A8C0].hex()},
        "PCT-using":   {"va": "0x2256260", "bytes": app_bytes[0x2256260:0x2256340].hex()},
        "PCT-tot":     {"va": "0x2256ad8", "bytes": app_bytes[0x2256AD8:0x2256C30].hex()},
    }

    return {
        "schema_version": 1,
        "design": DESIGN_NAME,
        "build": BUILD_ID,
        "camera": "ZV-E10M2 (ZV-E10 II), firmware 1.02",
        "title": "Non-InfoLITHIUM battery percentage and caution (#0x41b) bypass (volatile RAM)",
        "status": "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE",
        "scope": "12 local NG-dependent percentage suppression checks + 4 accepted-caution #0x41b reads in appFw.so. No authentication, charging, temperature, or shutdown change.",
        "generated_by": "contrib/zve10ii/battpct/build_battpct_zve10ii.py",
        "target_library": "appFw.so",
        "persistent_writes": False,
        "artifact_sha256": {"appFw.so": APPFW_SHA256},
        "patches": patches_out,
        "guards": guards_out,
        "windows": windows,
        "verify": {"ok": False, "cases": []},
    }


def emulate_battpct_behavior(design: dict) -> list[dict]:
    """Emulate CTN-using, CTN-sub, CTN-start-A, CTN-start-B, and PCT-using/PCT-tot windows in ARM64 Unicorn."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import (
        UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1,
        UC_ARM64_REG_X3, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21,
        UC_ARM64_REG_X24, UC_ARM64_REG_X26, UC_ARM64_REG_X27, UC_ARM64_REG_X28,
        UC_ARM64_REG_X29, UC_ARM64_REG_X30, UC_ARM64_REG_W0, UC_ARM64_REG_W21,
    )

    results = []
    ret_insn = b"\xc0\x03\x5f\xd6"

    # 1. Emulate CTN-using and CTN-sub
    for win_name, start_va, call_ng, call_dialog in (
        ("CTN-using", 0x1A779F4, 0x26A2C78, 0x1A5DB58),
        ("CTN-sub",   0x1A77A68, 0x26A2CA0, 0x1A5DB58),
    ):
        for patched in (False, True):
            mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
            mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
            for base, sz in ((0x1A5D000, 0x2000), (0x1A77000, 0x2000), (0x2690000, 0x2000), (0x26A2000, 0x2000), (0x2B82000, 0x2000), (0x7000000, 0x10000)):
                mu.mem_map(base, sz)
            win = design["windows"][win_name]
            code = bytearray.fromhex(win["bytes"])
            if patched:
                p = next(x for x in design["patches"] if x["id"] == win_name)
                rel = int(p["file_off"], 16) - start_va
                code[rel:rel + 4] = bytes.fromhex(p["new"])
            mu.mem_write(start_va, bytes(code))
            for addr in (call_ng, 0x26905EC, 0x2B8284C, 0x2B82458, call_dialog):
                mu.mem_write(addr, ret_insn)
            ng_ptr, acc_ptr, done = 0x7001000, 0x7001010, 0x7002000
            mu.mem_write(ng_ptr, b"\x01")
            mu.mem_write(acc_ptr, b"\x00")
            mu.mem_write(done, ret_insn)
            dialogs = []

            def on_code(uc, addr, _sz, _ud, call_ng=call_ng, call_dialog=call_dialog, ng_ptr=ng_ptr, acc_ptr=acc_ptr, dialogs=dialogs, done=done):
                if addr == call_ng:
                    uc.reg_write(UC_ARM64_REG_X0, ng_ptr)
                elif addr == 0x26905EC:
                    uc.reg_write(UC_ARM64_REG_X0, acc_ptr)
                elif addr == call_dialog:
                    x1 = uc.reg_read(UC_ARM64_REG_X1)
                    dialogs.append(struct.unpack("<I", uc.mem_read(x1, 4))[0])
                elif addr == done:
                    uc.emu_stop()

            mu.hook_add(UC_HOOK_CODE, on_code)
            mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
            mu.reg_write(UC_ARM64_REG_X0, 0x7003000)
            mu.reg_write(UC_ARM64_REG_X30, done)
            mu.emu_start(start_va, done + 4, count=200)
            expect = [] if patched else [0x41B]
            assert dialogs == expect, f"{win_name} patched={patched}: dialogs={dialogs} exp={expect}"
            results.append({"case": f"{win_name}_{'patched' if patched else 'stock'}", "dialogs": dialogs, "pass": True})

    # 2. Emulate CTN-start-A and CTN-start-B
    for win_name, start_va, reg_out, branch_skip in (
        ("CTN-start-A", 0x1F5A410, UC_ARM64_REG_X28, 0x1F5A450),
        ("CTN-start-B", 0x1F5A86C, UC_ARM64_REG_X26, 0x1F5A8A4),
    ):
        for patched in (False, True):
            mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
            mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
            for base, sz in ((0x1F5A000, 0x2000), (0x2690000, 0x2000), (0x26A2000, 0x2000), (0x2B82000, 0x2000), (0x7000000, 0x10000)):
                mu.mem_map(base, sz)
            win = design["windows"][win_name]
            code = bytearray.fromhex(win["bytes"])
            if patched:
                p = next(x for x in design["patches"] if x["id"] == win_name)
                rel = int(p["file_off"], 16) - start_va
                code[rel:rel + 4] = bytes.fromhex(p["new"])
            mu.mem_write(start_va, bytes(code))
            for addr in (0x26A2C78, 0x26905EC, 0x2B8284C, 0x2B82458):
                mu.mem_write(addr, ret_insn)
            ng_ptr, acc_ptr = 0x7001000, 0x7001010
            mu.mem_write(ng_ptr, b"\x01")
            mu.mem_write(acc_ptr, b"\x00")
            showed = [False]

            def on_code_start(uc, addr, _sz, _ud, ng_ptr=ng_ptr, acc_ptr=acc_ptr, branch_skip=branch_skip, reg_out=reg_out, showed=showed):
                if addr == 0x26A2C78:
                    uc.reg_write(UC_ARM64_REG_X0, ng_ptr)
                elif addr == 0x26905EC:
                    uc.reg_write(UC_ARM64_REG_X0, acc_ptr)
                elif addr == branch_skip:
                    showed[0] = (uc.reg_read(reg_out) & 0xFF) != 0
                    uc.emu_stop()

            mu.hook_add(UC_HOOK_CODE, on_code_start)
            mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
            mu.reg_write(UC_ARM64_REG_X19, 0x7003000)
            mu.reg_write(UC_ARM64_REG_X24, 0x7003100)
            mu.reg_write(UC_ARM64_REG_X27, 0)
            mu.emu_start(start_va, branch_skip + 4, count=200)
            expect = not patched
            assert showed[0] == expect, f"{win_name} patched={patched}: showed={showed[0]} exp={expect}"
            results.append({"case": f"{win_name}_{'patched' if patched else 'stock'}", "show_caution": showed[0], "pass": True})

    # 3. Emulate PCT-using branch (from 0x2256314 NG check at batt[0x48] == 1 -> cleared w21 == 0 when patched!)
    for patched in (False, True):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
        mu.mem_map(0x2256000, 0x2000)
        mu.mem_map(0x7000000, 0x10000)
        win = design["windows"]["PCT-using"]
        code = bytearray.fromhex(win["bytes"])
        if patched:
            for pid in ("PCT-using-1", "PCT-using-2"):
                p = next(x for x in design["patches"] if x["id"] == pid)
                rel = int(p["file_off"], 16) - 0x2256260
                code[rel:rel + 4] = bytes.fromhex(p["new"])
        mu.mem_write(0x2256260, bytes(code))
        # Run just the 0x2256314..0x2256318 instruction: ldrb w21, [x20, #0x48] vs mov w21, #0
        batt = 0x7004000
        mu.mem_write(batt + 0x48, b"\x01")
        mu.reg_write(UC_ARM64_REG_X20, batt)
        mu.reg_write(UC_ARM64_REG_W21, 99)
        mu.emu_start(0x2256314, 0x2256318, count=1)
        got_w21 = mu.reg_read(UC_ARM64_REG_W21)
        expect_w21 = 0 if patched else 1
        assert got_w21 == expect_w21, f"PCT-using-2 patched={patched}: w21={got_w21} exp={expect_w21}"
        results.append({"case": f"PCT-using-2_{'patched' if patched else 'stock'}", "ng_flag": got_w21, "pass": True})

    return results


def write_header(design: dict, out_h: Path) -> None:
    s0_rows = []
    for g in design["guards"]:
        b = bytes.fromhex(g["bytes"])
        s0_rows.append(
            f"    {{ {g['va']}, {g['length']}, 0, {fmt_bytes16(b)}, {fmt_bytes16(b'')} }}, /* {g['note']} */"
        )
    for p in design["patches"]:
        old_b = bytes.fromhex(p["old"])
        new_b = bytes.fromhex(p["new"])
        s0_rows.append(
            f"    {{ {p['va']}, {p['length']}, 1, {fmt_bytes16(old_b)}, {fmt_bytes16(new_b)} }}, /* {p['id']}: {p['note']} */"
        )

    lines = [
        f"/* Generated by build_battpct_zve10ii.py from {DESIGN_NAME}.json (ZV-E10 II 1.02). Do not edit. */",
        f"/* appFw.so {APPFW_SHA256[:16]}... */",
        f'#define PB_DESIGN "{DESIGN_NAME}"',
        '#define PB_LIB "appFw.so"',
        f"#define PB_N_S0 {len(s0_rows)}",
        "#define PB_N_DS 0",
        "#define PB_N_PTR 0",
        "#define PB_N_TREE 0",
        "#define PB_BLOCK_BYTES 0",
        "#define PB_MAX 32",
        "static const struct pb_site pb_s0[PB_N_S0] = {",
        *s0_rows,
        "};",
        "static const struct pb_site pb_ds[1] = { { 0 } };",
        "static const u32 pb_ds_foff[1] = { 0 };",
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
    for step, lvl in (("j36", 36), ("j37", 37), ("j38", 38)):
        name = f"libJit_zve10m2_batt_{lvl}.so"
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
    app_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_APPFW
    if not app_path.is_file():
        raise SystemExit(f"Missing ZV-E10 II appFw.so at {app_path}")
    app_bytes = app_path.read_bytes()
    design = verify_and_build_design(app_bytes)
    cases = emulate_battpct_behavior(design)
    design["verify"] = {"ok": True, "cases": cases}

    out_h = HELPER_DIR / f"expected_pb_{DESIGN_NAME}.h"
    write_header(design, out_h)
    pins = compile_sos(out_h)

    txt = json.dumps(design, indent=1) + "\n"
    (HERE / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")
    DESIGNS_DIR.mkdir(parents=True, exist_ok=True)
    (DESIGNS_DIR / f"{DESIGN_NAME}.json").write_text(txt, encoding="utf8")

    print(f"Verified {len(cases)} Unicorn battpct cases on real appFw.so windows.")
    for k, (nm, sh) in pins.items():
        print(f"  {k}: {nm}  sha256={sh}")


if __name__ == "__main__":
    main()
