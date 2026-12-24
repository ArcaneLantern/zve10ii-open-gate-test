# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 jeromykovatana (contributor; see NOTICE)
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Offline ELF64 AArch64 and dual-CPU ARM64->ARM32 Thumb Unicorn tests for R16/R17 and P16/P17.

Changed by Arcane Lantern for kit 0.5 (24 December 2026): the step P16 is withdrawn, so the plan test expects its refusal and one more test covers the
runner. The tests of P16's library stay: they show what it did, and that P17 undoes it.
"""
import hashlib
import json
import os
import struct
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
CT6 = HERE.parent
TOOLS = HERE.parents[2]
REPO = HERE.parents[4]
DES = TOOLS / "modding/designs"
sys.path.insert(0, str(CT6))
sys.path.insert(0, str(CT6.parent / "CT1_usb_first_contact"))
import zve10m2_apply as za  # noqa: E402
import zve10m2_run as zr  # noqa: E402

try:
    from unicorn import (
        Uc,
        UcError,
        UC_ARCH_ARM,
        UC_ARCH_ARM64,
        UC_HOOK_CODE,
        UC_HOOK_INTR,
        UC_HOOK_MEM_WRITE_UNMAPPED,
        UC_MODE_ARM,
        UC_MODE_THUMB,
    )
    from unicorn import arm64_const as R64
    from unicorn import arm_const as R32
    HAS_UNICORN = True
except Exception:
    HAS_UNICORN = False

CP_BASE = 0x108000
CP_HI = 0x10000000
CPAPP_SHA256 = "99a1d5ac2f1c873cb560cdb8983c9f001fcdf3efbc1f0b68a323fbfb86f7331c"
RESULT_PATH = "/tmp_wbshd/readcheck_result.txt"
LIB_MAX = 65520

MODES = (0x830, 0x890, 0x880, 0x8D0, 0x8C0)
MODE_INDICES = {0x830: 2, 0x890: 4, 0x880: 5, 0x8D0: 6, 0x8C0: 7}
IMAGER = 0x1459C00
IMAGER_PTR = 0x1500000
POBJ = 0x1500800
RECORDS_BASE = 0x21A7E44
REC_SIZE = 0x170
POBJ_FIELDS = {
    0x00: 0xD5CE58,
    0x04: 31,
    0x08: 0xD5BB48,
    0x0C: 0,
    0x10: RECORDS_BASE,
    0x14: 0xD5BBC4,
    0x18: 0xE54B8A,
    0x1C: 0xD5CAC8,
    0x20: 0xE554C2,
    0x24: 0xD5BE30,
    0x28: 0xD5C194,
    0x2C: 0xD5C308,
    0x30: 0xD5C308 + 0x2E8,
    0x34: 0xE54B8E,
    0x38: 0xE55028,
    0x3C: 0xD5C8D8,
    0x40: 0xD5CE2C,
    0x44: 0xE55674,
}


def find_cpapp():
    """Locate ZV-E10 II 1.02 cpapp-b.bin via env var or repo-relative firmware directories."""
    candidates = []
    if os.environ.get("ZVE10M2_CPAPP"):
        candidates.append(Path(os.environ["ZVE10M2_CPAPP"]))
    candidates.extend([
        REPO.parent / "firmwares/zve10ii/ghidra_targets/cpapp-b.bin",
        REPO.parent / "firmwares/zve10ii/extracted/nflasha8_cp/cpapp-b.bin",
        (TOOLS / "../../../firmwares/zve10ii/ghidra_targets/cpapp-b.bin").resolve(),
        TOOLS / "work/extracted/zve10m2_102/0700_part_image/dev/nflasha8/cpapp-b.bin",
    ])
    for p in candidates:
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == CPAPP_SHA256:
            return p
    return None


CPAPP_PATH = find_cpapp()


def load_design(name):
    return json.loads((DES / f"{name}.json").read_text(encoding="utf8"))


def parse_elf64_aarch64(blob):
    """Minimal ELF64 AArch64 shared-object parser for PT_LOAD, dynamic table, relocations, and init_array."""
    assert blob[:4] == b"\x7fELF" and blob[4] == 2 and blob[5] == 1
    assert struct.unpack_from("<H", blob, 18)[0] == 183
    e_phoff = struct.unpack_from("<Q", blob, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", blob, 54)
    loads, dyn = [], {}
    for i in range(e_phnum):
        p_type, p_flags, p_off, p_vaddr, _, p_filesz, p_memsz, _ = struct.unpack_from(
            "<IIQQQQQQ", blob, e_phoff + i * e_phentsize
        )
        if p_type == 1:
            loads.append((p_off, p_vaddr, p_filesz, p_memsz, p_flags))
        elif p_type == 2:
            for o in range(0, p_filesz, 16):
                tag, val = struct.unpack_from("<qQ", blob, p_off + o)
                if tag == 0:
                    break
                dyn.setdefault(tag, []).append(val)

    def va_off(va):
        for p_off, p_vaddr, p_filesz, _, _ in loads:
            if p_vaddr <= va < p_vaddr + p_filesz:
                return p_off + (va - p_vaddr)
        raise KeyError(hex(va))

    strtab = va_off(dyn[5][0])
    symtab = va_off(dyn[6][0])

    def cstr(idx):
        return blob[strtab + idx:blob.index(0, strtab + idx)].decode("ascii")

    relas = []
    for tag_addr, tag_sz in ((7, 8), (23, 2)):
        if tag_addr not in dyn:
            continue
        roff, rsz = va_off(dyn[tag_addr][0]), dyn[tag_sz][0]
        for o in range(0, rsz, 24):
            r_off, r_info, r_add = struct.unpack_from("<QQq", blob, roff + o)
            rtype, rsym = r_info & 0xFFFFFFFF, r_info >> 32
            name = cstr(struct.unpack_from("<I", blob, symtab + rsym * 24)[0]) if rsym else None
            relas.append((r_off, rtype, r_add, name))
    return {
        "loads": loads,
        "needed": [cstr(x) for x in dyn.get(1, [])],
        "soname": [cstr(x) for x in dyn.get(14, [])],
        "relas": relas,
        "init_va": dyn[25][0],
        "init_sz": dyn[27][0],
    }


class CoprocMem:
    """Sparse page-backed coprocessor RAM (real cpapp-b.bin or synthetic fallback pages)."""

    def __init__(self, image=b""):
        self.image = image
        self.pages = {}

    def page(self, addr):
        base = addr & ~0xFFF
        if base not in self.pages:
            buf = bytearray(4096)
            if self.image and CP_BASE <= base < CP_BASE + len(self.image):
                chunk = self.image[base - CP_BASE:base - CP_BASE + 4096]
                buf[:len(chunk)] = chunk
            self.pages[base] = buf
        return self.pages[base]

    def read(self, addr, length):
        return bytes(self.page(addr + k)[(addr + k) & 0xFFF] for k in range(length))

    def write(self, addr, data):
        for k, b in enumerate(data):
            self.page(addr + k)[(addr + k) & 0xFFF] = b

    def seed_design(self, design_name, applied=False):
        """Populate site and guard bytes so tests run even without cpapp-b.bin in CI."""
        d = load_design(design_name)
        for g in d["guards"]:
            self.write(int(g["ram_address"], 16), bytes.fromhex(g["bytes"]))
        for s in d["sites"]:
            self.write(
                int(s["ram_address"], 16),
                bytes.fromhex(s["new"] if applied else s["old"]),
            )


def run_write_lib(lib_bytes, mem, existing_result=None, drop_write_idx=None, fail_write_idx=None):
    """Run an ELF64 AArch64 level-16/17 write library in Unicorn against CoprocMem."""
    assert HAS_UNICORN, "unicorn is required"
    elf = parse_elf64_aarch64(lib_bytes)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)

    load_base = 0x10000000
    stub_base = 0x20000000
    stack_top = 0x30000000
    ret_addr = 0x40000000
    mmap_next = [0x50000000]
    buf_phys = 0x420000000
    buf_handle = 0x1234

    hi = max(va + ms for _, va, _, ms, _ in elf["loads"])
    img_span = ((hi + 0xFFF) & ~0xFFF) + 0x1000
    uc.mem_map(load_base, img_span)
    for p_off, p_vaddr, p_filesz, _, _ in elf["loads"]:
        uc.mem_write(load_base + p_vaddr, lib_bytes[p_off:p_off + p_filesz])

    uc.mem_map(stub_base, 0x1000)
    uc.mem_write(stub_base, b"\x1f\x20\x03\xd5" * 1024)
    uc.mem_map(stack_top - 0x20000, 0x20000)
    uc.mem_map(ret_addr, 0x1000)

    imports = {}
    slot = 0
    for r_off, rtype, r_add, name in elf["relas"]:
        if rtype == 1027:
            uc.mem_write(load_base + r_off, struct.pack("<Q", load_base + r_add))
        elif rtype in (1025, 1026):
            addr = stub_base + 4 * slot
            slot += 1
            imports[addr] = name
            uc.mem_write(load_base + r_off, struct.pack("<Q", addr))
        else:
            raise AssertionError(f"unexpected relocation type {rtype}")

    files = {"/dev/mem": b""}
    if existing_result is not None:
        files[RESULT_PATH] = existing_result

    fds = {}
    next_fd = [10]
    writes = {}
    buf_va = [None]
    dma_calls = []
    dma_writes = []
    errors = []

    def read_cstr(ptr):
        out = bytearray()
        while len(out) < 512:
            b = bytes(uc.mem_read(ptr + len(out), 1))
            if b == b"\x00":
                break
            out += b
        return out.decode("utf8", "replace")

    def on_svc(u, intno, _):
        if intno != 2:
            errors.append(f"unexpected interrupt {intno}")
            u.emu_stop()
            return
        nr = u.reg_read(R64.UC_ARM64_REG_X8)
        a0 = u.reg_read(R64.UC_ARM64_REG_X0)
        a1 = u.reg_read(R64.UC_ARM64_REG_X1)
        a2 = u.reg_read(R64.UC_ARM64_REG_X2)
        a4 = u.reg_read(R64.UC_ARM64_REG_X4)
        a5 = u.reg_read(R64.UC_ARM64_REG_X5)
        ret = -1
        if nr == 56:  # openat
            path = read_cstr(a1)
            if path == "/dev/mem":
                fd = next_fd[0]
                next_fd[0] += 1
                fds[fd] = ("devmem", path, 0)
                ret = fd
            elif a2 & 3:
                if path != RESULT_PATH:
                    errors.append(f"forbidden write open {path}")
                    u.emu_stop()
                    return
                if path in files:
                    ret = -17
                else:
                    fd = next_fd[0]
                    next_fd[0] += 1
                    writes[path] = bytearray()
                    fds[fd] = ("write", path, 0)
                    ret = fd
            elif path in files:
                fd = next_fd[0]
                next_fd[0] += 1
                fds[fd] = ("read", path, 0)
                ret = fd
            else:
                ret = -2
        elif nr == 57:  # close
            fds.pop(a0, None)
            ret = 0
        elif nr == 63:  # read
            ent = fds.get(a0)
            if ent and ent[0] == "read":
                _, path, pos = ent
                chunk = files[path][pos:pos + a2]
                if chunk:
                    u.mem_write(a1, chunk)
                fds[a0] = ("read", path, pos + len(chunk))
                ret = len(chunk)
            else:
                ret = -9
        elif nr == 64:  # write
            ent = fds.get(a0)
            if ent and ent[0] == "write":
                _, path, _ = ent
                data = bytes(u.mem_read(a1, a2))
                writes[path] += data
                ret = len(data)
            else:
                errors.append(f"write to non-result fd {a0}")
                u.emu_stop()
                return
        elif nr == 222:  # mmap
            length, prot, fd, off = a1, a2, a4, a5
            ent = fds.get(fd)
            if not ent or ent[1] != "/dev/mem":
                errors.append(f"mmap on unexpected fd {ent}")
                u.emu_stop()
                return
            if off != (buf_phys & ~0xFFF) or (prot & 3) != 3:
                errors.append(f"unexpected mmap off={off:#x} prot={prot:#x}")
                u.emu_stop()
                return
            va = mmap_next[0]
            span = (length + 0xFFF) & ~0xFFF
            mmap_next[0] += span + 0x1000
            u.mem_map(va, span)
            buf_va[0] = va + (buf_phys & 0xFFF)
            ret = va
        elif nr == 215:  # munmap
            ret = 0
        elif nr == 175:  # geteuid
            ret = 0
        else:
            errors.append(f"unexpected syscall {nr}")
            u.emu_stop()
            return
        u.reg_write(R64.UC_ARM64_REG_X0, ret & 0xFFFFFFFFFFFFFFFF)

    def on_code(u, addr, _size, _):
        if addr == ret_addr:
            u.emu_stop()
            return
        name = imports.get(addr)
        if not name:
            return
        ret = 0
        if name == "_Z9dmm_allocjPj":
            sz = u.reg_read(R64.UC_ARM64_REG_X0) & 0xFFFFFFFF
            hptr = u.reg_read(R64.UC_ARM64_REG_X1)
            if sz != 4096:
                errors.append(f"unexpected dmm_alloc size {sz}")
            u.mem_write(hptr, struct.pack("<I", buf_handle))
            ret = buf_phys
        elif name == "_Z8dmm_freej":
            if (u.reg_read(R64.UC_ARM64_REG_X0) & 0xFFFFFFFF) != buf_handle:
                errors.append("unexpected dmm_free handle")
        elif name == "sen_dma_transfer":
            direction = u.reg_read(R64.UC_ARM64_REG_X0) & 0xFFFFFFFF
            src = u.reg_read(R64.UC_ARM64_REG_X1)
            dst = u.reg_read(R64.UC_ARM64_REG_X2)
            length = u.reg_read(R64.UC_ARM64_REG_X3) & 0xFFFFFFFF
            dma_calls.append((direction, src, dst, length))
            cp_addr = src if direction == 0 else dst
            host_addr = dst if direction == 0 else src
            if (
                direction not in (0, 1)
                or host_addr != buf_phys
                or (cp_addr & 63)
                or (length & 63)
                or not (0 < length <= 4096)
                or cp_addr < CP_BASE
                or cp_addr + length > CP_HI
            ):
                errors.append(
                    f"invalid dma transfer dir={direction} src={src:#x} dst={dst:#x} len={length}"
                )
                u.emu_stop()
                return
            if direction == 0:
                u.mem_write(buf_va[0], mem.read(cp_addr, length))
                ret = 0
            else:
                w_idx = len(dma_writes)
                payload = bytes(u.mem_read(buf_va[0], length))
                dma_writes.append((cp_addr, payload))
                if fail_write_idx is not None and w_idx == fail_write_idx:
                    ret = 1
                elif drop_write_idx is not None and w_idx == drop_write_idx:
                    ret = 0  # lost write: transfer claims 0 but RAM is unchanged
                else:
                    mem.write(cp_addr, payload)
                    ret = 0
        else:
            errors.append(f"unexpected import {name}")
            u.emu_stop()
            return
        u.reg_write(R64.UC_ARM64_REG_X0, ret)
        u.reg_write(R64.UC_ARM64_REG_PC, u.reg_read(R64.UC_ARM64_REG_X30))

    uc.hook_add(UC_HOOK_INTR, on_svc)
    uc.hook_add(UC_HOOK_CODE, on_code, begin=stub_base, end=stub_base + 0xFFF)
    uc.hook_add(UC_HOOK_CODE, on_code, begin=ret_addr, end=ret_addr + 4)

    assert elf["init_sz"] == 8
    ctor = struct.unpack("<Q", bytes(uc.mem_read(load_base + elf["init_va"], 8)))[0]
    uc.reg_write(R64.UC_ARM64_REG_SP, stack_top - 0x1000)
    uc.reg_write(R64.UC_ARM64_REG_X30, ret_addr)
    uc.emu_start(ctor, ret_addr, count=200_000_000)
    if not errors and uc.reg_read(R64.UC_ARM64_REG_PC) != ret_addr:
        errors.append("constructor did not return")
    return {
        "errors": errors,
        "text": writes.get(RESULT_PATH, b"").decode("utf8", "replace"),
        "writes": writes,
        "dma_calls": dma_calls,
        "dma_writes": dma_writes,
    }


def _arm32_setup_image(mem):
    """Map coprocessor 0x100000..0x2400000 into ARM32 Thumb Unicorn, syncing mem.pages."""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    try:
        uc.ctl_set_cpu_model(R32.UC_CPU_ARM_CORTEX_A15)
    except Exception:
        pass
    map_lo, map_hi = 0x100000, 0x2400000
    uc.mem_map(map_lo, map_hi - map_lo)
    uc.mem_write(CP_BASE, mem.image)
    for page_base, page_bytes in mem.pages.items():
        if map_lo <= page_base < map_hi:
            uc.mem_write(page_base, bytes(page_bytes))
    uc.reg_write(R32.UC_ARM_REG_C1_C0_2, uc.reg_read(R32.UC_ARM_REG_C1_C0_2) | (0xF << 20))
    uc.reg_write(R32.UC_ARM_REG_FPEXC, 0x40000000)
    return uc


def _thumb_bx_lr(uc, addr, ret_val=None):
    if ret_val is not None:
        # movs r0, #imm; bx lr (for small immediate) or movw r0, #imm; bx lr
        code = struct.pack("<HH", 0x2000 | (ret_val & 0xFF), 0x4770)
    else:
        code = b"\x70\x47"
    uc.mem_write(addr, code)


class TestZve10m2KeepRecPlanAndPins(unittest.TestCase):
    def test_pins_and_elf_metadata(self):
        for step in ("R16", "R17", "P16", "P17"):
            self.assertIn(step, zr.WRITE_STEPS)
            name, sha, _ = zr.WRITE_STEPS[step]
            blob = (HERE / name).read_bytes()
            self.assertLessEqual(len(blob), LIB_MAX)
            self.assertEqual(hashlib.sha256(blob).hexdigest(), sha)
            elf = parse_elf64_aarch64(blob)
            self.assertEqual(elf["needed"], ["libsencore.so"])
            self.assertEqual(elf["soname"], ["libJit.so"])
            imports = sorted(n for _, t, _, n in elf["relas"] if t in (1025, 1026))
            self.assertEqual(imports, ["_Z8dmm_freej", "_Z9dmm_allocjPj", "sen_dma_transfer"])

    def test_apply_plan_keep_records_and_no_vdseq_panic(self):
        mk = lambda what, **kw: types.SimpleNamespace(
            what=what,
            no_screen=kw.get("no_screen", False),
            no_meta=kw.get("no_meta", False),
            a6700_window=kw.get("a6700_window", False),
            dsq_menu=kw.get("dsq_menu", False),
            keep_records=kw.get("keep_records", False),
            no_vdseq_panic=kw.get("no_vdseq_panic", False),
        )
        # Default plans remain unchanged
        self.assertEqual(za.plan(mk("apply")), ("L13", "L5", "L16", "L19", "S16"))
        self.assertEqual(za.plan(mk("putback")), ("S17", "L20", "L17", "L6", "L14"))
        self.assertEqual(za.plan(mk("apply57")), ("L13", "L5", "K16", "K19", "S16"))
        self.assertEqual(za.plan(mk("putback57")), ("S17", "K20", "K17", "L6", "L14", "UC16"))      # kit 0.4: UC16 clears the saved unit-count byte, last
        self.assertEqual(za.plan(mk("test1")), ("L13", "L5"))
        self.assertEqual(za.plan(mk("test2")), ("L13", "L5", "L16"))

        # --keep-records places R16 right after L5/W5 and R17 right before L6/W6
        self.assertEqual(za.plan(mk("apply", keep_records=True)), ("L13", "L5", "R16", "L16", "L19", "S16"))
        self.assertEqual(za.plan(mk("apply", keep_records=True, a6700_window=True)), ("L13", "W5", "R16", "L16", "L19", "S16"))
        self.assertEqual(za.plan(mk("apply", keep_records=True, dsq_menu=True)), ("L13", "L5", "R16", "L16", "L19", "S16", "U37"))
        self.assertEqual(za.plan(mk("putback", keep_records=True)), ("S17", "L20", "L17", "R17", "L6", "L14"))
        self.assertEqual(za.plan(mk("putback57", keep_records=True, a6700_window=True)), ("S17", "K20", "K17", "R17", "W6", "L14", "UC16"))
        self.assertEqual(za.plan(mk("test1", keep_records=True)), ("L13", "L5", "R16"))

        # kit 0.5: P16 is withdrawn. --no-vdseq-panic is refused on apply/test forms; it still prepends P17 on putback
        for what in ("apply", "apply57", "test1", "test2"):
            for keep in (False, True):
                with self.assertRaisesRegex(SystemExit, "withdrawn in kit 0.5.*Nothing was sent"):
                    za.plan(mk(what, keep_records=keep, no_vdseq_panic=True))
        self.assertEqual(za.plan(mk("putback", no_vdseq_panic=True)), ("P17", "S17", "L20", "L17", "L6", "L14"))
        self.assertEqual(za.plan(mk("putback", keep_records=True, no_vdseq_panic=True)), ("P17", "S17", "L20", "L17", "R17", "L6", "L14"))
        self.assertEqual(za.plan(mk("putback57", no_vdseq_panic=True)), ("P17", "S17", "K20", "K17", "L6", "L14", "UC16"))

        for bad_what in ("screen", "screen-putback"):
            with self.assertRaises(SystemExit):
                za.plan(mk(bad_what, keep_records=True))
            with self.assertRaises(SystemExit):
                za.plan(mk(bad_what, no_vdseq_panic=True))

    def test_p16_is_withdrawn_from_the_runner(self):
        """Kit 0.5: a live run of P16 is refused before a session or a connection is opened; P17 is not withdrawn."""
        opened = []
        service = types.ModuleType("ct1_stage2_service")
        service.connect = lambda *a, **kw: opened.append("connect")
        for more in ([], ["--writes-memory"], ["--remove-only"]):
            argv = ["zve10m2_run.py", "P16", "--go", "--firmware-shown", "1.02"] + more
            with mock.patch.object(sys, "argv", argv), mock.patch.dict(sys.modules, {"ct1_stage2_service": service}), \
                    mock.patch.object(zr.c, "Session", side_effect=lambda *a, **kw: opened.append("session")):
                with self.assertRaisesRegex(SystemExit, "P16 was withdrawn in kit 0.5.*Nothing was sent"):
                    zr.main()
        self.assertEqual(opened, [])
        self.assertEqual(set(zr.WITHDRAWN), {"P16"})
        self.assertIn(zr.WRITE_STEPS["P16"][1], zr.known_libs())      # a library that an earlier kit left on the camera is still recognised


@unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
class TestZve10m2KeepRecSo(unittest.TestCase):
    PAIRS = (
        ("keeprec_zve10m2_v1", "R16", "R17"),
        ("novdpanic_zve10m2_v1", "P16", "P17"),
    )

    def _fresh_mem(self, design_name):
        img = CPAPP_PATH.read_bytes() if CPAPP_PATH else b""
        mem = CoprocMem(img)
        mem.seed_design(design_name, applied=False)
        return mem

    def test_apply_idempotent_putback_and_stock_putback(self):
        for design_name, s_apply, s_back in self.PAIRS:
            d = load_design(design_name)
            site_addr = int(d["sites"][0]["ram_address"], 16)
            old_bytes = bytes.fromhex(d["sites"][0]["old"])
            new_bytes = bytes.fromhex(d["sites"][0]["new"])
            lib_apply = (HERE / zr.WRITE_STEPS[s_apply][0]).read_bytes()
            lib_back = (HERE / zr.WRITE_STEPS[s_back][0]).read_bytes()

            # 1. Putback on stock -> NOTHING TO DO, 0 DMA writes
            mem = self._fresh_mem(design_name)
            r = run_write_lib(lib_back, mem)
            self.assertEqual(r["errors"], [])
            self.assertIn("NOTHING TO DO", r["text"])
            self.assertEqual(r["dma_writes"], [])
            self.assertEqual(mem.read(site_addr, 4), old_bytes)

            # 2. Apply on stock -> DONE, exact 4 bytes changed, 64-byte DMA alignment
            r = run_write_lib(lib_apply, mem)
            self.assertEqual(r["errors"], [])
            self.assertIn("DONE: ", r["text"])
            self.assertEqual(len(r["dma_writes"]), 1)
            w_addr, w_line = r["dma_writes"][0]
            self.assertEqual(w_addr, site_addr & ~63)
            self.assertEqual(len(w_line), 64)
            self.assertEqual(mem.read(site_addr, 4), new_bytes)

            # 3. Apply again -> NOTHING TO DO, 0 DMA writes
            r = run_write_lib(lib_apply, mem)
            self.assertEqual(r["errors"], [])
            self.assertIn("NOTHING TO DO", r["text"])
            self.assertEqual(r["dma_writes"], [])
            self.assertEqual(mem.read(site_addr, 4), new_bytes)

            # 4. Putback -> DONE, exact 4 bytes restored to stock
            r = run_write_lib(lib_back, mem)
            self.assertEqual(r["errors"], [])
            self.assertIn("DONE: ", r["text"])
            self.assertEqual(len(r["dma_writes"]), 1)
            self.assertEqual(mem.read(site_addr, 4), old_bytes)

            # 5. Existing result path -> noop, 0 DMA calls
            r = run_write_lib(lib_apply, mem, existing_result=b"already\n")
            self.assertEqual(r["errors"], [])
            self.assertEqual(r["writes"], {})
            self.assertEqual(r["dma_calls"], [])

    def test_guards_foreign_bytes_and_lost_write_undo(self):
        for design_name, s_apply, s_back in self.PAIRS:
            d = load_design(design_name)
            site_addr = int(d["sites"][0]["ram_address"], 16)
            old_bytes = bytes.fromhex(d["sites"][0]["old"])
            new_bytes = bytes.fromhex(d["sites"][0]["new"])
            lib_apply = (HERE / zr.WRITE_STEPS[s_apply][0]).read_bytes()
            lib_back = (HERE / zr.WRITE_STEPS[s_back][0]).read_bytes()

            # Flip every guard byte one by one: both apply and putback must refuse with 0 DMA writes
            for g in d["guards"]:
                ga = int(g["ram_address"], 16)
                gb = bytes.fromhex(g["bytes"])
                for off in range(len(gb)):
                    mem = self._fresh_mem(design_name)
                    mem.write(ga + off, bytes([gb[off] ^ 0x01]))
                    for lb in (lib_apply, lib_back):
                        r = run_write_lib(lb, mem)
                        self.assertEqual(r["errors"], [])
                        self.assertIn("nothing is written", r["text"])
                        self.assertEqual(r["dma_writes"], [])
                        self.assertEqual(mem.read(site_addr, 4), old_bytes)

            # Foreign site bytes: both apply and putback must refuse with 0 DMA writes
            mem = self._fresh_mem(design_name)
            mem.write(site_addr, b"\xDE\xAD\xBE\xEF")
            for lb in (lib_apply, lib_back):
                r = run_write_lib(lb, mem)
                self.assertEqual(r["errors"], [])
                self.assertIn("nothing is written", r["text"])
                self.assertEqual(r["dma_writes"], [])
                self.assertEqual(mem.read(site_addr, 4), b"\xDE\xAD\xBE\xEF")

            # Lost write (silent drop on apply, then DMA error on apply): clean undo restores stock
            for kw in ({"drop_write_idx": 0}, {"fail_write_idx": 0}):
                mem = self._fresh_mem(design_name)
                r = run_write_lib(lib_apply, mem, **kw)
                self.assertEqual(r["errors"], [])
                self.assertIn("NOT DONE: ", r["text"])
                self.assertEqual(mem.read(site_addr, 4), old_bytes)

            # Lost write on putback: clean undo restores target bytes
            for kw in ({"drop_write_idx": 0}, {"fail_write_idx": 0}):
                mem = self._fresh_mem(design_name)
                mem.write(site_addr, new_bytes)
                r = run_write_lib(lib_back, mem, **kw)
                self.assertEqual(r["errors"], [])
                self.assertIn("NOT DONE: ", r["text"])
                self.assertEqual(mem.read(site_addr, 4), new_bytes)


@unittest.skipUnless(HAS_UNICORN and CPAPP_PATH is not None, "unicorn or cpapp-b.bin unavailable")
class TestZve10m2KeepRecIntegration(unittest.TestCase):
    """Dual-CPU ARM64 (.so via DMA) -> ARM32 Thumb (real cpapp-b.bin execution) tests."""

    def _run_mode_switch(self, mem, mode, seed_record):
        """Invoke 0x0091e284 -> 0x00921ac0 -> 0x009219fa in ARM32 Thumb Unicorn."""
        uc = _arm32_setup_image(mem)
        stack_top = 0x2200000
        ret_addr = 0x2300000
        mode_arg_addr = 0x1501000
        idx = MODE_INDICES[mode]
        rec_addr = RECORDS_BASE + idx * REC_SIZE

        # Populate imager configuration block at IMAGER + 0x554 using firmware init block
        uc.reg_write(R32.UC_ARM_REG_R4, IMAGER)
        uc.reg_write(R32.UC_ARM_REG_R5, 1)
        uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
        uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
        uc.emu_start(0x00920578 | 1, 0x009206AE, count=200_000)

        # Imager object + pointer
        uc.mem_write(IMAGER_PTR, struct.pack("<I", IMAGER))
        uc.mem_write(IMAGER, struct.pack("<I", 0x00D5B9FC))
        uc.mem_write(IMAGER + 0x67F, bytes([0x5A]))
        uc.mem_write(IMAGER + 0x69C, struct.pack("<I", POBJ))
        # Parameter object fields
        for off, val in POBJ_FIELDS.items():
            uc.mem_write(POBJ + off, struct.pack("<I", val))
        # Seed L5/W5 stored_record and set active mode slot at 0x01164930 + 0xd4
        uc.mem_write(rec_addr, seed_record)
        uc.mem_write(0x01164930 + 0xD4, struct.pack("<H", mode))
        uc.mem_write(mode_arg_addr, struct.pack("<I", mode))
        # Stub log prints
        _thumb_bx_lr(uc, 0x00AD79B8, 0)
        _thumb_bx_lr(uc, 0x00BAE9EC, 0)

        hits = {"stub_ret0": 0, "calc": 0}

        def on_code(u, addr, _sz, _):
            if addr == 0x00136294:
                hits["stub_ret0"] += 1
            elif addr == 0x0035C6BC:
                hits["calc"] += 1

        uc.hook_add(UC_HOOK_CODE, on_code, begin=0x00136294, end=0x00136296)
        uc.hook_add(UC_HOOK_CODE, on_code, begin=0x0035C6BC, end=0x0035C6BE)

        uc.reg_write(R32.UC_ARM_REG_R0, IMAGER_PTR)
        uc.reg_write(R32.UC_ARM_REG_R1, 0)
        uc.reg_write(R32.UC_ARM_REG_R2, mode_arg_addr)
        uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
        uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
        uc.emu_start(0x0091E284 | 1, ret_addr, count=2_000_000)

        return {
            "sp": uc.reg_read(R32.UC_ARM_REG_SP),
            "stack_top": stack_top,
            "r0": uc.reg_read(R32.UC_ARM_REG_R0),
            "record": bytes(uc.mem_read(rec_addr, REC_SIZE)),
            "hits": hits,
        }

    def test_r16_preserves_l5_and_w5_stored_records_across_all_5_modes(self):
        img = CPAPP_PATH.read_bytes()
        r16_so = (HERE / zr.WRITE_STEPS["R16"][0]).read_bytes()
        r17_so = (HERE / zr.WRITE_STEPS["R17"][0]).read_bytes()

        for design_name in ("ogsq_zve10m2_v1", "ogsqa_zve10m2_v1"):
            srs = load_design(design_name)["stored_records"]
            mem = CoprocMem(img)

            # Unpatched: stock calc 0x0035c6bc runs and overwrites L5/W5 stored_record
            seed_0 = bytes.fromhex(srs["0x830"]["ntsc"]["design"])
            res_stock = self._run_mode_switch(mem, 0x830, seed_0)
            self.assertEqual(res_stock["sp"], res_stock["stack_top"])
            self.assertEqual(res_stock["hits"]["stub_ret0"], 0)
            self.assertGreater(res_stock["hits"]["calc"], 0)
            self.assertNotEqual(res_stock["record"][:0x118], seed_0[:0x118])

            # Patch via R16.so in ARM64 Unicorn
            res_r16 = run_write_lib(r16_so, mem)
            self.assertEqual(res_r16["errors"], [])
            self.assertIn("DONE: ", res_r16["text"])

            # Across all 5 4K modes in both NTSC and PAL: 0x00136294 runs, SP balanced, [r4+0x118]=0x5a, L5/W5 bytes preserved
            for region in ("ntsc", "pal"):
                for mode in MODES:
                    seed = bytes.fromhex(srs[hex(mode)][region]["design"])
                    res = self._run_mode_switch(mem, mode, seed)
                    self.assertEqual(res["sp"], res["stack_top"], f"SP imbalance for {design_name} {region} {hex(mode)}")
                    self.assertGreater(res["hits"]["stub_ret0"], 0, f"0x00136294 not hit for {region} {hex(mode)}")
                    self.assertEqual(res["hits"]["calc"], 0, f"calc ran unexpectedly for {region} {hex(mode)}")
                    self.assertEqual(res["record"][0x118], 0x5A)
                    self.assertEqual(res["record"][:0x118], seed[:0x118])
                    self.assertEqual(res["record"][0x119:], seed[0x119:])

            # Path 2 (pobj->vt[+0x08] = 0x0092201e, 31-mode GParam Calc loop called by 0x0035d034):
            # R16 intercepts all 31 vt[+0x10] calls and keeps all 5 4K stored_records intact.
            uc = _arm32_setup_image(mem)
            stack_top, ret_addr = 0x2200000, 0x2300000
            for off, val in POBJ_FIELDS.items():
                uc.mem_write(POBJ + off, struct.pack("<I", val))
            seeds = {}
            for mode in MODES:
                s = bytes.fromhex(srs[hex(mode)]["ntsc"]["design"])
                seeds[mode] = s
                uc.mem_write(RECORDS_BASE + MODE_INDICES[mode] * REC_SIZE, s)
            vt08_hits = {"stub_ret0": 0, "calc": 0}

            def on_vt08(u, addr, _sz, _):
                if addr == 0x00136294:
                    vt08_hits["stub_ret0"] += 1
                elif addr == 0x0035C6BC:
                    vt08_hits["calc"] += 1

            uc.hook_add(UC_HOOK_CODE, on_vt08, begin=0x00136294, end=0x00136296)
            uc.hook_add(UC_HOOK_CODE, on_vt08, begin=0x0035C6BC, end=0x0035C6BE)
            uc.reg_write(R32.UC_ARM_REG_R0, POBJ)
            uc.reg_write(R32.UC_ARM_REG_R1, 0)
            uc.reg_write(R32.UC_ARM_REG_R2, IMAGER + 0x554)
            uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
            uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
            uc.emu_start(0x0092201E | 1, ret_addr, count=2_000_000)
            self.assertEqual(uc.reg_read(R32.UC_ARM_REG_SP), stack_top)
            self.assertEqual(vt08_hits["stub_ret0"], 31)
            self.assertEqual(vt08_hits["calc"], 0)
            for mode, s in seeds.items():
                got = bytes(uc.mem_read(RECORDS_BASE + MODE_INDICES[mode] * REC_SIZE, REC_SIZE))
                self.assertEqual(got, s, f"vt[+0x08] modified {design_name} {hex(mode)}")

            # Path 3 (imager->vt[+0xec] = 0x00921d5a, SensHCycle Extended HMAX recalc path):
            # R16 intercepts vt[+0x10] cleanly with SP balanced and r0 == 0.
            uc = _arm32_setup_image(mem)
            uc.mem_write(IMAGER, struct.pack("<I", 0x00D5B9FC))
            uc.mem_write(IMAGER + 0x69C, struct.pack("<I", POBJ))
            for off, val in POBJ_FIELDS.items():
                uc.mem_write(POBJ + off, struct.pack("<I", val))
            uc.mem_write(RECORDS_BASE + MODE_INDICES[0x8D0] * REC_SIZE, seeds[0x8D0])
            _thumb_bx_lr(uc, 0x007EC7BA, 0)
            _thumb_bx_lr(uc, 0x0091F73E, 1)
            _thumb_bx_lr(uc, 0x0091F712, 0)
            vtec_hits = {"stub_ret0": 0, "calc": 0}

            def on_vtec(u, addr, _sz, _):
                if addr == 0x00136294:
                    vtec_hits["stub_ret0"] += 1
                elif addr == 0x0035C6BC:
                    vtec_hits["calc"] += 1

            uc.hook_add(UC_HOOK_CODE, on_vtec, begin=0x00136294, end=0x00136296)
            uc.hook_add(UC_HOOK_CODE, on_vtec, begin=0x0035C6BC, end=0x0035C6BE)
            uc.reg_write(R32.UC_ARM_REG_R0, IMAGER)
            uc.reg_write(R32.UC_ARM_REG_R1, 0x8D0)
            uc.reg_write(R32.UC_ARM_REG_R2, 1)
            uc.reg_write(R32.UC_ARM_REG_R3, 0)
            uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
            uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
            uc.emu_start(0x00921D5A | 1, ret_addr, count=2_000_000)
            self.assertEqual(uc.reg_read(R32.UC_ARM_REG_SP), stack_top)
            self.assertEqual(uc.reg_read(R32.UC_ARM_REG_R0), 0)
            self.assertEqual(vtec_hits["stub_ret0"], 1)
            self.assertEqual(vtec_hits["calc"], 0)
            self.assertEqual(bytes(uc.mem_read(RECORDS_BASE + MODE_INDICES[0x8D0] * REC_SIZE, REC_SIZE)), seeds[0x8D0])

            # Put back via R17.so in ARM64 Unicorn: stock calc overwrites again
            res_r17 = run_write_lib(r17_so, mem)
            self.assertEqual(res_r17["errors"], [])
            self.assertIn("DONE: ", res_r17["text"])
            res_after = self._run_mode_switch(mem, 0x830, seed_0)
            self.assertEqual(res_after["hits"]["stub_ret0"], 0)
            self.assertGreater(res_after["hits"]["calc"], 0)
            self.assertNotEqual(res_after["record"][:0x118], seed_0[:0x118])

    def _run_vdseq(self, mem):
        """Execute 0x00481b90 in ARM32 Thumb Unicorn with [0x016c2b39]=1 and [0x01615ab0]=11."""
        uc = _arm32_setup_image(mem)
        stack_top = 0x2200000
        ret_addr = 0x2300000
        r4_obj = 0x1700000
        r4_sub = 0x1701000

        uc.mem_write(r4_obj + 0xC, struct.pack("<I", r4_sub))
        uc.mem_write(r4_sub + 0xE65, bytes([1]))
        uc.mem_write(0x016C2B39, bytes([1]))
        uc.mem_write(0x01615AB0, struct.pack("<I", 11))
        uc.mem_write(0x01615AB4, struct.pack("<I", 0xCAFEBABE))

        # Stub hardware/OS helpers around 0x00481b90..0x00481c8a
        _thumb_bx_lr(uc, 0x00A9C086, 1)
        _thumb_bx_lr(uc, 0x00AD79B8, 0)
        _thumb_bx_lr(uc, 0x00AC41F2, 0)
        _thumb_bx_lr(uc, 0x00ABFD68, 0)

        fault = {}

        def on_unmapped(u, access, address, size, value, _):
            fault["pc"] = u.reg_read(R32.UC_ARM_REG_PC)
            fault["addr"] = address
            fault["access"] = access
            return False

        uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, on_unmapped)
        uc.reg_write(R32.UC_ARM_REG_R0, r4_obj)
        uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
        uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
        err = None
        try:
            uc.emu_start(0x00481B90 | 1, ret_addr, count=500_000)
        except UcError as exc:
            err = exc
        return {
            "err": err,
            "fault": fault,
            "sp": uc.reg_read(R32.UC_ARM_REG_SP),
            "stack_top": stack_top,
            "cnt": struct.unpack("<I", bytes(uc.mem_read(0x01615AB0, 4)))[0],
            "flag": bytes(uc.mem_read(0x016C2B39, 1))[0],
        }

    def test_p16_skips_cam_vd_sequence_fault(self):
        img = CPAPP_PATH.read_bytes()
        p16_so = (HERE / zr.WRITE_STEPS["P16"][0]).read_bytes()
        p17_so = (HERE / zr.WRITE_STEPS["P17"][0]).read_bytes()

        mem = CoprocMem(img)
        mem.seed_design("novdpanic_zve10m2_v1", applied=False)

        # Unpatched: faults at 0x00481c16 (str r0, [r0]) with DFAR=0
        res_stock = self._run_vdseq(mem)
        self.assertIsNotNone(res_stock["err"])
        self.assertEqual(res_stock["fault"].get("pc"), 0x00481C16)
        self.assertEqual(res_stock["fault"].get("addr"), 0)

        # Patch via P16.so in ARM64 Unicorn: skips 0x00481c16 cleanly with zero fault
        res_p16 = run_write_lib(p16_so, mem)
        self.assertEqual(res_p16["errors"], [])
        self.assertIn("DONE: ", res_p16["text"])
        self.assertEqual(mem.read(0x015FF16C, 4), b"\x00\x00\x40\x00")

        res_patched = self._run_vdseq(mem)
        self.assertIsNone(res_patched["err"])
        self.assertEqual(res_patched["fault"], {})
        self.assertEqual(res_patched["sp"], res_patched["stack_top"])
        self.assertEqual(res_patched["cnt"], 12)
        self.assertEqual(res_patched["flag"], 0)

        # Put back via P17.so in ARM64 Unicorn: faults at 0x00481c16 again
        res_p17 = run_write_lib(p17_so, mem)
        self.assertEqual(res_p17["errors"], [])
        self.assertIn("DONE: ", res_p17["text"])
        res_restored = self._run_vdseq(mem)
        self.assertIsNotNone(res_restored["err"])
        self.assertEqual(res_restored["fault"].get("pc"), 0x00481C16)

    def _run_wdt_timeout(self, mem):
        """Execute 0x0046728c (second reader of [0x015ff080 + 0xee] bit 6: WatchDogTimer TimeOut)."""
        uc = _arm32_setup_image(mem)
        stack_top, ret_addr = 0x2200000, 0x2300000
        _thumb_bx_lr(uc, 0x00AD79B8, 0)
        # 0x004672aa uses blx #0x5bcfb0 (ARM mode stub: mov r0, #0; bx lr)
        uc.mem_write(0x005BCFB0, struct.pack("<II", 0xE3A00000, 0xE12FFF1E))
        _thumb_bx_lr(uc, 0x00ACA2C0, 0)
        hits = {"aca2c0": 0}
        fault = {}

        def on_code(u, addr, _sz, _):
            if addr == 0x00ACA2C0:
                hits["aca2c0"] += 1

        def on_unmapped(u, access, address, size, value, _):
            fault["pc"] = u.reg_read(R32.UC_ARM_REG_PC)
            fault["addr"] = address
            return False

        uc.hook_add(UC_HOOK_CODE, on_code, begin=0x00ACA2C0, end=0x00ACA2C2)
        uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, on_unmapped)
        uc.reg_write(R32.UC_ARM_REG_SP, stack_top)
        uc.reg_write(R32.UC_ARM_REG_LR, ret_addr | 1)
        err = None
        try:
            uc.emu_start(0x0046728C | 1, ret_addr, count=200_000)
        except UcError as exc:
            err = exc
        return {
            "err": err,
            "fault": fault,
            "hits": hits,
            "sp": uc.reg_read(R32.UC_ARM_REG_SP),
            "stack_top": stack_top,
        }

    def test_p16_skips_wdt_timeout_force_exception(self):
        img = CPAPP_PATH.read_bytes()
        p16_so = (HERE / zr.WRITE_STEPS["P16"][0]).read_bytes()
        p17_so = (HERE / zr.WRITE_STEPS["P17"][0]).read_bytes()

        mem = CoprocMem(img)
        mem.seed_design("novdpanic_zve10m2_v1", applied=False)

        # Stock: faults at 0x004672b0 (str r0, [r0]) with DFAR=0
        res_stock = self._run_wdt_timeout(mem)
        self.assertIsNotNone(res_stock["err"])
        self.assertEqual(res_stock["fault"].get("pc"), 0x004672B0)
        self.assertEqual(res_stock["fault"].get("addr"), 0)

        # Patched via P16.so: skips force exception and takes graceful 0x00aca2c0 path
        res_p16 = run_write_lib(p16_so, mem)
        self.assertEqual(res_p16["errors"], [])
        self.assertIn("DONE: ", res_p16["text"])
        res_patched = self._run_wdt_timeout(mem)
        self.assertIsNone(res_patched["err"])
        self.assertEqual(res_patched["fault"], {})
        self.assertEqual(res_patched["sp"], res_patched["stack_top"])
        self.assertEqual(res_patched["hits"]["aca2c0"], 1)

        # Restored via P17.so: faults at 0x004672b0 again
        res_p17 = run_write_lib(p17_so, mem)
        self.assertEqual(res_p17["errors"], [])
        self.assertIn("DONE: ", res_p17["text"])
        res_restored = self._run_wdt_timeout(mem)
        self.assertIsNotNone(res_restored["err"])
        self.assertEqual(res_restored["fault"].get("pc"), 0x004672B0)


if __name__ == "__main__":
    unittest.main()
