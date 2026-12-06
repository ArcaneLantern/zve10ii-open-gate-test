"""Offline unit and Unicorn tests for xml3x2_zve10m2_v1 (ZV-E10 II 1.02 libmpr.so).

OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
"""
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

DESIGN = ROOT / "windows/tools/modding/designs/xml3x2_zve10m2_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/zve10ii/xml3x2/xml3x2_zve10m2_v1.json"
HEADER = CT6 / "helper/expected_mp_xml3x2_zve10m2_v1.h"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None


def _find_fw_pair():
    fw_dev = os.environ.get("ZVE10M2_FW_DEV")
    mpr = Path(os.environ["ZVE10M2_LIBMPR"]) if os.environ.get("ZVE10M2_LIBMPR") else (Path(fw_dev) / "nflasha15_unpacked/lib/libmpr.so" if fw_dev else Path("__missing_ZVE10M2_LIBMPR__"))
    av = Path(os.environ["ZVE10M2_AVCAM"]) if os.environ.get("ZVE10M2_AVCAM") else (Path(fw_dev) / "nflasha3_unpacked/av-cam.bin" if fw_dev else Path("__missing_ZVE10M2_AVCAM__"))
    if mpr.is_file() and av.is_file():
        return mpr, av
    return None, None


def _sparse_pair_from_design(design):
    mpr = bytearray(0x2C0000)
    av = bytearray(0x1000)
    for g in design["av_guards"]:
        o = int(g["va"], 16)
        b = bytes.fromhex(g["stock"])
        av[o:o + len(b)] = b
    for g in design["lm_guards"]:
        o = int(g["va"], 16)
        b = bytes.fromhex(g["stock"])
        mpr[o:o + len(b)] = b
    for p in design["patches"]:
        o = int(p["va"], 16)
        b = bytes.fromhex(p["stock"])
        mpr[o:o + len(b)] = b
    return mpr, av


