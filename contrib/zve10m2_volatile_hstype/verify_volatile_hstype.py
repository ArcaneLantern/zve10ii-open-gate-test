#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline verifier for ZV-E10 II 1.02 volatile Movie-only HsTypeToIndex patch.

Runs strictly offline (zero USB, zero flash, zero network):
1. Disassembles complete HsTypeToIndex (0x00483950..0x00483a30) and verifies
   volatile_hstype_zve10m2_102.json + expected_sites_vol_hstype_zve10m2.h
   against unmodified cpapp-b.bin (SHA-256, 4x 16B code anchors, 0x015ff090==0 guard,
   and ZERO writes to 0x015ff090 / BKID 0x00030072).
2. Emulates HsTypeToIndex in Unicorn ARM32 Thumb-2 across Movie 4K, Movie HD,
   Still modes, and S&Q modes, plus 0x00483f34 and RcResize (0x00505fb4) verifying
   {5, 7, 2, 4} -> 12 bpp (8,928 B/line at 5952w) for Movie 4K and stock {1, 5, 1, 2}
   (never hitting FATAL! Mode/GetInfo.cpp:0x4c0) for Still modes.
3. Emulates compiled AArch64 ELF helpers (libJit_zve10m2_vol_hstype_apply.so and
   libJit_zve10m2_vol_hstype_putback.so) in Unicorn ARM64 across apply, idempotent
   re-run, bit-for-bit putback, code-anchor refusal, 0x015ff090!=0 NVRAM guard
   refusal, foreign site bytes, O_EXCL, and DMA write/readback failure + rollback,
   validating the readcheck_result.txt contract.
4. Verifies byte-for-byte build reproducibility across two isolated build.sh runs.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
from unicorn import (
    UC_ARCH_ARM,
    UC_ARCH_ARM64,
    UC_HOOK_CODE,
    UC_HOOK_INTR,
    UC_MODE_ARM,
    UC_MODE_THUMB,
    Uc,
    arm64_const as A64,
    arm_const as A32,
)

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
CP_BASE = 0x108000
EXPECTED_CP_SHA256 = "99a1d5ac2f1c873cb560cdb8983c9f001fcdf3efbc1f0b68a323fbfb86f7331c"

HSTYPE_START, HSTYPE_END = 0x00483950, 0x00483A30
FMT_HELPER_FN = 0x00483F34
RCRESIZE_FN = 0x00505FB4
FATAL_LOG_FN = 0x00AD79B8
CAMSHADOW_WORD = 0x015FF090

ELF_BASE = 0x40000000
STUB_BASE = 0x41000000
STACK_BASE = 0x42000000
STACK_SIZE = 0x20000
DMM_PHYS_BASE = 0x440000000
DMM_BUF_PAGES = 4
RESULT_PATH = "/tmp_wbshd/readcheck_result.txt"

SC_OPENAT = 56
SC_CLOSE = 57
SC_WRITE = 64
SC_GETEUID = 175
SC_MUNMAP = 215
SC_MMAP = 222

DT_STRTAB = 5
DT_SYMTAB = 6
DT_RELA = 7
DT_RELASZ = 8
DT_RELAENT = 9
DT_JMPREL = 23
DT_PLTRELSZ = 2
DT_INIT_ARRAY = 25
DT_INIT_ARRAYSZ = 27
R_AARCH64_RELATIVE = 1027
R_AARCH64_GLOB_DAT = 1025
R_AARCH64_JUMP_SLOT = 1026


def find_cpapp(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"cpapp-b.bin not found at {p}")
        return p
    env_dir = os.environ.get("SONY_FW_DIR")
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir) / "cpapp-b.bin")
    candidates.extend([
        REPO_ROOT.parent / "firmwares" / "zve10ii" / "ghidra_targets" / "cpapp-b.bin",
        REPO_ROOT / "work" / "extracted" / "zve10m2_102" / "0700_part_image" / "dev" / "nflasha8" / "cpapp-b.bin",
    ])
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError("cpapp-b.bin not found; pass --cpapp <path>")


