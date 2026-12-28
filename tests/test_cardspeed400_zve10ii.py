"""Offline unit and Unicorn tests for cardspeed400_zve10m2_v1 (ZV-E10 II 1.02 tiered V30/V60 <= 400 Mbps).

OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
"""
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
sys.path.insert(0, str(ROOT / "windows/tools/camera_tests/CT1_usb_first_contact"))
sys.path.insert(0, str(CT6))
import ct1_common as c  # noqa: E402
import zve10m2_apply  # noqa: E402
import zve10m2_run  # noqa: E402

DESIGN = ROOT / "windows/tools/modding/designs/cardspeed400_zve10m2_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/zve10ii/cardspeed400/cardspeed400_zve10m2_v1.json"
HEADER = CT6 / "helper/expected_pb_cardspeed400_zve10m2_v1.h"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None


def _find_libmpr():
    for cand in (
        os.environ.get("ZVE10M2_LIBMPR"),
        str(ROOT / "windows/work/extracted/zve10m2_102/0700_part_image/dev/nflasha15/lib/libmpr.so"),
        str(ROOT / "windows/work/extracted/zve10m2_102/0700_part_image/dev/nflasha15_unpacked/lib/libmpr.so"),
    ):
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def _sparse_mpr_from_design(design):
    img = bytearray(0x340000)
    img[:64] = bytes.fromhex(design["elf_header"]["stock"])
    fg = design["function_guard"]
    fo = int(fg["file_off"], 16)
    img[fo:fo + fg["len"]] = bytes.fromhex(fg["stock"])
    for tbl in design["full_tables"].values():
        tfo = int(tbl["file_off"], 16)
        img[tfo:tfo + tbl["len"]] = bytes.fromhex(tbl["stock"])
    return img


