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
        for step in ("D16", "D17", "E16", "E17"):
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
        self.assertEqual(zve10m2_apply.STEPS["ddxbase"], ("D16", "E16"))
        self.assertEqual(zve10m2_apply.STEPS["ddxbase-putback"], ("E17", "D17"))
        self.assertEqual(zve10m2_apply.one_session_plan(("D16", "E16"), True), ("check", "D16", "E16"))
        self.assertEqual(zve10m2_apply.one_session_plan(("E17", "D17"), False), ("E17", "D17"))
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


if __name__ == "__main__":
    unittest.main()