def verify_firmware_and_design(cp_bytes: bytes, design: dict) -> None:
    sha = hashlib.sha256(cp_bytes).hexdigest()
    assert sha == design["artifact_sha256"]["cpapp-b.bin"] == EXPECTED_CP_SHA256, f"SHA mismatch: {sha}"
    assert design["persistent_writes"] is False

    patch_addrs = set()
    for p in design["patches"]:
        ram = int(p["ram_address"], 16)
        foff = int(p["file_off"], 16)
        assert ram != CAMSHADOW_WORD, "Design MUST NOT write to 0x015ff090 (BKID 0x00030072)"
        assert ram - CP_BASE == foff
        old = bytes.fromhex(p["old"])
        new = bytes.fromhex(p["new"])
        assert len(old) == len(new) == p["length"] == 4
        assert cp_bytes[foff : foff + 4] == old, f"stock mismatch at {p['ram_address']}"
        patch_addrs.add(ram)

    code_guards = [g for g in design["guards"] if g.get("kind") == "code_anchor"]
    nvram_guards = [g for g in design["guards"] if g.get("kind") == "nvram_guard"]
    assert len(code_guards) == 4, f"expected 4x 16B code anchors, got {len(code_guards)}"
    for g in code_guards:
        ram = int(g["ram_address"], 16)
        foff = int(g["file_off"], 16)
        assert ram - CP_BASE == foff
        gb = bytes.fromhex(g["bytes"])
        assert len(gb) == 16, f"expected 16B guard at {g['ram_address']}"
        assert cp_bytes[foff : foff + len(gb)] == gb, f"guard mismatch at {g['ram_address']}"
        for pa in patch_addrs:
            assert not (ram < pa + 4 and pa < ram + len(gb)), f"guard {g['id']} overlaps patch"

    assert any(
        int(g["ram_address"], 16) == CAMSHADOW_WORD and g["bytes"] == "00000000"
        for g in nvram_guards
    ), "missing 0x015ff090 == 00000000 NVRAM guard"

    # Verify C header matches JSON
    hdr = (HERE / "expected_sites_vol_hstype_zve10m2.h").read_text(encoding="utf-8")
    assert "0x0048399cU" in hdr
    assert "0x015ff090U" in hdr

    # Disassemble complete HsTypeToIndex (0x00483950..0x00483a30)
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    patched = bytearray(cp_bytes)
    for p in design["patches"]:
        foff = int(p["file_off"], 16)
        patched[foff : foff + 4] = bytes.fromhex(p["new"])

    # Function body is 0x00483950..0x00483a14, followed by literal table {1,2,4} (0x00483a14..0x00483a20)
    # and next function 0x00483a20..0x00483a30.
    stock_insns = list(md.disasm(cp_bytes[HSTYPE_START - CP_BASE : 0x00483A14 - CP_BASE], HSTYPE_START))
    patch_insns = list(md.disasm(bytes(patched[HSTYPE_START - CP_BASE : 0x00483A14 - CP_BASE]), HSTYPE_START))
    assert len(stock_insns) == len(patch_insns) == 81, f"unexpected insn count: {len(stock_insns)}"

    diffs = []
    for s_i, p_i in zip(stock_insns, patch_insns):
        if s_i.bytes != p_i.bytes:
            diffs.append((s_i.address, f"{s_i.mnemonic} {s_i.op_str}", f"{p_i.mnemonic} {p_i.op_str}"))
    assert diffs == [(0x0048399C, "movs r1, #2", "movs r1, #4")], f"unexpected diffs: {diffs}"

    lit_table = struct.unpack_from("<3I", cp_bytes, 0x00483A14 - CP_BASE)
    assert lit_table == (1, 2, 4), f"unexpected literal table: {lit_table}"
    next_insns = list(md.disasm(cp_bytes[0x00483A20 - CP_BASE : HSTYPE_END - CP_BASE], 0x00483A20))
    assert len(next_insns) > 0

    print(
        f"[PASS] Firmware & design checks: SHA-256 OK, 1 site (4B at 0x0048399c), "
        f"4x16B code anchors OK, 0x015ff090==0 guard OK, ZERO NVRAM writes, "
        f"HsTypeToIndex 0x00483950..0x00483a30 ({len(stock_insns)} insns + table {lit_table}) diff: "
        f"0x0048399c movs r1,#2 -> movs r1,#4"
    )