def _run_mp_elf(so_path, mpr_img, av_img, fail_write_on=None, fail_dev_mem=False):
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_INTR
    from unicorn.arm64_const import UC_ARM64_REG_CPACR_EL1, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X5, UC_ARM64_REG_X8, UC_ARM64_REG_X30

    elf = so_path.read_bytes()
    phoff = struct.unpack_from("<Q", elf, 0x20)[0]
    es, num = struct.unpack_from("<HH", elf, 0x36)
    phs = [struct.unpack_from("<IIQQQQQQ", elf, phoff + i * es) for i in range(num)]
    va2off = lambda va: next(p[2] + va - p[3] for p in phs if p[0] == 1 and p[3] <= va < p[3] + p[5])

    SOB, MPR_VA, AV_VA, STACK, STOP = 0x10000000, 0x20000000, 0x30000000, 0x40000000, 0x50000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    mu.mem_map(SOB, 0x200000)
    mu.mem_map(MPR_VA, 0x2C0000)
    mu.mem_write(MPR_VA, bytes(mpr_img[:0x2C0000]))
    mu.mem_map(AV_VA, 0x10000)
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

    maps_str = f"{MPR_VA:x}-{MPR_VA + 0x2C0000:x} r-xp 00000000 b3:0f 42 /usr/lib/libmpr.so\n"
    fds = {}
    next_fd = [10]
    writes = []
    write_attempts = [0]
    res_buf = bytearray()
    AVCAM_PHYS = 0x401000000

    def hook_intr(uc, _i, _ud):
        nr = uc.reg_read(UC_ARM64_REG_X8)
        a0, a1, a2, a3, a5 = (uc.reg_read(r) for r in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X5))
        ret = -38
        if nr == 56:
            raw = uc.mem_read(a1, 128)
            path = raw[:raw.index(0)].decode("utf8", "replace")
            if path == "/dev/mem":
                if fail_dev_mem:
                    ret = -13
                else:
                    fd = next_fd[0]; next_fd[0] += 1
                    fds[fd] = ("devmem", 0, None)
                    ret = fd
            elif path == "/proc/self/maps":
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("maps", 0, maps_str.encode())
                ret = fd
            elif path == "/proc/self/mem":
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("procmem", 0, None)
                ret = fd
            elif path.endswith("readcheck_result.txt"):
                fd = next_fd[0]; next_fd[0] += 1
                fds[fd] = ("res", 0, None)
                ret = fd
            else:
                ret = -2
        elif nr == 57:
            fds.pop(a0, None)
            ret = 0
        elif nr == 63:
            ent = fds.get(a0)
            if ent and ent[0] == "maps":
                _, pos, buf = ent
                chunk = buf[pos:pos + a2]
                uc.mem_write(a1, chunk)
                fds[a0] = ("maps", pos + len(chunk), buf)
                ret = len(chunk)
            else:
                ret = 0
        elif nr == 64:
            if a0 in fds and fds[a0][0] == "res":
                res_buf.extend(uc.mem_read(a1, a2))
                ret = a2
            else:
                ret = a2
        elif nr == 67:  # pread64 on /dev/mem
            off = a3 - AVCAM_PHYS
            if 0 <= off and off + a2 <= len(av_img):
                uc.mem_write(a1, bytes(av_img[off:off + a2]))
                ret = a2
            else:
                ret = -14
        elif nr == 68:  # pwrite64 on /proc/self/mem
            off = a3 - MPR_VA
            attempt = write_attempts[0]
            write_attempts[0] += 1
            if fail_write_on is not None and attempt == fail_write_on:
                ret = -5
            elif 0 <= off and off + a2 <= len(mpr_img):
                data = bytes(uc.mem_read(a1, a2))
                writes.append((off, data))
                mpr_img[off:off + a2] = data
                uc.mem_write(MPR_VA + off, data)
                ret = a2
            else:
                ret = -14
        elif nr == 222:  # mmap
            off = a5 - AVCAM_PHYS
            uc.mem_write(AV_VA, bytes(av_img[off:off + a1]))
            ret = AV_VA
        elif nr == 215:  # munmap
            ret = 0
        elif nr == 175:  # geteuid
            ret = 0
        uc.reg_write(UC_ARM64_REG_X0, ret & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, hook_intr)
    for fn in inits:
        mu.reg_write(UC_ARM64_REG_SP, STACK + 0xF0000)
        mu.reg_write(UC_ARM64_REG_X30, STOP)
        mu.emu_start(fn, STOP, count=200000)
    return res_buf.decode("utf8", "replace"), writes


