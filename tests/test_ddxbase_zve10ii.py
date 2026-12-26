"""Offline verification tests for ddxbase_zve10m2_v1 (OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows" / "tools" / "camera_tests" / "CT6_memory_read_check"
sys.path.insert(0, str(ROOT / "windows" / "tools" / "camera_tests" / "CT1_usb_first_contact"))
sys.path.insert(0, str(CT6))
import ct1_common as c  # noqa: E402
import zve10m2_apply  # noqa: E402
import zve10m2_run  # noqa: E402

DDX_DIR = ROOT / "contrib" / "zve10ii" / "ddxbase"
DESIGN_PATH = ROOT / "windows" / "tools" / "modding" / "designs" / "ddxbase_zve10m2_v1.json"


def _find_cpapp():
    cands = [Path(os.environ.get("ZVE10M2_CPAPP_B") or "__missing_ZVE10M2_CPAPP_B__")]
    if os.environ.get("ZVE10M2_CPAPP"):
        cands.append(Path(os.environ["ZVE10M2_CPAPP"]))
    if os.environ.get("ZVE10M2_FW_DIR"):
        fw = Path(os.environ["ZVE10M2_FW_DIR"])
        cands.extend([fw / "cpapp-b.bin", fw / "nflasha8/cpapp-b.bin", fw / "nflasha8_unpacked/cpapp-b.bin"])
    for p in cands:
        if p.is_file():
            return p
    return None


class DdxbaseZve10iiTests(unittest.TestCase):
    def test_libraries_present_pinned_and_unique(self):
        for step in ("D16", "D17", "E16", "E17", "Y16", "Y17", "Z16", "Z17"):
            name, sha, _ = zve10m2_run.WRITE_STEPS[step]
            lib = zve10m2_run.S3 / name
            self.assertTrue(lib.is_file(), f"missing {lib}")
            self.assertTrue(os.access(lib, os.X_OK), f"missing +x on {lib}")
            self.assertEqual(c.sha256(lib.read_bytes()), sha, step)
            self.assertEqual(zve10m2_run.PINS[step], (name, sha))
        # Unique LEVELS values and case-insensitive filenames across all steps
        self.assertEqual(len(zve10m2_run.LEVELS), len(set(zve10m2_run.LEVELS.values())))
        names = [v[0].lower() for v in zve10m2_run.PINS.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_forms_launchers_and_kit_options(self):
        self.assertEqual(zve10m2_apply.STEPS["ddxbase"], ("D16", "E16", "Y16", "Z16"))
        self.assertEqual(zve10m2_apply.STEPS["ddxbase-putback"], ("Z17", "Y17", "E17", "D17"))
        self.assertEqual(zve10m2_apply.one_session_plan(("D16", "E16", "Y16", "Z16"), True), ("check", "D16", "E16", "Y16", "Z16"))
        self.assertEqual(zve10m2_apply.one_session_plan(("Z17", "Y17", "E17", "D17"), False), ("Z17", "Y17", "E17", "D17"))
        for name in ("ddxbase_apply", "ddxbase_putback"):
            lin = ROOT / "linux" / f"{name}.sh"
            mac = ROOT / "macos" / f"{name}.command"
            win = ROOT / "windows" / f"{name}.cmd"
            self.assertTrue(lin.is_file() and os.access(lin, os.X_OK) and b"\r\n" not in lin.read_bytes(), lin)
            self.assertTrue(mac.is_file() and os.access(mac, os.X_OK) and b"\r\n" not in mac.read_bytes(), mac)
            self.assertTrue(win.is_file() and b"\r\n" in win.read_bytes(), win)
        opts = json.loads((ROOT / "desktop" / "kit_options.json").read_text(encoding="utf8"))
        by_name = {entry["name"]: entry for entry in opts["actions"]}
        self.assertIn("Ddxbase apply", by_name)
        self.assertIn("Ddxbase putback", by_name)
        self.assertEqual(by_name["Ddxbase apply"]["args"], ["ddxbase"])
        self.assertEqual(by_name["Ddxbase putback"]["args"], ["ddxbase-putback"])
        self.assertIn("NOT YET RUN ON PHYSICAL HARDWARE", by_name["Ddxbase apply"]["text"])
        self.assertIn("NOT YET RUN ON PHYSICAL HARDWARE", by_name["Ddxbase putback"]["text"])

    def test_cave_bounds_and_artifacts_present(self):
        for fname in (
            "build_ddxbase_zve10ii.py",
            "emu_ddxbase_zve10ii.py",
            "expected_words_ddxbase_zve10m2_cave.h",
            "expected_words_ddxbase_zve10m2_main.h",
            "expected_words_ddxcopy_zve10m2_cave.h",
            "expected_words_ddxcopy_zve10m2_main.h",
            "ddxbase_zve10m2_v1.json",
            "emulation_result_ddxbase_zve10ii.txt",
            "README.md",
        ):
            self.assertTrue((DDX_DIR / fname).is_file(), fname)
        self.assertTrue(DESIGN_PATH.is_file(), DESIGN_PATH)
        self.assertEqual(DESIGN_PATH.read_text(encoding="utf8"), (DDX_DIR / "ddxbase_zve10m2_v1.json").read_text(encoding="utf8"))
        cave_h = (DDX_DIR / "expected_words_ddxbase_zve10m2_cave.h").read_text(encoding="utf8")
        addrs = [int(x, 16) for x in re.findall(r"\{\s*(0x[0-9a-fA-F]+),\s*\{", cave_h)]
        self.assertEqual(len(addrs), 41)
        self.assertEqual(min(addrs), 0xBC3F40)
        self.assertEqual(max(addrs), 0xBC3FE0)
        self.assertLess(max(addrs) + 4, 0xBC4000)
        copy_cave_h = (DDX_DIR / "expected_words_ddxcopy_zve10m2_cave.h").read_text(encoding="utf8")
        caddrs = [int(x, 16) for x in re.findall(r"\{\s*(0x[0-9a-fA-F]+),\s*\{", copy_cave_h)]
        self.assertEqual(len(caddrs), 93)
        self.assertEqual(min(caddrs), 0xBC3900)
        self.assertEqual(max(caddrs), 0xBC3A70)
        self.assertLess(max(caddrs) + 4, 0xBC3F30)

    def test_apply_selftest_and_dry_run(self):
        for form in ("ddxbase", "ddxbase-putback"):
            for flag in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-B", str(CT6 / "zve10m2_apply.py"), form, flag],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertIn(form, r.stdout)

    def test_rodata_xn_boundary_enforced(self):
        from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_PROT_READ, UC_PROT_EXEC

        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.mem_map(0xBC3000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        mu.mem_map(0xBC4000, 0x1000, UC_PROT_READ)
        mu.mem_write(0xBC4000, b"\x00\xbf\x00\xbf")
        with self.assertRaises(UcError):
            mu.emu_start(0xBC4000 | 1, 0xBC4004, count=1)

    def test_unicorn_emulation_with_firmware(self):
        cp_path = _find_cpapp()
        if cp_path is None:
            self.skipTest("ZVE10M2_CPAPP_B not set")
        sys.path.insert(0, str(DDX_DIR))
        import build_ddxbase_zve10ii  # noqa: E402
        import emu_ddxbase_zve10ii  # noqa: E402

        cp = cp_path.read_bytes()
        with tempfile.TemporaryDirectory() as td:
            rows_cave, rows_main, g_cave, g_main = build_ddxbase_zve10ii.gen_headers(cp, Path(td))
        built = {k: zve10m2_run.S3 / zve10m2_run.PINS[k][0] for k in ("D16", "D17", "E16", "E17")}
        elf_lines = build_ddxbase_zve10ii.emulate_all(cp, built, rows_cave, rows_main, g_cave, g_main)
        self.assertEqual(len(elf_lines), 6)
        t2_res, _ = emu_ddxbase_zve10ii.run_all_tests(cp)
        self.assertEqual(len(t2_res), 27)

    def test_ddxcopy_elf_and_thumb2_unicorn(self):
        cp_path = _find_cpapp()
        if cp_path is None:
            self.skipTest("ZVE10M2_CPAPP_B not set")
        import struct
        from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
        from unicorn import arm_const as A32
        sys.path.insert(0, str(DDX_DIR))
        import build_ddxbase_zve10ii  # noqa: E402

        def parse_hdr(path):
            txt = path.read_text(encoding="utf8")
            words = [(int(a, 16), bytes(int(x, 16) for x in s.split(",")), bytes(int(x, 16) for x in n.split(",")), "w")
                     for a, s, n in re.findall(r"\{\s*(0x[0-9a-fA-F]+),\s*\{([^}]+)\},\s*\{([^}]+)\}", txt)]
            guards = [(int(a, 16), int(ln), bytes(int(x, 16) for x in bs.split(",")))
                      for a, ln, bs in re.findall(r"\{\s*(0x[0-9a-fA-F]+),\s*(\d+),\s*\{([^}]+)\}", txt)]
            return words, guards

        c_words, c_guards = parse_hdr(DDX_DIR / "expected_words_ddxcopy_zve10m2_cave.h")
        m_words, m_guards = parse_hdr(DDX_DIR / "expected_words_ddxcopy_zve10m2_main.h")
        self.assertEqual(len(c_words), 93)
        self.assertEqual(len(m_words), 1)
        self.assertEqual(len({g[0] for g in c_guards + m_guards}), 5)

        cp = cp_path.read_bytes()
        base = 0x108000
        ram = bytearray(cp)
        y16 = zve10m2_run.S3 / zve10m2_run.PINS["Y16"][0]
        y17 = zve10m2_run.S3 / zve10m2_run.PINS["Y17"][0]
        z16 = zve10m2_run.S3 / zve10m2_run.PINS["Z16"][0]
        z17 = zve10m2_run.S3 / zve10m2_run.PINS["Z17"][0]

        out, st = build_ddxbase_zve10ii.run_write_elf(y16, ram)
        self.assertIn("DONE: every site holds the target bytes (apply)", out)
        self.assertEqual(len(st["writes"]), 93)
        out, st = build_ddxbase_zve10ii.run_write_elf(z16, ram)
        self.assertIn("DONE: every site holds the target bytes (apply)", out)
        self.assertEqual(len(st["writes"]), 1)
        for lib in (y16, z16):
            o2, s2 = build_ddxbase_zve10ii.run_write_elf(lib, ram)
            self.assertIn("NOTHING TO DO", o2)
            self.assertEqual(len(s2["writes"]), 0)

        def pack(pixels):
            by = {}
            for x, y in pixels:
                by[(y, x >> 2)] = by.get((y, x >> 2), 0) | (1 << (x & 3))
            words = [((y & 0x3FFF) << 16) | ((gx & 0xFFF) << 4) | m for (y, gx), m in sorted(by.items())]
            words.append(0x3FFEFFE0)
            return struct.pack(f"<{len(words)}I", *words)

        def unpack(buf):
            pts = []
            for o in range(0, len(buf), 4):
                w = struct.unpack_from("<I", buf, o)[0]
                if w == 0 or w == 0x3FFEFFE0:
                    break
                y, x4 = (w >> 16) & 0x3FFF, (w >> 4) & 0xFFF
                for b in range(4):
                    if w & (1 << b):
                        pts.append(((x4 << 2) + b, y))
            return pts

        def run_shifter(img, entry_pc, shift_flag, pixels, gated=True):
            mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
            mu.mem_map(0x100000, 0xBC4000 - 0x100000, UC_PROT_READ | UC_PROT_EXEC)
            mu.mem_map(0xBC4000, ((base + len(img) + 0xFFF) & ~0xFFF) - 0xBC4000, UC_PROT_READ)
            mu.mem_write(base, bytes(img[:0xBC4000 - base]))
            mu.mem_write(0xBC4000, bytes(img[0xBC4000 - base:]))
            scratch, stack, stop, sram = 0x2000000, 0x2100000, 0x2200000, 0x3000000
            mu.mem_map(scratch, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
            mu.mem_map(stack - 0x10000, 0x20000, UC_PROT_READ | UC_PROT_WRITE)
            mu.mem_map(stop, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
            mu.mem_map(sram, 0x100000, UC_PROT_READ | UC_PROT_WRITE)
            sp_cur = stack - 0x50
            entry_p, out_cnt_p, in_buf, desc_p = scratch + 0x100, scratch + 0x140, scratch + 0x200, scratch + 0x300
            mu.mem_write(in_buf, pack(pixels))
            mu.mem_write(entry_p, struct.pack("<II", 0, 0xF3510000))
            mu.mem_write(desc_p, bytes(0x20))
            mu.mem_write(desc_p + 0x14, struct.pack("<I", shift_flag))
            sram_base = (sram - 0xFF000000) & 0xFFFFFFFF
            mu.mem_write(sp_cur, struct.pack("<IIIIIII", (10 << 16) | 200, 0, 33, sram_base, 0, 0, desc_p))
            mu.mem_write(sp_cur + 0x14, struct.pack("<I", stack if gated else stack + 0x10))
            mu.reg_write(A32.UC_ARM_REG_SP, sp_cur)
            mu.reg_write(A32.UC_ARM_REG_LR, stop | 1)
            mu.reg_write(A32.UC_ARM_REG_R0, entry_p)
            mu.reg_write(A32.UC_ARM_REG_R1, out_cnt_p)
            mu.reg_write(A32.UC_ARM_REG_R2, in_buf)
            mu.reg_write(A32.UC_ARM_REG_R3, sp_cur)
            mu.emu_start(entry_pc | 1, stop, count=40000)
            nb = mu.reg_read(A32.UC_ARM_REG_R0)
            return unpack(bytes(mu.mem_read(sram + 0xB0000, nb)))

        inp = [(134, 10), (135, 10), (136, 10), (140, 12)]
        self.assertEqual(run_shifter(cp, 0x74F096, 2, inp), inp)
        self.assertEqual(run_shifter(ram, 0xBC3900, 0, inp), inp)
        self.assertEqual(run_shifter(ram, 0xBC3900, 2, inp), [(132, 10), (133, 10), (134, 10), (138, 12)])
        self.assertEqual(run_shifter(ram, 0xBC3900, 2, inp, gated=False), inp)

        # Putback Z17 -> Y17 restores bit-exact stock
        out, st = build_ddxbase_zve10ii.run_write_elf(z17, ram)
        self.assertIn("DONE: every site holds the target bytes (put back)", out)
        self.assertEqual(len(st["writes"]), 1)
        out, st = build_ddxbase_zve10ii.run_write_elf(y17, ram)
        self.assertIn("DONE: every site holds the target bytes (put back)", out)
        self.assertEqual(len(st["writes"]), 93)
        self.assertEqual(bytes(ram), cp)

        for ga, ln, _ in c_guards:
            bad = bytearray(cp)
            bad[ga - base] ^= 1
            o, s = build_ddxbase_zve10ii.run_write_elf(y16, bad)
            self.assertEqual(len(s["writes"]), 0)
            self.assertIn("nothing is written", o)
        for ga, ln, _ in m_guards:
            bad = bytearray(cp)
            bad[ga - base] ^= 1
            o, s = build_ddxbase_zve10ii.run_write_elf(z16, bad)
            self.assertEqual(len(s["writes"]), 0)
            self.assertIn("nothing is written", o)
        bad = bytearray(cp)
        o, _ = build_ddxbase_zve10ii.run_write_elf(y16, bad, fail_readback_after=10)
        self.assertEqual(bytes(bad), cp)
        self.assertIn("NOT DONE", o)


if __name__ == "__main__":
    unittest.main()