def run_hstype_thumb(
    cp_bytes: bytes,
    patches: list[tuple[int, bytes]],
    mode_id: int,
    hs_type: int,
    arg2: int,
    arg3: int,
    arg4: int = 0,
    camshadow_val: int = 0,
) -> tuple[str, int]:
    buf = bytearray(cp_bytes)
    for addr, data in patches:
        buf[addr - CP_BASE : addr - CP_BASE + len(data)] = data

    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x100000, 0x2000000)
    uc.mem_write(CP_BASE, bytes(buf))
    uc.mem_write(CAMSHADOW_WORD, struct.pack("<I", camshadow_val))

    sp = 0x2000000
    ret_addr = 0x108000
    uc.mem_write(sp, struct.pack("<I", arg4))
    uc.reg_write(A32.UC_ARM_REG_SP, sp)
    uc.reg_write(A32.UC_ARM_REG_LR, ret_addr | 1)
    uc.reg_write(A32.UC_ARM_REG_R0, mode_id)
    uc.reg_write(A32.UC_ARM_REG_R1, hs_type)
    uc.reg_write(A32.UC_ARM_REG_R2, arg2)
    uc.reg_write(A32.UC_ARM_REG_R3, arg3)

    fatal_lines: list[int] = []

    def hook(emu, addr, size, _):
        if addr == FATAL_LOG_FN:
            fatal_lines.append(emu.reg_read(A32.UC_ARM_REG_R2))
            emu.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(HSTYPE_START | 1, ret_addr, count=5000)
    if fatal_lines:
        return ("FATAL", fatal_lines[0])
    return ("OK", uc.reg_read(A32.UC_ARM_REG_R0))


def run_483f34_and_rcresize(cp_bytes: bytes, idx: int, width: int = 5952, height: int = 3968) -> tuple[tuple[int, ...], int, float]:
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x100000, 0x2000000)
    uc.mem_write(CP_BASE, cp_bytes)
    ret_addr = 0x108000
    sp = 0x2000000
    r2_4f34 = 0x1F00000
    r1_rc = 0x1F01000
    r2_roi = 0x1F02000
    r8_out = 0x1F03000

    uc.reg_write(A32.UC_ARM_REG_SP, sp)
    uc.reg_write(A32.UC_ARM_REG_LR, ret_addr | 1)
    uc.reg_write(A32.UC_ARM_REG_R0, 2)
    uc.reg_write(A32.UC_ARM_REG_R1, idx)
    uc.reg_write(A32.UC_ARM_REG_R2, r2_4f34)
    uc.emu_start(FMT_HELPER_FN | 1, ret_addr, count=5000)
    fmt = struct.unpack_from("<4I", uc.mem_read(r2_4f34, 16))

    struct_r1 = bytearray(0x200)
    struct.pack_into("<HHHH", struct_r1, 0x58, width, height, 0, 0)
    struct.pack_into("<HH", struct_r1, 0x7C, width, height)
    struct.pack_into("<IIII", struct_r1, 0x80, *fmt)
    struct.pack_into("<II", struct_r1, 0x180, 0, 1)
    uc.mem_write(r1_rc, bytes(struct_r1))
    uc.mem_write(r2_roi, struct.pack("<hhII", 0, 0, width, height))
    uc.mem_write(r8_out, b"\x00" * 0x40)

    uc.reg_write(A32.UC_ARM_REG_SP, sp - 12)
    uc.mem_write(sp - 12, struct.pack("<III", 0, 0, r8_out))
    uc.reg_write(A32.UC_ARM_REG_LR, ret_addr | 1)
    uc.reg_write(A32.UC_ARM_REG_R0, 0)
    uc.reg_write(A32.UC_ARM_REG_R1, r1_rc)
    uc.reg_write(A32.UC_ARM_REG_R2, r2_roi)
    uc.emu_start(RCRESIZE_FN | 1, ret_addr, count=5000)
    out_words = struct.unpack_from("<8I", uc.mem_read(r8_out, 32))
    bytes_per_line = out_words[5]
    return fmt, bytes_per_line, bytes_per_line * 8.0 / width