class Xml3x2Zve10iiTests(unittest.TestCase):
    def test_libraries_pinned_and_clean_elfs(self):
        for step in ("X19", "X20"):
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
        self.assertEqual(levels["X19"], 3119)
        self.assertEqual(levels["X20"], 3120)
        other_letters = {k[0] for k in zve10m2_run.WRITE_STEPS if k not in ("X19", "X20")}
        self.assertNotIn("X", other_letters)

    def test_design_and_header_consistency(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "xml3x2_zve10m2_v1")
        self.assertEqual(d["build"], "zve10m2_102")
        self.assertTrue(d["verify"]["ok"])
        hdr = HEADER.read_text(encoding="utf8")
        self.assertIn(d["design"], hdr)
        self.assertIn("MP_LM_ORDERED 1", hdr)
        self.assertIn(d["artifact_sha256"]["libmpr.so"][:16], hdr)

    def test_apply_plans_launchers_and_cli(self):
        self.assertEqual(zve10m2_apply.STEPS["xml3x2"], ("X19",))
        self.assertEqual(zve10m2_apply.STEPS["xml3x2-putback"], ("X20",))
        self.assertEqual(zve10m2_apply.one_session_plan(zve10m2_apply.STEPS["xml3x2"], True), ("check", "X19"))
        self.assertEqual(zve10m2_apply.one_session_plan(zve10m2_apply.STEPS["xml3x2-putback"], False), ("X20",))
        for nm in ("xml3x2_apply", "xml3x2_putback"):
            self.assertTrue((ROOT / "macos" / f"{nm}.command").is_file())
            self.assertTrue((ROOT / "linux" / f"{nm}.sh").is_file())
            self.assertTrue((ROOT / "windows" / f"{nm}.cmd").is_file())
        ko = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        args = [tuple(a["args"]) for a in ko["actions"]]
        self.assertIn(("xml3x2",), args)
        self.assertIn(("xml3x2-putback",), args)

        for form in ("xml3x2", "xml3x2-putback"):
            for flag in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "zve10m2_apply.py"), form, flag],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (form, flag, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_ordered_apply_putback_rollback_and_real_fw(self):
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        lib19 = zve10m2_run.S3 / zve10m2_run.WRITE_STEPS["X19"][0]
        lib20 = zve10m2_run.S3 / zve10m2_run.WRITE_STEPS["X20"][0]
        mpr_path, av_path = _find_fw_pair()
        if mpr_path:
            stock_mpr = mpr_path.read_bytes()
            av_img = bytearray(av_path.read_bytes()[:0x1000])
        else:
            stock_mpr_ba, av_img = _sparse_pair_from_design(d)
            stock_mpr = bytes(stock_mpr_ba)

        mem = bytearray(stock_mpr)

        # 1. X19 apply order: cave chunks FIRST, L2-lvl-avc SECOND, HOOK_NRT LAST!
        out19, w19 = _run_mp_elf(lib19, mem, av_img)
        self.assertIn("DONE:", out19)
        self.assertEqual(len(w19), 8)
        self.assertEqual(w19[-1][0], int(d["hook_nrt"]["va"], 16))
        self.assertEqual(w19[-2][0], int(d["site_lvl_avc"]["va"], 16))
        self.assertEqual(w19[0][0], int(d["cave"]["va"], 16))

        # Idempotent apply
        out19_2, w19_2 = _run_mp_elf(lib19, mem, av_img)
        self.assertEqual(w19_2, [])
        self.assertIn("NOTHING TO DO", out19_2)

        # 2. X20 putback order: HOOK_NRT FIRST, L2-lvl-avc SECOND, cave chunks LAST!
        out20, w20 = _run_mp_elf(lib20, mem, av_img)
        self.assertIn("DONE:", out20)
        self.assertEqual(len(w20), 8)
        self.assertEqual(w20[0][0], int(d["hook_nrt"]["va"], 16))
        self.assertEqual(w20[1][0], int(d["site_lvl_avc"]["va"], 16))
        self.assertEqual(bytes(mem), stock_mpr)

        # Guard refusals
        bad_mpr = bytearray(stock_mpr)
        bad_mpr[int(d["lm_guards"][1]["va"], 16)] ^= 1
        out_g, wg = _run_mp_elf(lib19, bad_mpr, av_img)
        self.assertEqual(wg, [])
        self.assertIn("nothing is written", out_g)
        bad_av = bytearray(av_img)
        bad_av[0] ^= 1
        out_av, wav = _run_mp_elf(lib19, bytearray(stock_mpr), bad_av)
        self.assertEqual(wav, [])
        self.assertIn("nothing is written", out_av)
        out_dm, wdm = _run_mp_elf(lib19, bytearray(stock_mpr), av_img, fail_dev_mem=True)
        self.assertEqual(wdm, [])
        self.assertIn("nothing is written", out_dm)

        # Write-failure rollback restores stock bytes cleanly at every write index
        for fail_idx in range(8):
            rb = bytearray(stock_mpr)
            out_rb, _ = _run_mp_elf(lib19, rb, av_img, fail_write_on=fail_idx)
            self.assertEqual(bytes(rb), stock_mpr, f"rollback failed at {fail_idx}")
            self.assertIn("NOT DONE:", out_rb)

        # Real libmpr.so execution on X19-applied image
        if mpr_path:
            sys.path.insert(0, str(ROOT / "contrib/zve10ii/xml3x2"))
            import build_xml3x2_zve10ii as B  # noqa: E402
            cases = B.emulate_xml3x2_on_libmpr(stock_mpr, d)
            self.assertEqual(len(cases), 10)


if __name__ == "__main__":
    unittest.main()