def _run_pb_elf(so_path, mem_img, data_delta=0x10000, fail_write_on=None, fail_mem_open=False, bad_maps=False):
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_INTR
    from unicorn.arm64_const import UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X8, UC_ARM64_REG_X30

    elf = so_path.read_bytes()
    phoff = struct.unpack_from("<Q", elf, 0x20)[0]
    es, num = struct.unpack_from("<HH", elf, 0x36)
    phs = [struct.unpack_from("<IIQQQQQQ", elf, phoff + i * es) for i in range(num)]
    va2off = lambda va: next(p[2] + va - p[3] for p in phs if p[0] == 1 and p[3] <= va < p[3] + p[5])

    SOB, STACK, STOP = 0x40000000, 0x50000000, 0x60000000
    MPR_VA = 0x7F90000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    mu.mem_map(SOB, 0x200000)
    mu.mem_map(STACK, 0x100000)
    mu.mem_map(STOP, 0x1000)
    for p in phs:
        if p[0] == 1:
            mu.mem_write(SOB + p[3], elf[p[2]:p[2] + p[5]])

    dyn = next(p for p in phs if p[0] == 2)
    tags = {}
    for o in range(dyn[2], dyn[2] + dyn[5], 16):
        t, v = struct.unpack_from("<qQ", elf, o)
        if t == 0:
            break
        tags[t] = v
    if 7 in tags:
        for o in range(va2off(tags[7]), va2off(tags[7]) + tags[8], 24):
            where, info, add = struct.unpack_from("<QQq", elf, o)
            assert (info & 0xFFFFFFFF) == 1027
            mu.mem_write(SOB + where, struct.pack("<Q", SOB + add))
    inits = [struct.unpack("<Q", mu.mem_read(SOB + tags[25] + o, 8))[0] for o in range(0, tags[27], 8)]

    maps_str = (
        "00400000-00410000 r-xp 00000000 00:01 1 /usr/bin/im.elf\n"
        if bad_maps
        else (
            f"{MPR_VA:x}-{MPR_VA + 0x2C0000:x} r-xp 00000000 b3:0f 42 /usr/lib/libmpr.so\n"
            f"{MPR_VA + 0x2CD800:x}-{MPR_VA + 0x350000:x} rw-p 002bd800 b3:0f 42 /usr/lib/libmpr.so\n"
        )
    )
    fds = {}
    next_fd = [10]
    writes = []
    write_attempts = [0]
    res_buf = bytearray()

    def vaddr_to_foff(addr):
        rel = addr - MPR_VA
        if 0 <= rel < 0x2C0000:
            return rel
        if 0x2CD800 <= rel < 0x350000:
            return rel - data_delta
        return None

    def hook_intr(uc, _i, _ud):
        nr = uc.reg_read(UC_ARM64_REG_X8)
        a0, a1, a2, a3 = (uc.reg_read(r) for r in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3))
        ret = -38
        if nr == 56:  # openat
            raw = uc.mem_read(a1, 128)
            path = raw[:raw.index(0)].decode("utf8", "replace")
            if path == "/proc/self/mem" and fail_mem_open:
                ret = -13
            elif path == "/proc/self/maps":
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("maps", 0, maps_str.encode())
                ret = fd
            elif path == "/proc/self/mem":
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("mem", 0, None)
                ret = fd
            elif path.endswith("readcheck_result.txt"):
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("res", 0, None)
                ret = fd
            else:
                ret = -2
        elif nr == 57:  # close
            fds.pop(a0, None)
            ret = 0
        elif nr == 63:  # read
            ent = fds.get(a0)
            if ent and ent[0] == "maps":
                kind, pos, buf = ent
                chunk = buf[pos:pos + a2]
                uc.mem_write(a1, chunk)
                fds[a0] = (kind, pos + len(chunk), buf)
                ret = len(chunk)
            else:
                ret = 0
        elif nr == 64:  # write
            if a0 in fds and fds[a0][0] == "res":
                res_buf.extend(uc.mem_read(a1, a2))
                ret = a2
            else:
                ret = a2
        elif nr == 67:  # pread64
            fo = vaddr_to_foff(a3)
            if fo is None or fo + a2 > len(mem_img):
                ret = -14
            else:
                uc.mem_write(a1, bytes(mem_img[fo:fo + a2]))
                ret = a2
        elif nr == 68:  # pwrite64
            fo = vaddr_to_foff(a3)
            attempt = write_attempts[0]
            write_attempts[0] += 1
            if fail_write_on is not None and attempt == fail_write_on:
                ret = -5
            elif fo is None or fo + a2 > len(mem_img):
                ret = -14
            else:
                data = bytes(uc.mem_read(a1, a2))
                writes.append((a3 - MPR_VA, fo, data))
                mem_img[fo:fo + a2] = data
                ret = a2
        elif nr == 175:  # geteuid
            ret = 0
        uc.reg_write(UC_ARM64_REG_X0, ret & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, hook_intr)
    for fn in inits:
        mu.reg_write(UC_ARM64_REG_SP, STACK + 0xF0000)
        mu.reg_write(UC_ARM64_REG_X30, STOP)
        mu.emu_start(fn, STOP, count=2000000)
    return res_buf.decode("utf8", "replace"), writes