def verify_arm32_unicorn(cp_bytes: bytes, design: dict) -> None:
    patches = [(int(p["ram_address"], 16), bytes.fromhex(p["new"])) for p in design["patches"]]

    # 1. Movie 4K modes (r0==1, hs_type in {2,3}): stock=3 -> volatile=4
    for mode in (0x830, 0x890, 0x880, 0x8D0, 0x8C0, 0x2820, 0x2830):
        for hs in (2, 3):
            st = run_hstype_thumb(cp_bytes, [], mode, hs, 3, 0, 0, camshadow_val=0)
            vol = run_hstype_thumb(cp_bytes, patches, mode, hs, 3, 0, 0, camshadow_val=0)
            assert st == ("OK", 3), f"stock movie 4K failed: {mode:#x} hs={hs} -> {st}"
            assert vol == ("OK", 4), f"volatile movie 4K failed: {mode:#x} hs={hs} -> {vol}"

    # 2. Movie HD (hs=7): stays stock idx=3
    assert run_hstype_thumb(cp_bytes, [], 0x830, 7, 3, 0, 0, 0) == ("OK", 3)
    assert run_hstype_thumb(cp_bytes, patches, 0x830, 7, 3, 0, 0, 0) == ("OK", 3)

    # 3. Still modes (r0==0): legacy k16=3 hits FATAL 0x4c0; volatile stays 100% stock!
    for mode in (0x5000, 0x5002, 0x5020, 0x5200, 0x5220, 0x5400, 0x8000, 0xC000, 0xC100):
        for hs in (2, 3):
            st = run_hstype_thumb(cp_bytes, [], mode, hs, 3, 0, 0, camshadow_val=0)
            k16 = run_hstype_thumb(cp_bytes, [], mode, hs, 3, 0, 0, camshadow_val=3)
            vol = run_hstype_thumb(cp_bytes, patches, mode, hs, 3, 0, 0, camshadow_val=0)
            assert st == ("OK", 1)
            assert k16 == ("FATAL", 0x4C0), f"expected k16 FATAL 0x4c0 on {mode:#x}, got {k16}"
            assert vol == ("OK", 1), f"still mode regression on {mode:#x} hs={hs}: {vol}"
        for hs in (4, 5, 6, 7, 8, 12):
            st = run_hstype_thumb(cp_bytes, [], mode, hs, 3, 0, 0, camshadow_val=0)
            vol = run_hstype_thumb(cp_bytes, patches, mode, hs, 3, 0, 0, camshadow_val=0)
            assert vol == st and vol[0] == "OK", f"still mode hs={hs} mismatch: {st} vs {vol}"

    # 4. S&Q modes (0xaa0..0xbc0): stay 100% stock
    for mode in (0xAA0, 0xAE0, 0xB20, 0xBC0):
        for hs in (2, 3, 7):
            st = run_hstype_thumb(cp_bytes, [], mode, hs, 3, 0, 0, camshadow_val=0)
            vol = run_hstype_thumb(cp_bytes, patches, mode, hs, 3, 0, 0, camshadow_val=0)
            assert vol == st and vol[0] == "OK"

    # 5. 0x00483f34 + RcResize 0x00505fb4
    fmt_still, bpl_still, bpp_still = run_483f34_and_rcresize(cp_bytes, 1)
    fmt_stock_4k, bpl_stock_4k, bpp_stock_4k = run_483f34_and_rcresize(cp_bytes, 3)
    fmt_vol_4k, bpl_vol_4k, bpp_vol_4k = run_483f34_and_rcresize(cp_bytes, 4)
    assert fmt_still == (1, 5, 1, 2)
    assert fmt_stock_4k == (5, 5, 2, 2) and bpl_stock_4k == 14880 and bpp_stock_4k == 20.0
    assert fmt_vol_4k == (5, 7, 2, 4) and bpl_vol_4k == 8928 and bpp_vol_4k == 12.0

    print(
        "[PASS] ARM32 Thumb-2 Unicorn: 14 Movie 4K cases -> idx=4 ({5,7,2,4}, RcResize 12.0 bpp = 8,928 B/line), "
        "Movie HD -> stock idx=3, 72 Still + 12 S&Q cases -> 100% stock (0 FATALs vs 18 FATALs on k16=3)"
    )


