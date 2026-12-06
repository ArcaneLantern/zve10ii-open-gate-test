#!/usr/bin/env python3
"""Generate brightmag_zve10m2_v1 design JSON, PB_H C header, and G36/G37/G38 ELF helpers for ZV-E10 II 1.02.

Unlocks Focus Magnifier during Bright Monitoring by clearing the ZV-E10 II (PRODUCT_MODEL_NE, model_idx=3)
entry in feature_manager::exclusive_focus_mag_during_bright_monitoring table at 0x3290a8c
in appFw.so PT_LOAD[0] (volatile RAM only, OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DESIGN_OUT = ROOT / "windows/tools/modding/designs/brightmag_zve10m2_v1.json"
CT6_DIR = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HELPER_DIR = CT6_DIR / "helper"
HELPER_ZVE10M2_DIR = CT6_DIR / "helper_zve10m2"
HEADER_OUT = HELPER_DIR / "expected_pb_brightmag_zve10m2_v1.h"
HEADER_PATH_NAME = HEADER_OUT.name

APPFW_SHA256 = "bf000e13f33109cfd09152777480de196bc6dd7a25c8d2e9d5c3e6829dc23d92"

MODEL_IDX = 3
TABLE_BASE = 0x3290A80
PATCH_OFF = TABLE_BASE + MODEL_IDX * 4  # 0x3290a8c
OLD_BYTES = bytes.fromhex("01000000")
NEW_BYTES = bytes.fromhex("00000000")

GUARDS = [
    (0x0000000, 16, bytes.fromhex("7f454c46020101030000000000000000"), "ELF64 header magic"),
    (0x1755FC8, 16, bytes.fromhex("40cd019001b883b9c0d900f000002a91"), "feature_manager::exclusive_focus_mag_during_bright_monitoring getter"),
    (0x1A6B00C, 16, bytes.fromhex("efabf39780000035e00314aaedfcff97"), "Focus Magnifier caller decision sequence"),
    (0x17556D0, 16, bytes.fromhex("61008052fbffff1781008052f9ffff17"), "feature_manager::update_product_model NE (model_idx=3) branch"),
    (0x3290A7C, 16, bytes.fromhex("00000000000000000100000001000000"), "pre-site 16B .rodata guard"),
    (0x3290A90, 16, bytes.fromhex("00000000000000000000000000000000"), "post-site 16B .rodata guard"),
]


def verify_layout_and_binary(appfw_path: Path | None) -> None:
    for go, gl, _, note in GUARDS:
        if go < PATCH_OFF + len(OLD_BYTES) and PATCH_OFF < go + gl:
            raise SystemExit(f"Guard 0x{go:x} ({note}) overlaps patch 0x{PATCH_OFF:x}")
    if appfw_path is None:
        return
    raw = appfw_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != APPFW_SHA256:
        raise SystemExit(f"appFw.so SHA-256 mismatch: got {sha}, expected {APPFW_SHA256}")
    for off, length, expected, note in GUARDS:
        actual = raw[off:off + length]
        if actual != expected:
            raise SystemExit(f"Guard mismatch at 0x{off:x} ({note}): got {actual.hex()}, expected {expected.hex()}")
    actual_site = raw[PATCH_OFF:PATCH_OFF + len(OLD_BYTES)]
    if actual_site != OLD_BYTES:
        raise SystemExit(f"Site mismatch at 0x{PATCH_OFF:x}: got {actual_site.hex()}, expected {OLD_BYTES.hex()}")


def fmt_c_bytes(data: bytes) -> str:
    padded = list(data) + [0] * (16 - len(data))
    return "{ " + ", ".join(f"0x{b:02x}" for b in padded) + " }"


def write_outputs(compile_so: bool = True) -> dict:
    design = {
        "schema_version": 1,
        "design": "brightmag_zve10m2_v1",
        "build": "zve10m2_102",
        "camera": "ZV-E10M2 (ZV-E10 II), firmware 1.02",
        "title": "Unlock Focus Magnifier during Bright Monitoring (volatile RAM)",
        "status": "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE",
        "target_library": "appFw.so",
        "persistent_writes": False,
        "artifact_sha256": {
            "appFw.so": APPFW_SHA256,
        },
        "patches": [
            {
                "id": "FM-bright-mag",
                "binary": "appFw.so",
                "kind": "FM-rodata",
                "function": "feature_manager::exclusive_focus_mag_during_bright_monitoring",
                "getter_va": "0x1755fc8",
                "caller_va": "0x1a6b00c",
                "model_idx": MODEL_IDX,
                "table_va": f"0x{TABLE_BASE:x}",
                "file_off": f"0x{PATCH_OFF:x}",
                "va": f"0x{PATCH_OFF:x}",
                "length": len(OLD_BYTES),
                "old": OLD_BYTES.hex(),
                "new": NEW_BYTES.hex(),
                "note": "Clear table[model_idx=3] (1 -> 0) so caller at 0x1a6b00c skips Bright Monitoring exclusion and opens Focus Magnifier directly.",
            }
        ],
        "guards": [
            {
                "binary": "appFw.so",
                "file_off": f"0x{off:x}",
                "va": f"0x{off:x}",
                "length": length,
                "bytes": expected.hex(),
                "note": note,
            }
            for off, length, expected, note in GUARDS
        ],
    }
    build_id = hashlib.sha256(json.dumps(design, sort_keys=True).encode("utf-8")).hexdigest()[:32]
    design["build_id"] = build_id
    DESIGN_OUT.parent.mkdir(parents=True, exist_ok=True)
    DESIGN_OUT.write_text(json.dumps(design, indent=1) + "\n", encoding="utf8")

    s0_entries = [
        f'    {{ 0x{off:x}, {length}, 0, {fmt_c_bytes(expected)}, {fmt_c_bytes(b"")} }}, /* {note} */'
        for off, length, expected, note in GUARDS
    ]
    s0_entries.append(
        f'    {{ 0x{PATCH_OFF:x}, {len(OLD_BYTES)}, 1, {fmt_c_bytes(OLD_BYTES)}, {fmt_c_bytes(NEW_BYTES)} }}, /* FM-bright-mag */'
    )

    header = "\n".join([
        "/* Generated by windows/tools/modding/zve10m2/build_brightmag_zve10m2.py. Do not edit. */",
        f"/* appFw.so {APPFW_SHA256[:16]}... (ZV-E10M2 ZV-E10 II, firmware 1.02). */",
        '#define PB_DESIGN "brightmag_zve10m2_v1"',
        '#define PB_LIB "appFw.so"',
        f'#define PB_BUILD "{build_id}"',
        f"#define PB_N_S0 {len(s0_entries)}",
        "#define PB_N_DS 0",
        "#define PB_N_PTR 0",
        "#define PB_N_TREE 0",
        "#define PB_BLOCK_BYTES 0",
        "#define PB_MAX 32",
        f"static const struct pb_site pb_s0[{len(s0_entries)}] = {{",
        *s0_entries,
        "};",
        "static const struct pb_site pb_ds[1] = { { 0 } };",
        "static const u32 pb_ds_foff[1] = { 0 };",
        "static const struct pb_ptr pb_ptr[1] = { { 0 } };",
        "static const struct pb_treev pb_trees[1] = { { 0 } };",
        "static const u8 pb_block[1] = { 0 };",
        "",
    ])
    HEADER_OUT.write_text(header, encoding="utf8")

    pins = {}
    if compile_so:
        cc = [
            sys.executable,
            "-m",
            "ziglang",
            "cc",
            "-target",
            "aarch64-linux-gnu",
            "-std=gnu11",
            "-O1",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fPIC",
            "-shared",
            "-nostdlib",
            "-ffreestanding",
            "-fno-stack-protector",
            "-fno-builtin",
            "-fno-asynchronous-unwind-tables",
            "-Wl,-soname,libJit.so",
            "-Wl,--no-undefined",
            "-Wl,-z,now",
            "-g0",
            "-s",
            "-Wl,-z,max-page-size=4096",
        ]
        for lvl in (36, 37, 38):
            out = HELPER_ZVE10M2_DIR / f"libJit_zve10m2_G{lvl}.so"
            subprocess.run(
                cc + [f"-DLEVEL={lvl}", f'-DPB_H="{HEADER_PATH_NAME}"', "readcheck.c", "-o", str(out)],
                cwd=str(HELPER_DIR),
                check=True,
            )
            b = out.read_bytes()
            pins[f"G{lvl}"] = {"file": out.name, "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)}
    return {"build_id": build_id, "pins": pins}


def main() -> int:
    ap = argparse.ArgumentParser(description="Build brightmag_zve10m2_v1 design JSON, PB_H header, and G36/G37/G38 .so helpers.")
    ap.add_argument("--appfw", type=Path, default=None, help="Optional unpacked ZV-E10 II 1.02 appFw.so path for byte verification")
    ap.add_argument("--no-compile", action="store_true", help="Skip ziglang compilation of libJit_zve10m2_G{36,37,38}.so")
    args = ap.parse_args()

    appfw_path = args.appfw or (Path(os.environ["ZVE10M2_APPFW"]) if os.environ.get("ZVE10M2_APPFW") else None)
    verify_layout_and_binary(appfw_path)
    res = write_outputs(compile_so=not args.no_compile)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