class CardSpeed400Zve10iiTests(unittest.TestCase):
    def test_libraries_pinned_and_clean_elfs(self):
        for step in ("c36", "c37", "c38"):
            name, sha, _ = zve10m2_run.WRITE_STEPS[step]
            so_path = zve10m2_run.S3 / name
            self.assertTrue(so_path.is_file(), so_path)
            self.assertEqual(c.sha256(so_path.read_bytes()), sha, step)
            with so_path.open("rb") as f:
                ef = ELFFile(f)
                self.assertEqual(ef["e_machine"], "EM_AARCH64")
                self.assertEqual(ef["e_type"], "ET_DYN")
                dyn = ef.get_section_by_name(".dynamic")
                needed = [t.needed for t in dyn.iter_tags() if t.entry.d_tag == "DT_NEEDED"]
                self.assertEqual(needed, [], f"{name} must have zero DT_NEEDED")

    def test_levels_disjoint(self):
        levels = zve10m2_run.LEVELS
        write_keys = [k for k in levels if k in zve10m2_run.WRITE_STEPS]
        self.assertEqual(len({levels[k] for k in write_keys}), len(write_keys))
        self.assertEqual(levels["c36"], 3836)
        self.assertEqual(levels["c37"], 3837)
        self.assertEqual(levels["c38"], 3838)
        other_letters = {k[0] for k in zve10m2_run.WRITE_STEPS if k not in ("c36", "c37", "c38")}
        self.assertNotIn("c", other_letters)

    def test_design_and_header_consistency(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "cardspeed400_zve10m2_v1")
        self.assertEqual(d["build"], "zve10m2_102")
        self.assertTrue(d["verify"]["ok"])
        hdr = HEADER.read_text(encoding="utf8")
        self.assertIn(d["design"], hdr)
        self.assertIn(d["artifact_sha256"]["libmpr.so"][:16], hdr)
        self.assertIn("#define PB_N_S0 43", hdr)
        self.assertIn("#define PB_N_DS 27", hdr)
        self.assertIn("#define PB_MAX 64", hdr)
        self.assertEqual(len(d["sites"]), 2)
        self.assertEqual(len(d["data_sites"]), 8)
        # Verify full contiguous 636 B coverage of compare helper + RateCheck::GetMediaTransferRateInh
        # (0xedfb4..0xee230, incl. MARK1 0xee114 and MARK2 0xee1b4) and full 240 B table coverage.
        s0_spans = sorted(
            [(int(g["va"], 16), g["len"]) for g in d["guards"] if int(g["va"], 16) >= 0xEDFB4]
            + [(int(s["va"], 16), s["len"]) for s in d["sites"]]
        )
        cur = 0xEDFB4
        for va, ln in s0_spans:
            self.assertEqual(va, cur)
            cur += ln
        self.assertEqual(cur, 0xEE230)
        self.assertEqual(cur - 0xEDFB4, 636)
        for mark_va in (0xEE114, 0xEE1B4):
            self.assertTrue(any(int(g["va"], 16) <= mark_va and mark_va + 4 <= int(g["va"], 16) + g["len"] for g in d["guards"]))
        total_tbl = 0
        for r_va, r_len in ((0x2E20D0, 120), (0x2E23B8, 120)):
            spans = sorted(
                [(int(g["va"], 16), g["len"]) for g in d["data_guards"] if r_va <= int(g["va"], 16) < r_va + r_len]
                + [(int(s["va"], 16), s["len"]) for s in d["data_sites"] if r_va <= int(s["va"], 16) < r_va + r_len]
            )
            cur = r_va
            for va, ln in spans:
                self.assertEqual(va, cur)
                cur += ln
            self.assertEqual(cur, r_va + r_len)
            total_tbl += cur - r_va
        self.assertEqual(total_tbl, 240)

    def test_apply_plans_launchers_and_verdict(self):
        self.assertEqual(zve10m2_apply.STEPS["cardspeed400-check"], ("c36",))
        self.assertEqual(zve10m2_apply.STEPS["cardspeed400"], ("c36", "c37"))
        self.assertEqual(zve10m2_apply.STEPS["cardspeed400-putback"], ("c38",))
        prev = zve10m2_run.WHICH
        try:
            zve10m2_run.WHICH = "c36"
            f = zve10m2_run.write_result(b"readcheck 1 level 36\neuid 0\n== level 36 verdict: READY: ok\n== done\n")
            self.assertTrue(f["header_ok"] and f["complete"] and f["s3"]["ok"])
            self.assertEqual(f["s3"]["outcome"], "CHECK READY")
        finally:
            zve10m2_run.WHICH = prev

        for nm in ("cardspeed400_apply", "cardspeed400_putback"):
            self.assertTrue((ROOT / "macos" / f"{nm}.command").is_file())
            self.assertTrue((ROOT / "linux" / f"{nm}.sh").is_file())
            self.assertTrue((ROOT / "windows" / f"{nm}.cmd").is_file())
        ko = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        args = [tuple(a["args"]) for a in ko["actions"]]
        self.assertIn(("cardspeed400",), args)
        self.assertIn(("cardspeed400-putback",), args)

        for form in ("cardspeed400-check", "cardspeed400", "cardspeed400-putback"):
            for flag in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "zve10m2_apply.py"), form, flag],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (form, flag, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_elf_lifecycle_refusals_and_real_firmware(self):
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        libs = {lvl: zve10m2_run.S3 / zve10m2_run.WRITE_STEPS[f"c{lvl}"][0] for lvl in (36, 37, 38)}
        mpr_path = _find_libmpr()
        stock = mpr_path.read_bytes() if mpr_path else bytes(_sparse_mpr_from_design(d))
        mem = bytearray(stock)

        # 1. Check read-only READY, zero writes
        out36, w36 = _run_pb_elf(libs[36], mem)
        self.assertEqual(w36, [])
        self.assertIn("== level 36 verdict: READY:", out36)

        # 2. Apply c37 + verify idempotency + check APPLIED
        out37, w37 = _run_pb_elf(libs[37], mem)
        self.assertEqual(len(w37), 10)
        self.assertIn("DONE:", out37)
        out37_again, w37_again = _run_pb_elf(libs[37], mem)
        self.assertEqual(w37_again, [])
        self.assertIn("NOTHING TO DO", out37_again)
        out36_app, _ = _run_pb_elf(libs[36], mem)
        self.assertIn("== level 36 verdict: APPLIED:", out36_app)

        # 3. Putback c38 restores exact byte identity + idempotent putback
        out38, w38 = _run_pb_elf(libs[38], mem)
        self.assertEqual(len(w38), 10)
        self.assertIn("DONE:", out38)
        self.assertEqual(bytes(mem), stock)
        out38_again, w38_again = _run_pb_elf(libs[38], mem)
        self.assertEqual(w38_again, [])
        self.assertIn("NOTHING TO DO", out38_again)

        # 4. Guard refusal: MARK1 (0xee114), MARK2 (0xee1b4), class-4 threshold, dual=1 rows, & I/O errors
        for desc, foff, patch in (
            ("MARK1_0xee114_patched", 0xEE114, b"\x1f\x20\x03\xd5"),  # NOP at MARK1
            ("MARK2_0xee1b4_patched", 0xEE1B4, b"\x1f\x20\x03\xd5"),  # NOP at MARK2
            ("class4_0xee1c8_altered", 0xEE1C8, b"\x00\x0f\x80\x52"),
            ("4K_dual1_row1_rcls_altered", 0x2D20E5, b"\x03"),        # vq=17 dual=1 rateClass 5 -> 3
            ("4K_dual1_row5_rcls_altered", 0x2D2115, b"\x03"),        # vq=15 dual=1 rateClass 5 -> 3
            ("FHD_dual1_row1_rcls_altered", 0x2D23CD, b"\x03"),       # vq=51 dual=1 rateClass 5 -> 3
            ("FHD_dual1_row9_rcls_altered", 0x2D242D, b"\x03"),       # vq=48 dual=1 rateClass 5 -> 3
            ("compare_helper_altered", int(d["guards"][1]["file_off"], 16), bytes([stock[int(d["guards"][1]["file_off"], 16)] ^ 0x01])),
        ):
            bad_mem = bytearray(stock)
            bad_mem[foff:foff + len(patch)] = patch
            out_c, wc = _run_pb_elf(libs[36], bad_mem)
            self.assertEqual(wc, [], desc)
            self.assertIn("NOT READY", out_c, desc)
            out_g, wg = _run_pb_elf(libs[37], bad_mem)
            self.assertEqual(wg, [], desc)
            self.assertIn("nothing is written", out_g, desc)
        for kw in ("fail_mem_open", "bad_maps"):
            out_e, we = _run_pb_elf(libs[37], bytearray(stock), **{kw: True})
            self.assertEqual(we, [])
            self.assertIn("nothing is written", out_e)

        # 5. Write-failure rollback restores stock bytes cleanly
        for fail_idx in range(10):
            rb_mem = bytearray(stock)
            out_rb, _ = _run_pb_elf(libs[37], rb_mem, fail_write_on=fail_idx)
            self.assertEqual(bytes(rb_mem), stock, f"rollback failed at write index {fail_idx}")
            self.assertIn("NOT DONE:", out_rb)

        # 6. If real libmpr.so is present, execute RateCheck on exact c37-applied bytes
        if mpr_path:
            sys.path.insert(0, str(ROOT / "contrib/zve10ii/cardspeed400"))
            import build_cardspeed400_zve10ii as B  # noqa: E402
            applied = bytearray(stock)
            _run_pb_elf(libs[37], applied)
            cases = B.emulate_ratecheck_on_libmpr(stock, d)
            self.assertEqual(len(cases), 10)
            # Also confirm c37-applied image matches design patched offsets exactly
            for s in d["sites"]:
                fo = int(s["file_off"], 16)
                self.assertEqual(applied[fo:fo + 4].hex(), s["new"])
            for s in d["data_sites"]:
                fo = int(s["file_off"], 16)
                self.assertEqual(applied[fo], int(s["new"], 16))


if __name__ == "__main__":
    unittest.main()