def parse_a64_elf(so_bytes: bytes) -> dict:
    assert so_bytes[:4] == b"\x7fELF" and so_bytes[4] == 2 and so_bytes[5] == 1
    e_machine, = struct.unpack_from("<H", so_bytes, 18)
    assert e_machine == 183
    e_phoff = struct.unpack_from("<Q", so_bytes, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", so_bytes, 54)

    loads = []
    dyn_off = dyn_size = 0
    for i in range(e_phnum):
        p_type, p_flags, p_off, p_vaddr, _, p_filesz, p_memsz, _ = struct.unpack_from(
            "<IIQQQQQQ", so_bytes, e_phoff + i * e_phentsize
        )
        if p_type == 1:
            loads.append((p_vaddr, p_off, p_filesz, p_memsz, p_flags))
        elif p_type == 2:
            dyn_off, dyn_size = p_off, p_filesz

    dyn = {}
    for off in range(dyn_off, dyn_off + dyn_size, 16):
        tag, val = struct.unpack_from("<qQ", so_bytes, off)
        if tag == 0:
            break
        dyn[tag] = val

    def va_to_off(va: int) -> int:
        for lv, lo, lfsz, _, _ in loads:
            if lv <= va < lv + lfsz:
                return lo + (va - lv)
        raise ValueError(f"VA {va:#x} not in PT_LOAD")

    strtab_off = va_to_off(dyn[DT_STRTAB])
    symtab_off = va_to_off(dyn[DT_SYMTAB])

    def sym_name(idx: int) -> str:
        st_name, = struct.unpack_from("<I", so_bytes, symtab_off + idx * 24)
        end = so_bytes.find(b"\x00", strtab_off + st_name)
        return so_bytes[strtab_off + st_name : end].decode("ascii")

    relas = []
    for tag_ptr, tag_sz in ((DT_RELA, DT_RELASZ), (DT_JMPREL, DT_PLTRELSZ)):
        if tag_ptr in dyn and tag_sz in dyn:
            off = va_to_off(dyn[tag_ptr])
            for pos in range(off, off + dyn[tag_sz], dyn.get(DT_RELAENT, 24)):
                r_off, r_info, r_add = struct.unpack_from("<QqQ", so_bytes, pos)
                relas.append((r_off, r_info & 0xFFFFFFFF, r_info >> 32, r_add))

    return {"loads": loads, "relas": relas, "sym_name": sym_name, "dyn": dyn, "va_to_off": va_to_off}


def check_readcheck_contract(data: bytes, level: int) -> dict:
    text = data.decode("utf-8", "replace")
    lines = text.split("\n")
    head_re = re.match(rb"readcheck 1 level %d\neuid (\d+)\n" % level, data)
    done_re = re.search(rb"== done, bytes written before this line: (\d+)\n\Z", data)
    assert head_re, f"bad header for level {level}: {lines[:2]!r}"
    assert done_re, f"missing/malformed footer: {lines[-3:]!r}"
    assert int(done_re.group(1)) == done_re.start(1), "footer offset mismatch"
    pick = lambda s: next((ln for ln in lines if ln.startswith(s)), None)
    outcome = (
        "UNDO INCOMPLETE"
        if pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE")
        else "DONE"
        if pick("DONE: ")
        else "NOTHING TO DO"
        if pick("NOTHING TO DO")
        else "NOT DONE"
        if pick("NOT DONE: ")
        else "UNKNOWN"
    )
    return {"bytes": len(data), "outcome": outcome, "text": text}


def run_a64_helper(
    so_bytes: bytes,
    cp_pages: dict[int, bytearray],
    *,
    existing_result: bytes | None = None,
    alloc_fail: bool = False,
    dma_fail_fn=None,
    read_corrupt_fn=None,
) -> tuple[bytes | None, dict[int, bytearray], list[tuple]]:
    info = parse_a64_elf(so_bytes)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.reg_write(A64.UC_ARM64_REG_CPACR_EL1, 3 << 20)

    max_va = max(v + msz for v, _, _, msz, _ in info["loads"])
    uc.mem_map(ELF_BASE, ((max_va + 0xFFF) & ~0xFFF) + 0x2000)
    for vaddr, foff, filesz, _, _ in info["loads"]:
        if filesz:
            uc.mem_write(ELF_BASE + vaddr, so_bytes[foff : foff + filesz])

    uc.mem_map(STUB_BASE, 0x2000)
    ret_sentinel = STUB_BASE + 0x1000
    stubs = {
        "_Z9dmm_allocjPj": STUB_BASE + 0x100,
        "_Z8dmm_freej": STUB_BASE + 0x110,
        "sen_dma_transfer": STUB_BASE + 0x120,
    }
    for addr in list(stubs.values()) + [ret_sentinel]:
        uc.mem_write(addr, struct.pack("<I", 0xD4200000))

    for r_off, r_type, r_sym, r_add in info["relas"]:
        target_va = ELF_BASE + r_off
        if r_type == R_AARCH64_RELATIVE:
            uc.mem_write(target_va, struct.pack("<Q", ELF_BASE + r_add))
        elif r_type in (R_AARCH64_GLOB_DAT, R_AARCH64_JUMP_SLOT):
            sname = info["sym_name"](r_sym)
            assert sname in stubs, f"unresolved symbol: {sname}"
            uc.mem_write(target_va, struct.pack("<Q", stubs[sname]))
        else:
            raise AssertionError(f"unsupported reloc {r_type}")

    init_va, init_sz = info["dyn"][DT_INIT_ARRAY], info["dyn"][DT_INIT_ARRAYSZ]
    ctor_addrs = [
        struct.unpack("<Q", uc.mem_read(ELF_BASE + init_va + i, 8))[0]
        for i in range(0, init_sz, 8)
    ]
    assert len(ctor_addrs) == 1

    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.reg_write(A64.UC_ARM64_REG_SP, STACK_BASE + STACK_SIZE - 0x100)

    dmm_mapped_va = 0x50000000
    dmm_is_mapped = False
    files = {}
    if existing_result is not None:
        files[RESULT_PATH] = bytearray(existing_result)
    next_fd = 3
    open_fds: dict[int, str] = {}
    dma_log: list[tuple] = []

    def read_cstr(va: int) -> str:
        out = bytearray()
        while True:
            b = uc.mem_read(va + len(out), 1)[0]
            if b == 0:
                return out.decode("utf-8", "replace")
            out.append(b)

    def hook_intr(emu, intno, _):
        nonlocal next_fd, dmm_is_mapped
        pc = emu.reg_read(A64.UC_ARM64_REG_PC)
        if pc == ret_sentinel:
            emu.emu_stop()
            return
        if pc == stubs["_Z9dmm_allocjPj"]:
            sz = emu.reg_read(A64.UC_ARM64_REG_X0) & 0xFFFFFFFF
            h_ptr = emu.reg_read(A64.UC_ARM64_REG_X1)
            if alloc_fail or sz > DMM_BUF_PAGES * 4096:
                emu.reg_write(A64.UC_ARM64_REG_X0, 0)
            else:
                emu.mem_write(h_ptr, struct.pack("<I", 0x1234))
                emu.reg_write(A64.UC_ARM64_REG_X0, DMM_PHYS_BASE)
            emu.reg_write(A64.UC_ARM64_REG_PC, emu.reg_read(A64.UC_ARM64_REG_X30))
            return
        if pc == stubs["_Z8dmm_freej"]:
            emu.reg_write(A64.UC_ARM64_REG_X0, 0)
            emu.reg_write(A64.UC_ARM64_REG_PC, emu.reg_read(A64.UC_ARM64_REG_X30))
            return
        if pc == stubs["sen_dma_transfer"]:
            direction = emu.reg_read(A64.UC_ARM64_REG_X0) & 0xFFFFFFFF
            src = emu.reg_read(A64.UC_ARM64_REG_X1)
            dst = emu.reg_read(A64.UC_ARM64_REG_X2)
            sz = emu.reg_read(A64.UC_ARM64_REG_X3) & 0xFFFFFFFF
            assert sz == 4096 and (sz & 63) == 0
            dma_log.append((direction, src, dst, sz))
            seq = len(dma_log) - 1
            if dma_fail_fn and dma_fail_fn(seq, direction, src, dst, sz):
                emu.reg_write(A64.UC_ARM64_REG_X0, 1)
                emu.reg_write(A64.UC_ARM64_REG_PC, emu.reg_read(A64.UC_ARM64_REG_X30))
                return
            if direction == 0:
                assert dst == DMM_PHYS_BASE
                page = bytearray(cp_pages[src])
                if read_corrupt_fn:
                    read_corrupt_fn(seq, src, page)
                emu.mem_write(dmm_mapped_va, bytes(page))
            elif direction == 1:
                assert src == DMM_PHYS_BASE
                cp_pages[dst][:] = bytes(emu.mem_read(dmm_mapped_va, 4096))
            else:
                raise AssertionError(f"bad DMA dir {direction}")
            emu.reg_write(A64.UC_ARM64_REG_X0, 0)
            emu.reg_write(A64.UC_ARM64_REG_PC, emu.reg_read(A64.UC_ARM64_REG_X30))
            return

        sc_num = emu.reg_read(A64.UC_ARM64_REG_X8)
        x0 = emu.reg_read(A64.UC_ARM64_REG_X0)
        x1 = emu.reg_read(A64.UC_ARM64_REG_X1)
        x2 = emu.reg_read(A64.UC_ARM64_REG_X2)
        x5 = emu.reg_read(A64.UC_ARM64_REG_X5)

        if sc_num == SC_OPENAT:
            path = read_cstr(x1)
            flags = x2
            if path == RESULT_PATH and (flags & 0x40) and (flags & 0x80) and path in files:
                emu.reg_write(A64.UC_ARM64_REG_X0, (-17) & 0xFFFFFFFFFFFFFFFF)
            else:
                fd = next_fd
                next_fd += 1
                open_fds[fd] = path
                if path == RESULT_PATH:
                    files[path] = bytearray()
                emu.reg_write(A64.UC_ARM64_REG_X0, fd)
        elif sc_num == SC_WRITE:
            data = bytes(emu.mem_read(x1, x2))
            files[open_fds[x0]].extend(data)
            emu.reg_write(A64.UC_ARM64_REG_X0, len(data))
        elif sc_num == SC_CLOSE:
            open_fds.pop(x0, None)
            emu.reg_write(A64.UC_ARM64_REG_X0, 0)
        elif sc_num == SC_GETEUID:
            emu.reg_write(A64.UC_ARM64_REG_X0, 0)
        elif sc_num == SC_MMAP:
            assert x5 == DMM_PHYS_BASE
            if not dmm_is_mapped:
                emu.mem_map(dmm_mapped_va, ((x1 + 0xFFF) & ~0xFFF))
                dmm_is_mapped = True
            emu.reg_write(A64.UC_ARM64_REG_X0, dmm_mapped_va)
        elif sc_num == SC_MUNMAP:
            emu.reg_write(A64.UC_ARM64_REG_X0, 0)
        else:
            raise AssertionError(f"unexpected syscall {sc_num}")

    uc.hook_add(UC_HOOK_INTR, hook_intr)
    uc.reg_write(A64.UC_ARM64_REG_X30, ret_sentinel)
    uc.emu_start(ctor_addrs[0], ret_sentinel, count=5000000)
    assert uc.reg_read(A64.UC_ARM64_REG_PC) == ret_sentinel

    res = bytes(files[RESULT_PATH]) if RESULT_PATH in files else None
    return res, cp_pages, dma_log


def make_pages(cp_bytes: bytes) -> dict[int, bytearray]:
    pages = {
        0x00483000: bytearray(cp_bytes[0x00483000 - CP_BASE : 0x00483000 - CP_BASE + 4096]),
        0x015FF000: bytearray(4096),
    }
    return pages


def verify_arm64_helpers(cp_bytes: bytes, design: dict) -> None:
    so_apply = (HERE / "libJit_zve10m2_vol_hstype_apply.so").read_bytes()
    so_putback = (HERE / "libJit_zve10m2_vol_hstype_putback.so").read_bytes()
    assert len(so_apply) < 65520 and len(so_putback) < 65520

    # 1. Apply on stock
    pages = make_pages(cp_bytes)
    stock_code = bytes(pages[0x00483000])
    res, pages, dmas = run_a64_helper(so_apply, pages)
    c = check_readcheck_contract(res, 41)
    assert c["outcome"] == "DONE"
    assert pages[0x015FF000][0x090:0x094] == b"\x00\x00\x00\x00", "0x015ff090 must stay untouched"
    assert pages[0x00483000][0x99C:0x9A0] == bytes.fromhex("0421002c")
    assert any(d[0] == 1 and d[2] == 0x00483000 for d in dmas)
    assert not any(d[0] == 1 and d[2] == 0x015FF000 for d in dmas)

    # 2. Idempotent apply
    res2, pages, dmas2 = run_a64_helper(so_apply, pages)
    assert check_readcheck_contract(res2, 41)["outcome"] == "NOTHING TO DO"
    assert not any(d[0] == 1 for d in dmas2)

    # 3. Bit-for-bit putback
    res3, pages, _ = run_a64_helper(so_putback, pages)
    assert check_readcheck_contract(res3, 42)["outcome"] == "DONE"
    assert bytes(pages[0x00483000]) == stock_code, "putback not bit-for-bit stock"

    # 4. Idempotent putback
    res4, pages, dmas4 = run_a64_helper(so_putback, pages)
    assert check_readcheck_contract(res4, 42)["outcome"] == "NOTHING TO DO"
    assert not any(d[0] == 1 for d in dmas4)

    # 5. Dirty NVRAM 0x015ff090 == 3 refused
    bad_nv = make_pages(cp_bytes)
    bad_nv[0x015FF000][0x090:0x094] = bytes.fromhex("03000000")
    res_nv, bad_nv, dmas_nv = run_a64_helper(so_apply, bad_nv)
    assert check_readcheck_contract(res_nv, 41)["outcome"] == "NOT DONE"
    assert "NVRAM untouched guard refused" in res_nv.decode()
    assert not any(d[0] == 1 for d in dmas_nv)

    # 6. Bad code anchor refused
    bad_ca = make_pages(cp_bytes)
    bad_ca[0x00483000][0x950] ^= 0xFF
    res_ca, _, dmas_ca = run_a64_helper(so_apply, bad_ca)
    assert check_readcheck_contract(res_ca, 41)["outcome"] == "NOT DONE"
    assert "code anchor guard refused" in res_ca.decode()
    assert not any(d[0] == 1 for d in dmas_ca)

    # 7. Foreign site bytes refused
    bad_site = make_pages(cp_bytes)
    bad_site[0x00483000][0x99C] = 0x99
    res_fs, _, dmas_fs = run_a64_helper(so_apply, bad_site)
    assert check_readcheck_contract(res_fs, 41)["outcome"] == "NOT DONE"
    assert not any(d[0] == 1 for d in dmas_fs)

    # 8. O_EXCL existing readcheck_result.txt -> zero side effects
    excl_pages = make_pages(cp_bytes)
    res_ex, excl_pages, dmas_ex = run_a64_helper(so_apply, excl_pages, existing_result=b"already")
    assert res_ex == b"already" and len(dmas_ex) == 0

    # 9. DMA write failure & readback mismatch -> rollback restores bit-for-bit stock
    rb_pages = make_pages(cp_bytes)
    res_wf, rb_pages, _ = run_a64_helper(
        so_apply, rb_pages, dma_fail_fn=lambda seq, d, src, dst, sz: d == 1 and seq == 5
    )
    assert check_readcheck_contract(res_wf, 41)["outcome"] == "NOT DONE"
    assert bytes(rb_pages[0x00483000]) == stock_code

    rb_pages2 = make_pages(cp_bytes)
    res_rb, rb_pages2, _ = run_a64_helper(
        so_apply,
        rb_pages2,
        read_corrupt_fn=lambda seq, src, pg: pg.__setitem__(0x99C, 0xFF) if seq == 6 else None,
    )
    assert check_readcheck_contract(res_rb, 41)["outcome"] == "NOT DONE"
    assert bytes(rb_pages2[0x00483000]) == stock_code

    print(
        "[PASS] ARM64 .so Unicorn: 10/10 cases passed (apply, idempotent, bit-for-bit putback, "
        "0x015ff090!=0 guard, 16B code-anchor guard, foreign site guard, O_EXCL, DMA fail/readback rollback)"
    )


def verify_reproducibility() -> None:
    with tempfile.TemporaryDirectory(prefix="zv_vol_hstype_repro_") as tmp:
        b1 = Path(tmp) / "b1"
        b2 = Path(tmp) / "b2"
        subprocess.run(["sh", str(HERE / "build.sh"), str(b1)], check=True)
        subprocess.run(["sh", str(HERE / "build.sh"), str(b2)], check=True)
        for name in ("libJit_zve10m2_vol_hstype_apply.so", "libJit_zve10m2_vol_hstype_putback.so"):
            h_comm = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            h1 = hashlib.sha256((b1 / name).read_bytes()).hexdigest()
            h2 = hashlib.sha256((b2 / name).read_bytes()).hexdigest()
            assert h_comm == h1 == h2, f"reproducibility mismatch for {name}: {h_comm} vs {h1} vs {h2}"
    print("[PASS] 2-build reproducibility: both .so helpers match committed SHA-256 byte-for-byte")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cpapp", help="Path to ZV-E10 II 1.02 cpapp-b.bin")
    args = ap.parse_args()

    cp_path = find_cpapp(args.cpapp)
    cp_bytes = cp_path.read_bytes()
    design = json.loads((HERE / "volatile_hstype_zve10m2_102.json").read_text(encoding="utf-8"))

    verify_firmware_and_design(cp_bytes, design)
    verify_arm32_unicorn(cp_bytes, design)
    verify_arm64_helpers(cp_bytes, design)
    verify_reproducibility()
    return 0


if __name__ == "__main__":
    sys.exit(main())
