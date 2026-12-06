# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 jeromykovatana (contributor; see NOTICE)
# The saved 5.7K setting (kit 0.4): its cause was found by jeromykovatana (https://github.com/jeromykovatana; fx30-open-gate-test issue 31; see NOTICE).
# Their zve10ii-open-gate-test pull request 15 has the same one-instruction form, for that camera.
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""ZV-E10 II (ZV-E10M2) firmware 1.02: apply, or put back, the open-gate state in the camera's MEMORY.

  python zve10m2_apply.py apply      [--no-screen] [--no-meta] [--a6700-window] [--dsq-menu] [--keep-records] [--dry-run]
  python zve10m2_apply.py putback    [--no-screen] [--a6700-window] [--dsq-menu] [--keep-records] [--no-vdseq-panic] [--dry-run]
  python zve10m2_apply.py apply57    [--no-screen] [--no-meta] [--a6700-window] [--dsq-menu] [--keep-records] [--dry-run]      (5760x3840 files)
  python zve10m2_apply.py putback57  [--no-screen] [--a6700-window] [--dsq-menu] [--keep-records] [--no-vdseq-panic] [--dry-run]
  python zve10m2_apply.py screen | screen-putback  [--dsq-menu] [--dry-run]
  python zve10m2_apply.py test1 | test2  [--a6700-window] [--keep-records] [--dry-run]       (DIAGNOSTICS, not usable states: see below)
  python zve10m2_apply.py clear-57k-setting  [--dry-run]     (2026-12-23) clear the scaler unit-count setting that the 5.76K step of kits before 0.4 left
                 behind: the read-only check, then UC16, which writes 0 only if the byte reads 3. The camera SAVES that setting (a battery pull does
                 not clear it): switch off with the power switch afterwards. putback57 ends with the same step
  every one also takes --selftest (each step's self-test, nothing sent), --replug and --movie-check (below)

WHAT RAN ON REAL CAMERAS (testers' reports up to 24 December 2026; README, What testers found). The steps went in (DONE) in every report. Two
cameras then record 3840x2560 and 5760x3840 at 24p with this kit (issues 6 and 14; only issue 14 measured that the picture is taller, and only with
--a6700-window: README, Is it really open gate). On eight others the camera restarted by itself, on entering
Movie, on REC or at the end of the USB session, and was stock again (issues 2, 3, 4, 7, 9 and 17). Why it holds on some cameras only is not known.
The changed 5.76K step of kit 0.4 (K16) and the clearing step (UC16) are emulated only.

KIT 0.5 (issue 17) changes the order of work and the texts, and withdraws one option (--no-vdseq-panic, below); no other step changes: the camera is on MOVIE BEFORE THE COLD BOOT and stays there. That is
Liancycling's method (issue 6); giovaaaaar's camera records as long as the steps go in on Movie and the mode stays there (issue 14). It is no cure:
two cameras of issue 3 restarted although the steps went in on Movie, one of them on Movie from before the cold boot. And the kit says what DONE is worth: it was read back from the camera, and it holds until the
camera restarts.

ONE USB SESSION: every step of a run goes to the camera in ONE service session (one_session.py): one wait for the camera as a USB drive,
no unplugging between steps. A run that writes (the applies, screen, the tests) starts that session with the kit's READ-ONLY check
(check_readonly's library): nothing is written unless it says VERDICT READY, so no separate check_readonly run is needed first. Each step
is still the pinned library, run by zve10m2_run.py's own per-library code; the session stops at the first step that does not end in DONE
or NOTHING TO DO. Before the camera, the whole plan runs on the simulated camera.
  --replug       the old way: each step in its own USB session, with an unplug and replug in between (and the newest saved
                 check_readonly must say READY first)
  --movie-check  after an apply, screen or a test: the closing read-only dump on MOVIE (a second connection; see below). Off by default;
                 the test launchers pass it (the dump is what the diagnostics are for).
  --dry-run / --selftest also run the whole plan as ONE simulated session (not with --replug).

The ZV-E10 II port (2026-11-30) of the open-gate kits of the A6700 and FX30, which share its sensor family. Its coprocessor tables are the
A6700's (with three pairs of drive-mode names swapped), its encoder and MP4 writer the ZV-E1's compile (modding/ZVE10M2_PORT*.md).

  apply     five steps (after the read-only check, in one USB session; the screen step only if that check reads rear panel type 3, 3:2): L13 raw write buffer (dmmwb_zve10m2_v1), L5 sensor side
            (ogsq_zve10m2_v1: the exact 3:2 window 5952x3968 from row 94, the FX30 kit's window, which records on FX30s, in the five 4K
            drive modes that share it: this body's 0x830, 0x880, 0x890, 0x8c0, 0x8d0), L16 output size (outsz2560_zve10m2_v1), L19 encoder
            side with the MP4 headers (ogfile2560_hs_s_zve10m2_v2: the ZV-E1 kit's encoder design on this body), S16 rear screen at 3:2
            with the focus frames (lcdfill_zve10m2_v1). Afterwards: XAVC HS 4K or XAVC S 4K at 24p (25p on PAL). With --no-screen only the
            first four; with --no-meta the encoder step without the MP4 header sizes (N19).
            A step that finds its bytes already applied says NOTHING TO DO and counts as passed.
  --a6700-window   with apply, apply57, their putbacks and the tests: W5 / W6 (ogsqa_zve10m2_v1) in the place of L5 / L6: the window
            the A6700 contributor chose (5952x3876 from row 214, the stock first-row register range), whose 3840x2560 picture is 2.37 %
            too tall. For a camera on which the default window does not work (giovaaaaar's records with this one only, issue 14; on
            others neither holds). The two refuse each other.
  --keep-records   with apply, apply57, their putbacks and the tests: R16 (keeprec_zve10m2_v1) right after L5 / W5 (R17 right before L6 / W6
            in putback forms). Overwrites drvparam vtable slot +0x10 (0x00d5ce68) with stock movs r0, #0; bx lr (0x00136295) so drive-mode
            switches keep L5 / W5 stored_records intact (data-only write, L1 I-cache safe over PCIe DMA). Testers saw no effect on the
            restarts (issues 3, 7 and 14).
  --no-vdseq-panic   ONLY WITH A PUT BACK since kit 0.5: P17 goes first and clears the flag (bit 6 of 0x015ff16e) that this option of kits 0.2
            to 0.4 set. The option itself, step P16, is WITHDRAWN: it skipped the camera's own stop at 0x00481c16 in CAM_VD_SEQUENCE, testers'
            cameras then froze instead of restarting (issues 3 and 14), and the flag lies in a block the camera SAVES at a switch-off: on
            santiagoospy's camera it survived a battery pull (issue 7; README, The withdrawn freeze option).
  --dsq-menu (kit 0.2): THE DE-SQUEEZE DISPLAY MENU, a new menu item for this body (dsqmenu_zve10m2_v1; the A7 IV kit's dsqmenu_v7
            rebuilt for this body's menu software, which has no De-Squeeze item of Sony's): one more step at the end (U37, after S16). The
            hidden Viewfinder Magnifi. item (this body has no viewfinder) is shown as De-Squeeze Display in the menu page of Brightness
            Setup, with 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1 and, for a lens turned 90 degrees, 1.33V, 1.5V, 1.6V, 1.7V, for movie and stills
            (greyed in playback). It needs the screen step (not with --no-screen). With a put back form the menu's put back goes first
            (U38); choose 3:2 in the menu before that, as the screen step's put back needs the 3:2 lines. No custom key in this version.
            Memory only: nothing of it is stored by the camera.
  apply57   the 5.76K state: L13, L5, then K16 (og57cp_zve10m2_v2: output 5760x3840, four scaler units by one instruction, the larger output buffer) and K19
            (ogfile57r300m1_zve10m2_v4: the encoder side for 5760x3840 at 24/25p, 300 Mbps, no B frames, MP4 headers at 5760x3840; with
            --no-meta J19, the headers keep 3840x2160), S16. It cannot be mixed with apply: K16 and K19 refuse while L16 or L19 is applied.
            Put back with putback57. 5.76K clips are an enlargement of the 4336x2438 front end, as on the A6700. They are not set up
            to play in the camera.
  putback   the reverse: S17, L20, L17, L6, L14 (with --no-screen the last four). A cold boot (battery out for 10 seconds) also undoes everything.
  screen / screen-putback   only the screen step (S16) or its put back (S17).
  test1, test2   DIAGNOSTICS for a camera on which apply does not work. They apply only the first steps of apply, to show which step
            a camera does not take. Neither is a state to shoot with; for open gate itself use apply.
  test1     diagnostic 1 = L13 + L5: the taller sensor window with the stock output size. Expected: a steady picture on MOVIE and
            3840x2160 clips that hold the 3:2 window squeezed. Then one read-only dump on MOVIE.
  test2     diagnostic 2 = L13 + L5 + L16: plus the output size, WITHOUT the encoder step. Expected, and the correct result: a steady
            picture, and a recording that STOPS BY ITSELF AFTER ABOUT A SECOND, because the encoder is still set for 2,160 rows. That
            stop shows the output-size step took effect; it is not a fault. Then the dump. (An A6700 tester got exactly these two results.)

The closing session (apply, apply57, screen, tests; only with --movie-check): one read-only dump taken on MOVIE. It says whether the steps are
still in place, and shows the window the sensor was programmed with, the rear panel's type and, if the camera restarted by itself, its crash
record. Nothing is written in that session. Without it the script says to run dump_info on MOVIE.

Rules it keeps:
- It writes only after the read-only check of this kit says VERDICT READY: in the same session (the default), or, with --replug, the
  newest saved check_readonly.
- It stops at the first step that does not end in DONE or NOTHING TO DO, and says what state that leaves.
- Each step is one pinned library; the runner (zve10m2_run.py) refuses any other bytes (in one session: each write must be that step's
  pinned library, in the planned order).
Nothing is written to a firmware file. Only two steps touch a value that the camera saves, and both put it back to the camera's own: UC16
(clear-57k-setting, putback57) and P17 (a put back with --no-vdseq-panic). Everything else lives in the running camera's memory: a cold boot (USB
unplugged, battery out for 10 seconds) removes it. The power switch alone can leave a mixed state, the camera core at stock and the encoder side
not (issue 6), so keep the camera switched on from the first step to the last.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
import ct1_common as c  # noqa: E402
import zve10m2_run  # noqa: E402

FIRMWARE = zve10m2_run.FIRMWARE
STEPS = {"apply": ("L13", "L5", "L16", "L19"), "putback": ("L20", "L17", "L6", "L14"), "screen": ("S16",), "screen-putback": ("S17",),
         "test1": ("L13", "L5"), "test2": ("L13", "L5", "L16"),
         # the 5.76K state: K16 / K19 in the place of L16 / L19
         "apply57": ("L13", "L5", "K16", "K19"), "putback57": ("K20", "K17", "L6", "L14", "UC16"),
         # Focus Magnifier during Bright Monitoring (brightmag_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)
         "brightmag": ("G37",), "brightmag-putback": ("G38",), "brightmag-check": ("G36",),
         # Video Noise Reduction Off suite (nroff_zve10m2_v1; OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE)
         "nr-off": ("V16", "Y16"), "nr-putback": ("Y17", "V17")}
APPLY_SETS, PUTBACK_SETS = ("apply", "apply57"), ("putback", "putback57")
WHOLE = APPLY_SETS + PUTBACK_SETS
BRIGHTMAG = ("brightmag", "brightmag-putback", "brightmag-check")
NR_STATES = ("nr-off", "nr-putback")
BRIGHTMAG_NOTES = [
    "Focus Magnifier enabled during Bright Monitoring (ZV-E10 II model_idx=3 table entry 0x3290a8c + 6 guards in appFw.so; G37).",
    "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. A cold boot (battery out for 10 seconds) restores stock.",
]
NR_NOTES = [
    "Video NR Off levers in cpapp-b.bin .text (< 0xbc4000): temporal 3DNR (V16/V17), spatial NR (Y16/Y17), LIM28 (H16/H17), spatial+LIM28 (Z16/Z17).",
    "OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. A cold boot (battery out for 10 seconds) restores stock.",
]


def nr_steps(applying, nr_off, nrv_off, nrs_off, lim28_off, standalone=False):
    """Noise-reduction steps in apply (16) or put-back (17, reversed) order; spatial + LIM28 share Z16/Z17."""
    any_flag = nr_off or nrv_off or nrs_off or lim28_off
    nrv = nrv_off or nr_off or (standalone and not any_flag)
    nrs = nrs_off or nr_off or (standalone and not any_flag)
    lim = lim28_off
    seq = (("V16",) if nrv else ()) + (("Z16",) if (nrs and lim) else ("Y16",) if nrs else ("H16",) if lim else ())
    return seq if applying else tuple(k[:-2] + "17" for k in reversed(seq))
WINDOW_SETS = APPLY_SETS + PUTBACK_SETS + ("test1", "test2")       # the forms --a6700-window goes with (W5 / W6 in the place of L5 / L6)
KIT_VERSION = "0.5"                           # shown by every launcher and by this script's first line (publish/publish_zve10ii.py checks it is its own)
TESTS = ("test1", "test2")
EXPECT = {"test1": "the taller sensor window (5952x3968, or 5952x3876 with --a6700-window) with the stock output size. Expected: a steady picture on MOVIE and 3840x2160 clips that hold the 3:2 window squeezed.",
          "test2": "diagnostic 1 plus the output size 3840x2560, WITHOUT the encoder step. Expected, and the correct result: a steady picture, and a recording that "
                   "STOPS BY ITSELF AFTER ABOUT A SECOND (the encoder is still set for 2,160 rows)."}
# what the result means and what to run next, said once the diagnostic has run
AFTER = {"test1": ("A steady picture and a clip that records mean the sensor takes the taller window: the first two steps of open gate work on this camera.",),
         "test2": ("A recording that stopped by itself after about a second is the EXPECTED result: the output size took effect and the encoder step is not applied.",
                   "This state is not for recording, and nothing is wrong with the camera.")}
# 2026-12-23: K16 of the kits before 0.4 set the saved scaler unit-count byte to 3 (zve10m2_run.py, THE SAVED 5.7K SETTING). The 5.76K put back ends with UC16, so
# that it also undoes a camera on which an earlier kit's step was applied; clear-57k-setting is UC16 alone, after the read-only check.
CLEAR57, CLEAR57_FORM = "UC16", "clear-57k-setting"
STEPS[CLEAR57_FORM] = (CLEAR57,)
UNITS_NOTES = ("  NEW FORM, NOT YET RUN ON A CAMERA (kit 0.4, emulated only): the four scaler units now come from one changed instruction in memory, not from a",
               "  setting that the camera saves. If this camera ever had the 5.76K state from a kit before 0.4: run clear_5.7k_setting once",
               "  (README, The saved 5.7K setting).")
CLEAR57_TEXT = ("The 5.76K step of kits before 0.4 set one byte (how many scaler units the camera uses) that the camera SAVES when it is",
                "  switched off. Taking the battery out does not clear it. With it left behind, a mode that runs on fewer scaler units can restart the camera:",
                "  on a tester's FX30, S&Q in HD at 240 fps did.",
                "  This writes that byte back to the camera's own 0, and only if it reads 3. If it is 0 already it says NOTHING TO DO.",
                "  Cold boot first (battery out for 10 seconds) if an open-gate state is applied: a 5.76K state of an earlier kit needs the byte.",
                "  Emulated; THIS STEP HAS NOT RUN ON A CAMERA YET. The same byte set to 0 over USB, then a switch-off with the power switch, cured that FX30",
                "  (17 December 2026).")
CLEAR57_SAVE_STEPS = ["To make it stick (the camera writes this setting to its own storage when it is switched off, and loads it at every start):",
                      "  1. Unplug the USB cable.",
                      "  2. Switch the camera off with the POWER SWITCH. Do not take the battery out to switch it off: the old value would stay saved.",
                      "  3. Wait 10 seconds with the switch at OFF.",
                      "  4. To check: take the battery out for 10 seconds, put it back, switch on, and run this once more. It must say 'nothing to do'."]
FLAG_SAVE_STEPS = ("To make it stick (the camera saves this flag when it is switched off, and loads it at every start), the way santiagoospy did it (issue 7):",
                   "  1. Unplug the USB cable and leave the camera switched on, on Movie, for about 10 seconds.",
                   "  2. Switch it off with the POWER SWITCH and wait 30 seconds.",
                   "  3. Take the battery out for 10 seconds, put it back, switch on, and run dump_info: it must not mention the flag any more.")
RUNNER = HERE / "zve10m2_run.py"
LISTER = HERE.parent / "CT1_usb_first_contact" / "ct1_stage2_service.py"
STILL = "STILL (the camera's Still/Movie/S&Q mode on Still)"
MOVIE = "MOVIE (the Still/Movie/S&Q mode on Movie; File Format XAVC HS 4K or XAVC S 4K; 24p, or 25p on PAL)"
# Where the Still/Movie/S&Q mode has to be (kit 0.5). On the two ZV-E10 IIs that record with this kit the steps went in on Movie and the mode stayed there
# (Liancycling, issue 6: on Movie from before the cold boot; giovaaaaar, issue 14); a change of mode with the steps in place restarts the camera or breaks the
# picture, on theirs as well. Until kit 0.4 this script asked for Still and then the switch to Movie. L13's own check (is the movie memory in use?) passes on
# Movie too, and writes nothing if it does not.
BEFORE_APPLY = ("Before you go on (this is how the ZV-E10 II of issue 6 records; the one of issue 14 applies on Movie and stays there too):",
                "  1. Set the camera up first: the Still/Movie/S&Q mode on Movie, File Format XAVC HS 4K, 24p (25p on PAL), SteadyShot Off, proxy recording",
                "     Off, your exposure set, the lens on, a charged battery and a card in.",
                "  2. Unplug USB, take the battery out for 10 seconds, put it back and switch on. The camera starts in Movie: leave it there.",
                "  3. Connect USB (USB Connection Mode: Mass Storage), then go on here.",
                "  (If step L13 stops because the movie memory is in use, it has written nothing: do the same with the mode on Still, and set Movie after the steps.)",
                "  (If the open-gate state is already applied in this power-on, its steps will say NOTHING TO DO: that is fine.)")
BEFORE_REPLUG = ("Before you go on: with --replug the picture comes back between the steps, so this way needs the camera in %s:" % STILL,
                 "  a cold boot (USB unplugged, battery out for 10 seconds) with the mode on Still, a charged battery, and no Movie or S&Q before the last step.",
                 "  Then set Movie. On several ZV-E10 IIs that switch restarts the camera: without --replug the mode can stay on Movie all the time.")
LEAVE_MODE = "Leave the Still/Movie/S&Q mode where it is: with the open gate in place a change of mode can restart the camera."
CONNECT = "connect USB (USB Connection Mode: Mass Storage)."


def say(text=""):
    print(text, flush=True)


def sessions():
    """Saved sessions of this kit, newest first: (folder, manifest)."""
    root = c.PRIVATE_ROOT
    out = []
    if root.is_dir():
        for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True):
            try:
                out.append((folder, json.loads((folder / "manifest.json").read_text(encoding="utf8"))))
            except (OSError, ValueError):
                continue
    return out


def last_check():
    """The newest saved read-only check of this kit that fetched a result: (folder name, ready?) or None. A check that stopped before the
    camera answered says nothing and is skipped. A check made with another kit does not count: its header is not this helper's."""
    for folder, man in sessions():
        res = man.get("results", {})
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if res.get("which") in ("check", "dump") and f:       # a dump makes every check the check makes, and gives the same verdict
            current = any(v in f.get("header", "") for v in zve10m2_run.READ_LABELS) and zve10m2_run.HEADER_ID in f.get("header", "")
            return folder.name, current and bool(f.get("ready")) and not f.get("identity_differs"), f.get("panel")
    return None


def last_result_sha():
    """The SHA-256 of the result the newest session fetched: the runner deletes a result left on the RAM disk only if it has this hash."""
    for _, man in sessions():
        try:
            return man["results"]["ct6"]["result"]["sha256"]
        except (KeyError, TypeError):
            continue
    return None


def usb_state():
    r = subprocess.run([sys.executable, "-I", "-B", str(LISTER), "--list"], capture_output=True, text=True, encoding="utf8", errors="replace", cwd=str(LISTER.parent))
    import re
    m = re.search(r"libusb sees: (\d+) Sony mass-storage device\(s\).*?, (\d+) Sony service device\(s\)", r.stdout)
    if not m:
        return "other"
    return "drive" if int(m.group(1)) == 1 and int(m.group(2)) == 0 else "service" if int(m.group(2)) else "other"


def how_to_connect(what, replug=False):
    """The camera's state for this run, said when it is not on USB yet."""
    if what == CLEAR57_FORM or (replug and what in APPLY_SETS + TESTS):
        return "Turn it on in %s, then %s" % (STILL, CONNECT)
    if what in APPLY_SETS + TESTS:
        return "Turn it on with the mode on Movie (the order above), then %s" % CONNECT
    return "Leave it switched on, in the mode it is in, and %s" % CONNECT


def wait_for_drive(first, how=CONNECT, timeout=600):
    asked, end = False, time.time() + timeout
    while usb_state() != "drive":
        if not asked:
            say()
            if first:
                say("The camera is not showing as a USB drive. %s" % (how[0].upper() + how[1:]))
            else:
                say(">>> Unplug the USB cable from the camera and plug it in again.")
                say(">>> Do NOT power the camera off or pull the battery: that would leave the steps half done.")
            say("Waiting for the camera (Ctrl+C to stop) ...")
            asked = True
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def wait_for_replug(timeout=900):
    """Wait until the camera has been unplugged and shows up as a USB drive again. False on timeout. A camera that restarts by itself looks the same
    from here: it leaves USB and comes back (issue 17: the closing dump of test1 ran before the cable was touched). The dump tells the two apart."""
    end = time.time() + timeout
    while usb_state() != "other":                    # still plugged in, as a drive or in service mode
        if time.time() > end:
            return False
        time.sleep(1)
    while usb_state() != "drive":
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def movie_session(test=None):
    """The closing read-only session, taken in movie mode: whether the steps are still in place, the window the sensor is programmed with, the panel
    type, and the crash record of a camera that restarted by itself. True / False: still in place or not; None: not known."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: whether the steps are still in place, the sensor's state in Movie and the rear panel's type.")
    say(">>> 1. Unplug the USB cable.")
    say(">>> 2. Leave the camera on Movie and change nothing else. (If you applied with the mode on Still: set it to Movie now.)")
    if test:
        say("       Watch the rear screen for ten seconds. Write down: a picture? flashing? red or purple? does the camera switch itself off and on?")
        say("       If there is a steady picture: press REC, record about five seconds, press REC again.")
        if test == "test2":
            say("       In this diagnostic the recording is EXPECTED to stop by itself after about a second (there is no encoder step). That is the correct result.")
        say("       If the camera restarts by itself: do NOT pull the battery. Wait until it is on again, leave it on Movie.")
    else:
        say("       Look at the rear screen for five seconds and remember what it shows (the whole 3:2 picture? anything wrong?).")
    say(">>> 3. Plug the USB cable in again, still on Movie (after a restart too; choose Mass Storage if the camera asks).")
    say(">>> Do NOT switch the camera off: that may remove the patch.")
    say("(A camera that restarts by itself leaves USB and comes back too: this then goes on before you have unplugged anything, and the dump says so.)")
    say("Waiting for the unplug and the replug (Ctrl+C to stop; that changes nothing on the camera) ...")
    if not wait_for_replug():
        say("The camera did not come back as a USB drive, so it is not known whether the steps are still in place. Run dump_info to see.")
        return None
    cmd = [sys.executable, "-I", "-B", str(RUNNER), "dump", "--go", "--firmware-shown", FIRMWARE]
    clear = last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = step_outcome()
    say()
    if rc or which != "dump" or not f:
        say("The read-only session did not finish, so it is not known whether the steps are still in place. Run dump_info to see.")
        return None
    decoded = f.get("decoded") or {}
    for line in zve10m2_run.movie_notes(decoded):
        say(line)
    gone = zve10m2_run.all_stock(f)
    if gone:
        say("THE STEPS ARE NOT IN PLACE ANY MORE: the camera has started again since (WHAT THIS SAYS, above). A clip you record now is an ordinary one.")
    say(">>> Unplug USB now.")
    return not gone


def step_outcome():
    for _, man in sessions():
        f = man.get("results", {}).get("ct6", {}).get("result", {}).get("s3")
        return (man.get("results", {}).get("which"), f) if f else (None, None)
    return None, None


def stop_hints(k, f):
    """What a step's refusal means, from its result's lines (the same lines in both ways of running)."""
    text = " ".join((f or {}).get("problem_lines", []) + [str((f or {}).get("outcome_line"))])
    if k == "L13" and "nothing is written" in text:
        say("L13 refuses while the movie memory is in use with the camera's own sizes: cold boot (USB unplugged, battery out for 10 seconds), then apply again.")
        say("  If it refuses again with the mode on Movie: cold boot with the mode on Still, apply, and set Movie after the steps.")
    if k in ("L5", "W5") and "nothing is written" in text:
        say("L5 (the exact 3:2 window) and W5 (--a6700-window) change the same places: put the other one back first, or cold boot.")
    if k in ("K16", "K19", "J19", "L16", "L19", "N19") and "nothing is written" in text:
        say("The states of apply and apply57 cannot be mixed: put the other one back first, or cold boot.")
    if k in ("S17", "U38") and "nothing is written" in text:
        say("If the De-Squeeze menu (--dsq-menu) was applied in this power-on: choose 3:2 in it, then run this put back again with --dsq-menu")
        say("  (the menu's put back U38 goes first). Or cold boot: battery out for 10 seconds.")
    if k in ("R16", "R17") and "nothing is written" in text:
        say("R16 / R17 expect drvparam vtable slot +0x10 (0x00d5ce68) and its guards to match stock or keeprec_zve10m2_v1: cold boot, then apply again.")
    if k == "P17" and "nothing is written" in text:
        say("P17 expects the debug flag word 0x015ff16c and the CAM_VD_SEQUENCE guards to match stock or novdpanic_zve10m2_v1: cold boot, then run the put back again.")
        say("  The camera saves this word, so a battery pull may not clear it: README, The withdrawn freeze option.")

    if k == CLEAR57:
        say("If it says 'nothing is written': the saved 5.7K setting holds neither 3 nor the camera's own 0, or its surroundings are not as expected.")


# ------------------------------------------------------------ one USB session (one_session.py, 2026-11-29)

NOT_READY_TEXT = b"zve10m2read zve10m2read_v1 check for ZV-E10M2 1.02; read-only\n== summary\nVERDICT NOT READY (simulated)\n== done\n"


PANEL_4X3_TEXT = NOT_READY_TEXT.replace(b"VERDICT NOT READY (simulated)", b"VERDICT READY (simulated)").replace(
    b"== summary", b"== panel types (3 = 3:2, 2 = 4:3, 1 = 16:9)\npanel rear 2 second 0\n== summary")


def panel_ok(panel):
    """The screen step is for a 3:2 rear panel: (ok, text) from the panel-type line of a read-only check."""
    if not panel:
        return False, "the read-only check has no panel-type line: the screen step S16 is not sent. Run again with --no-screen"
    if panel.get("rear") != 3:
        return False, ("the rear panel reads type %s (%s), not 3 (3:2): the screen step S16 does not fit it and is not sent. Run again with "
                       "--no-screen, and please report this" % (panel.get("rear"), zve10m2_run.PANEL_NAMES.get(panel.get("rear"), "unknown")))
    return True, "rear panel type 3 (3:2)"


def check_ready(facts, screen=False):
    """The read-only check as last_check() reads a saved one: this kit's helper, this camera's software, VERDICT READY; and, for a plan with
    the screen step, rear panel type 3. (ok, text)"""
    f = facts.get("s3") or {}
    head = f.get("header", "")
    current = any(v in head for v in zve10m2_run.READ_LABELS) and zve10m2_run.HEADER_ID in head
    ok = bool(facts.get("header_ok")) and current and bool(f.get("ready")) and not f.get("identity_differs")
    if not ok:
        return False, "%s: nothing is written unless the read-only check says READY" % f.get("verdict", "no verdict line")
    if screen:
        pok, ptext = panel_ok(f.get("panel"))
        if not pok:
            return False, "%s, but %s. Nothing is written" % (f.get("verdict"), ptext)
        return True, "%s; %s" % (f.get("verdict"), ptext)
    return True, f.get("verdict", "VERDICT READY")


def one_session_plan(steps, applying):
    """The read-only check first for a run that writes (nothing is written unless it says READY), then the steps."""
    return (("check",) if applying else ()) + tuple(steps)


def kit_adapter(plan):
    import one_session as osn
    screen = "S16" in plan
    return osn, osn.KitAdapter(zve10m2_run.R, zve10m2_run.c, zve10m2_run, check_ok=lambda facts: check_ready(facts, screen),
                               name="zve10m2_one_session_%dsteps" % len(plan))


def one_session_selftest(plan):
    """The whole plan as ONE session on the simulated camera (one_session.selftest). Nothing is sent to any device."""
    osn, ad = kit_adapter(plan)
    libs = osn.libraries(plan, ad)
    good, bad = osn.selftest(plan, libs, ad)
    if plan[0] == "check":                                         # this kit's gates: a check that does not allow the run stops before any write
        cases = [(NOT_READY_TEXT, "the read-only check says NOT READY: the session stops after it, no write step is sent")]
        if "S16" in plan:
            cases.append((PANEL_4X3_TEXT, "the read-only check says READY but reads rear panel type 2 (4:3): the session stops after it, no write step "
                                          "is sent (the screen step is for a 3:2 panel)"))
        for canned, text in cases:
            keep = zve10m2_run.run_helper
            zve10m2_run.run_helper = lambda data, canned=canned, keep=keep: (canned, "canned") if zve10m2_run.WHICH == "check" else keep(data)   # use() puts it in the runner
            try:
                s, sim, stopped = osn.simulate(plan, libs, ad)
            finally:
                zve10m2_run.run_helper = keep
            writes = [e["name"] for e in s.events if e["kind"] == "service_out"].count("SET_FILE2")
            (good if stopped and writes == 1 else bad).append(text)
    for line in good:
        say("PASS  one session: " + line)
    for line in bad:
        say("FAIL  one session: " + line)
    if bad:
        raise SystemExit("STOP: the one-session self-test failed. Nothing was sent to any device.")
    say("The %d steps in ONE session on the simulated camera: every check passed. Nothing was sent to any device." % len(plan))


def one_session_apply(what, plan, shown, applying):
    """Every step in ONE USB session: one wait for the camera, the read-only check first (a run that writes), no replug. Stops at the first
    step that is not done; a step whose undo did not complete always stops."""
    try:
        ready = wait_for_drive(True, how_to_connect(what))
    except KeyboardInterrupt:
        ready = False
    if not ready:
        say()
        say("STOPPED: the camera did not show up as a USB drive. Nothing was sent.")
        raise SystemExit(1)
    osn, ad = kit_adapter(plan)
    libs = osn.libraries(plan, ad)
    say()
    say("All %d steps in ONE USB connection (no replug)%s. Each library is the pinned one; the session stops at the first step that is not"
        % (len(plan), ", the read-only check first" if plan[0] == "check" else ""))
    say("done. Before it, the whole plan runs on the simulated camera, and each library passes its own refusals and self-test.")
    import platform
    res = osn.run_live(plan, libs, ad, shown, first_clear=last_result_sha(),
                       record={"which": "one_session", "model": zve10m2_run.MODEL, "what": what, "kit_version": KIT_VERSION,
                               "pc": {"platform": platform.platform(), "python": sys.version.split()[0]}})
    rec = res.get("one_session") or {}
    for n, e in enumerate(rec.get("steps", []), 1):
        say("Step %d (%s): %s." % (n, e.get("step"), e.get("text")))
    if rec.get("done") == len(plan):
        return
    n = rec.get("stopped_at")
    say()
    say("STOPPED %s: %s." % ("at step %d (%s)" % (n, plan[n - 1]) if n else "before the first step", res.get("one_session_stop") or "see the lines above"))
    last = (rec.get("steps") or [{}])[-1]
    checked = plan[0] == "check" and rec.get("done", 0) >= 1
    written = rec.get("done", 0) - (1 if checked else 0)          # write steps that passed
    if plan[0] == "check" and not checked:
        say("The read-only check did not say READY (or did not finish), or it read a rear panel the screen step does not fit: NOTHING WAS")
        say("  WRITTEN. Its lines are above. If it says the rear panel is not type 3: run the same launcher's no-screen form (--no-screen), and report the panel line.")
        say("Start from a cold boot (USB unplugged, battery out for 10 seconds) with the mode on %s, and run this again." % ("Still" if what == CLEAR57_FORM else "Movie"))
        say("(If an open-gate state of this kit is applied in this power-on, the check says NOT READY: put it back, or pull the battery, first.)")
    else:
        if what == CLEAR57_FORM:
            say("The saved 5.7K setting was not cleared.")
        elif written == 0:
            say("No step of this run was %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
        else:
            say("Steps before it are %s, the rest are not. To be sure of the camera's state: cold boot it (battery out for 10 seconds)."
                % ("applied" if applying else "put back"))
            say("If the camera does not take a second library in one session, run this again after a cold boot with --replug.")
        stop_hints(last.get("step"), ((last.get("ct6") or {}).get("result") or {}).get("s3"))
    ct6 = last.get("ct6") or {}
    if ct6.get("library_sent") and ct6.get("library_on_camera_after") is not False:
        say("This step's library may still be on the camera's service partition (a cold boot does not remove it). It is not loaded again")
        say("  by itself, and the next run of any launcher of this kit deletes it before doing anything else.")
    say("Please send the newest folders in camera_private.")
    raise SystemExit(1)


# kit 0.2: the De-Squeeze Display menu (dsqmenu_zve10m2_v1). It drives the preview lines S16 sets up, so with --dsq-menu it goes last,
# after S16; its put back goes before S17.
DSQ_MENU, DSQ_MENU_PUTBACK = "U37", "U38"
APPLYING = APPLY_SETS + ("screen",) + TESTS               # the forms that write: their session starts with the read-only check


def plan(a):
    """The steps of a run, from the form and its options (a: what, no_screen, no_meta, a6700_window, keep_records, no_vdseq_panic): the launchers,
    the app and the publish's verify all take a run's steps from here."""
    steps = STEPS[a.what]
    if a.no_screen and a.what not in APPLY_SETS + PUTBACK_SETS:
        raise SystemExit("--no-screen goes with apply, apply57 or their putbacks. Nothing was sent.")
    if a.no_meta and a.what not in APPLY_SETS:
        raise SystemExit("--no-meta goes with apply or apply57 (the put backs L20 / K20 put back either encoder step). Nothing was sent.")
    if a.a6700_window and a.what not in WINDOW_SETS:
        raise SystemExit("--a6700-window goes with apply, apply57, their putbacks or a test. Nothing was sent.")
    if getattr(a, "keep_records", False) and a.what not in WINDOW_SETS:
        raise SystemExit("--keep-records goes with apply, apply57, their putbacks or a test. Nothing was sent.")
    if getattr(a, "no_vdseq_panic", False) and a.what not in PUTBACK_SETS:
        raise SystemExit("--no-vdseq-panic was withdrawn in kit 0.5: it turned the camera's restart into a freeze, and the camera saves the flag it set. It only goes "
                         "with putback or putback57 now, to clear that flag (README, The withdrawn freeze option). Nothing was sent.")
    if a.no_meta:
        steps = tuple({"L19": "N19", "K19": "J19"}.get(k, k) for k in steps)
    if a.a6700_window:
        steps = tuple({"L5": "W5", "L6": "W6"}.get(k, k) for k in steps)
    if getattr(a, "keep_records", False):
        expanded = []
        for k in steps:
            if k in ("L6", "W6"):
                expanded.append("R17")
            expanded.append(k)
            if k in ("L5", "W5"):
                expanded.append("R16")
        steps = tuple(expanded)
    if not a.no_screen:
        if a.what in APPLY_SETS:
            steps = steps + STEPS["screen"]
        elif a.what in PUTBACK_SETS:
            steps = STEPS["screen-putback"] + steps
    if getattr(a, "dsq_menu", False):                 # the De-Squeeze Display menu: after S16, or its put back before S17
        if "S16" in steps:
            steps = steps + (DSQ_MENU,)
        elif "S17" in steps:
            steps = (DSQ_MENU_PUTBACK,) + steps
        else:
            raise SystemExit("--dsq-menu goes with a form that has the screen step (apply, apply57, screen, or their put backs; not with --no-screen). Nothing was sent.")
    if getattr(a, "no_vdseq_panic", False):           # P16, the step that set the flag, is withdrawn (kit 0.5); its put back stays
        steps = ("P17",) + steps
    if getattr(a, "bright_mag", False) and a.what in WHOLE:
        steps = steps + STEPS["brightmag"] if a.what in APPLY_SETS else STEPS["brightmag-putback"] + steps
    any_nr = getattr(a, "nr_off", False) or getattr(a, "nrv_off", False) or getattr(a, "nrs_off", False) or getattr(a, "lim28_off", False)
    if a.what in NR_STATES:
        steps = nr_steps(a.what == "nr-off", a.nr_off, a.nrv_off, a.nrs_off, a.lim28_off, standalone=True)
    elif any_nr and a.what in WHOLE:
        extra_nr = nr_steps(a.what in APPLY_SETS, a.nr_off, a.nrv_off, a.nrs_off, a.lim28_off, standalone=False)
        steps = steps + extra_nr if a.what in APPLY_SETS else extra_nr + steps
    return steps


CREDIT = ["%s %s (build %s) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern" % (c.KIT_NAME, c.KIT_VERSION, c.KIT_BUILD),
          "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."]


def main():
    for line in CREDIT:                                                     # Appropriate Legal Notices (GPL-3.0 section 0; NOTICE term 1b)
        say(line)
    say()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", choices=sorted(STEPS))
    ap.add_argument("--dry-run", action="store_true", help="show the steps and what each would send; nothing is sent")
    ap.add_argument("--no-screen", action="store_true", help="with an apply or putback: without the screen step")
    ap.add_argument("--selftest", action="store_true", help="each step's self-test on the simulated camera, and the whole run as ONE simulated session; nothing is sent")
    ap.add_argument("--replug", action="store_true", help="the old way: each step in its own USB session, with an unplug and replug in between "
                                                          "(and the newest saved check_readonly must say READY first)")
    ap.add_argument("--movie-check", action="store_true", help="after an apply, screen or a test: end with the read-only dump on MOVIE (a second connection)")
    ap.add_argument("--no-movie-session", action="store_true", help="without the closing read-only session: the default since 2026-11-29 (kept for old launchers)")
    ap.add_argument("--no-meta", action="store_true", help="with apply or apply57: the encoder step without the MP4 header sizes (N19, J19); the headers keep saying 3840x2160")
    ap.add_argument("--dsq-menu", action="store_true", help="one more step after the screen step S16: the De-Squeeze Display menu (dsqmenu_zve10m2_v1, U37); "
                                                            "with a put back form: the menu's put back first (U38)")
    ap.add_argument("--a6700-window", action="store_true", help="with an apply, a putback or a test: the A6700 contributor's sensor window (W5 / W6, 5952x3876 from row 214) "
                                                                "in the place of the default exact 3:2 window (L5 / L6)")
    ap.add_argument("--keep-records", action="store_true", help="with apply, apply57, their putbacks or a test: R16 right after L5 / W5 (R17 before L6 / W6) "
                                                                "to keep stored_records intact across drive-mode switches")
    ap.add_argument("--no-vdseq-panic", action="store_true", help="only with putback or putback57: P17 goes first and clears the flag that this option of kits 0.2 to 0.4 set. The "
                                                                  "option itself (P16) was withdrawn in kit 0.5: testers' cameras froze instead of restarting, and the camera SAVES the flag, "
                                                                  "so it can outlast a battery pull")
    ap.add_argument("--bright-mag", action="store_true", help="with apply/apply57: unlock Focus Magnifier during Bright Monitoring (G37, brightmag_zve10m2_v1); "
                                                              "with putback/putback57: put it back first (G38)")
    ap.add_argument("--brightmag-only", action="store_true", help="apply only the Bright Monitoring Focus Magnifier step (G37; standalone or on top of an open-gate state)")
    ap.add_argument("--brightmag-putback", action="store_true", help="put back only the Bright Monitoring Focus Magnifier step (G38)")
    ap.add_argument("--nr-off", action="store_true", help="disable temporal 3DNR (V16/V17) and spatial NR (Y16/Y17) in video")
    ap.add_argument("--nrv-off", action="store_true", help="disable temporal 3DNR (V16/V17) in video")
    ap.add_argument("--nrs-off", action="store_true", help="disable spatial NR (Y16/Y17, or Z16/Z17 with --lim28-off) in video")
    ap.add_argument("--lim28-off", action="store_true", help="disable high-ISO LIM28 spatial clamping (H16/H17, or Z16/Z17 with --nrs-off/--nr-off)")
    a = ap.parse_args()
    if a.brightmag_only and a.brightmag_putback:
        raise SystemExit("--brightmag-only and --brightmag-putback do not go together. Nothing was sent.")
    if a.brightmag_only or a.brightmag_putback:
        alone = "brightmag" if a.brightmag_only else "brightmag-putback"
        if a.what not in (None, alone):
            raise SystemExit("--%s runs the Bright Monitoring step alone: it does not go with %s (use --bright-mag with apply or putback). Nothing was sent."
                             % ("brightmag-only" if a.brightmag_only else "brightmag-putback", a.what))
        a.what = alone
    if a.what is None:
        ap.error("say what to run: one of %s, or --brightmag-only / --brightmag-putback" % ", ".join(sorted(STEPS)))
    if a.bright_mag and a.what not in WHOLE + ("brightmag", "brightmag-putback"):
        raise SystemExit("--bright-mag goes with apply, apply57, putback or putback57 (alone: brightmag / brightmag-putback). Nothing was sent.")
    any_nr = a.nr_off or a.nrv_off or a.nrs_off or a.lim28_off
    if any_nr and a.what not in WHOLE + NR_STATES:
        raise SystemExit("NR flags (--nr-off/--nrv-off/--nrs-off/--lim28-off) go with apply, apply57, putback, putback57, nr-off or nr-putback. Nothing was sent.")
    if a.movie_check and a.no_movie_session:
        raise SystemExit("--movie-check and --no-movie-session say opposite things. Nothing was sent.")
    if a.what == CLEAR57_FORM and (a.replug or a.movie_check):
        raise SystemExit("%s goes in one USB session: leave out --replug and --movie-check. Nothing was sent." % a.what)
    steps = plan(a)
    applying = a.what in APPLYING
    closing = a.what in APPLY_SETS + ("screen",) + TESTS
    for k in steps:                                  # every library must be the pinned one before anything starts
        name, sha, _ = zve10m2_run.WRITE_STEPS[k]
        p = zve10m2_run.S3 / name
        if not p.is_file() or c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    movie = closing and a.movie_check
    oplan = one_session_plan(steps, applying or a.what == CLEAR57_FORM)
    say("ZV-E10 II open gate kit %s (firmware %s): zve10m2_apply.py %s" % (KIT_VERSION, FIRMWARE, " ".join(sys.argv[1:])))
    say("ZV-E10 II 1.02, %s: %d steps, %s" % (a.what, len(steps), "one USB session per step, with a replug in between" if a.replug else
                                           "all in ONE USB session" + (", after the read-only check in the same session" if oplan[0] == "check" else "")))
    if not a.replug and oplan[0] == "check":
        say("  0. check  %s  (library %s...)" % ("the read-only check: nothing is written unless it says VERDICT READY"
                                                 + (" and reads rear panel type 3 (3:2: the screen step)" if "S16" in steps else ""), zve10m2_run.PINS["check"][1][:16]))
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, zve10m2_run.WRITE_STEPS[k][2], zve10m2_run.WRITE_STEPS[k][1][:16]))
    if a.what == "brightmag" or (a.bright_mag and a.what in APPLY_SETS):
        for line in BRIGHTMAG_NOTES:
            say("     " + line)
    if a.what == "nr-off" or (any_nr and a.what in APPLY_SETS):
        for line in NR_NOTES:
            say("     " + line)
    if movie:
        say("  then one read-only session (dump) on MOVIE: whether the steps are still in place, the sensor's window and the panel type. Nothing is written in it.")
    elif a.movie_check:
        say("  (--movie-check goes with an apply, screen or a test: there is no closing session after %s)" % a.what)
    if a.dry_run or a.selftest:
        mode = "--selftest" if a.selftest else "--dry-run"
        for k in (oplan if not a.replug else steps):
            say()
            say("--- %s, %s:" % (k, "its self-test on the simulated camera" if a.selftest else "what the session would send"))
            r = subprocess.run([sys.executable, "-I", "-B", str(RUNNER), k, mode], capture_output=True, text=True, encoding="utf8", errors="replace")
            out = (r.stdout.rstrip() or r.stderr.rstrip()).splitlines()
            say("\n".join(out[-4:] if a.selftest else out))
            if r.returncode or (a.selftest and not any("all checks passed" in x for x in out)):
                raise SystemExit("STOP: %s's %s failed:\n%s" % (k, mode, (r.stderr or r.stdout)[-1200:]))
        if not a.replug:
            say()
            one_session_selftest(oplan)
        say()
        say("Self-test only: nothing was sent to any device." if a.selftest else "Dry run only: nothing was sent to any device.")
        return
    chk = last_check()
    if a.replug and applying:                        # in one session the check runs first in the same connection instead
        if chk is None or not chk[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first and get VERDICT READY. Nothing was sent."
                             % ("does not exist" if chk is None else "(%s) does not say READY" % chk[0]))
        if "S16" in steps:
            pok, ptext = panel_ok(chk[2])
            if not pok:
                raise SystemExit("The newest saved read-only check (%s): %s. Nothing was sent." % (chk[0], ptext))
    say()
    say("This WRITES into the running camera's memory (not its firmware%s)." % (", not its settings" if not {CLEAR57, "P17"} & set(steps) else ""))
    if CLEAR57 in steps and a.what != CLEAR57_FORM:
        say("  Its last step (UC16) looks at one setting that the camera saves, which the 5.76K step of kits before 0.4 left at 3, and puts it back to 0.")
    if applying:
        say("WHAT TESTERS FOUND on the ZV-E10 II (README): the steps go in, and two cameras then record open gate with this kit. On eight others the camera")
        say("  restarted by itself: on entering Movie, on REC, or as soon as the USB session ended. Why is not known. A restart puts everything back to stock,")
        say("  and no lasting harm is known from it. Each step writes nothing unless its bytes are exactly the stock bytes.")
    if a.what == CLEAR57_FORM:
        for line in CLEAR57_TEXT:
            say(line)
    elif a.what == "brightmag-check":
        say("This only READS: G36 reports what the Bright Monitoring site and 6 guards in appFw.so hold now. Nothing is written.")
    else:
        say("This WRITES into the running camera's memory (not its firmware, not its settings).")
    say("NOT YET RUN ON A ZV-E10 II. Every site was compared with the 1.02 update's files and each step was emulated, but these libraries")
    say("  have not run on this camera. Its sensor family records open gate on FX30s with the same window. A restart is possible and harmless")
    say("  (the patch is gone after it). Each step writes nothing unless its bytes are exactly the stock bytes.")
    if a.what in TESTS:
        say("This is DIAGNOSTIC %s (%s), NOT A STATE TO SHOOT WITH: it applies only the first steps of open gate, to show which step a camera" % (a.what[-1], " + ".join(steps)))
        say("  does not take. For open gate itself use open_gate_apply. What it does: %s" % EXPECT[a.what])
    elif a.what == "apply57":
        say("apply57 is the 5.76K state (5760x3840 files at 24p, or 25p on PAL, 300 Mbps, no B frames). It cannot follow apply: put that back first,")
        say("  or cold boot. 5.76K clips are not set up to play in the camera: do NOT open playback while it is applied (check them on a computer).")
        for line in UNITS_NOTES:
            say(line)
    elif "P17" in steps:
        say("It can follow the matching apply of this kit, or run on a camera where nothing is applied: then only the flag is cleared, and the other steps say")
        say("  NOTHING TO DO. Do not apply open gate just for this: while the flag is set, the camera freezes if the picture fails.")
    elif a.what in BRIGHTMAG:
        say("brightmag_zve10m2_v1 is OFFLINE-EMULATED ONLY (not yet run on physical hardware). Independent of open-gate steps; modifies")
        say("  only appFw.so in RAM (Focus Magnifier during Bright Monitoring).")
    elif a.what in NR_STATES:
        say("nroff_zve10m2_v1 is OFFLINE-EMULATED ONLY (not yet run on physical hardware). Independent of open-gate steps; modifies")
        say("  only cpapp-b.bin .text (< 0xbc4000) in coprocessor RAM.")
    elif not applying:
        say("It has to follow the matching apply of this kit.")
    if a.a6700_window:
        say("--a6700-window: the sensor step is W5 (5952x3876 from row 214, the A6700 contributor's window); the picture is 2.4 % too tall.")
    if a.keep_records:
        say("--keep-records: includes R16 (or R17 on putback) to keep L5 / W5 stored_records intact across drive-mode switches.")
    if a.no_vdseq_panic:
        say("--no-vdseq-panic: the first step, P17, clears the flag that this option of kits 0.2 to 0.4 set. The option itself was withdrawn in kit 0.5 (README,")
        say("  The withdrawn freeze option). The camera SAVES this flag, so follow the lines at the end: they make it keep the cleared one.")
    if a.what == CLEAR57_FORM:
        say("KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    else:
        say("A cold boot (USB unplugged, battery out for 10 seconds) returns the camera to stock%s. The power switch alone can leave a"
            % (", except the flag of --no-vdseq-panic" if "P17" in steps else ""))
        say("mixed state (issue 6), so KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    if a.what in APPLY_SETS + TESTS:
        for line in (BEFORE_REPLUG if a.replug else BEFORE_APPLY):
            say(line)
    elif a.what == CLEAR57_FORM:
        say("Before you go on: a charged battery, and the camera in %s." % STILL)
    else:
        say("Before you go on: a charged battery. %s" % LEAVE_MODE)
    if input("Firmware version in the camera's menu: ").strip() != FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % FIRMWARE)
    if input("Type YES to %s: " % ("run the read-only check" if a.what == "brightmag-check" else "write to the camera's memory")).strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    if not a.replug:
        one_session_apply(a.what, oplan, FIRMWARE, applying)
    for n, k in enumerate(steps if a.replug else (), 1):
        if not wait_for_drive(n == 1, how_to_connect(a.what, True)):
            raise SystemExit("The camera did not show up as a USB drive. Stopped before step %d (%s)." % (n, k))
        say()
        say("=" * 78)
        say("Step %d of %d: %s, %s" % (n, len(steps), k, zve10m2_run.WRITE_STEPS[k][2]))
        cmd = [sys.executable, "-I", "-B", str(RUNNER), k, "--go", "--writes-memory", "--firmware-shown", FIRMWARE]
        clear = last_result_sha()
        if clear:
            cmd += ["--clear-result", clear]
        rc = subprocess.run(cmd).returncode
        which, f = step_outcome()
        if rc or which != k or not f or not f.get("ok"):
            say()
            say("STOPPED at step %d (%s): %s" % (n, k, "the session did not finish" if rc or which != k or not f else "outcome " + f["outcome"]))
            say("Steps before it are %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
            stop_hints(k, f)
            say("Please send the newest folders in camera_private.")
            raise SystemExit(1)
    say()
    say("All %d steps passed (%s)." % (len(steps), a.what))
    if applying:
        say("DONE means that every place was written and read back in this USB session. It holds only until the camera restarts. On several ZV-E10 IIs the")
        say("  camera restarts by itself: on entering Movie, on REC, or as soon as the USB session ends (often a red, purple or black screen first). Then")
        say("  everything is back at stock: clips are 3840x2160 again, and dump_info reads stock.")
    if a.what == CLEAR57_FORM:
        say("The setting is at the camera's own value in memory (if UC16 said NOTHING TO DO, it was there already).")
        for line in CLEAR57_SAVE_STEPS:
            say(line)
        return
    if CLEAR57 in steps:
        say("The last step (UC16) looked at the saved 5.7K setting. If it wrote (DONE, not NOTHING TO DO), the change must still be saved by the camera:")
        for line in CLEAR57_SAVE_STEPS[1:4]:
            say(line)
    if a.what == "apply":
        if a.no_meta:
            say("The files' MP4 headers say 3840x2160 (--no-meta): editors may open them squeezed; a remux to 3840x2560 fixes that.")
        else:
            say("The files' MP4 headers (tkhd, stsd, Sony's PROF) now say 3840x2560: editors should open them at 3:2 without a remux.")
        say("In-camera playback of 3840x2560 clips is not set up by this kit (on giovaaaaar's ZV-E10 II they play, issue 14). If a clip says 'Unable to")
        say("  display', do NOT try again (on an FX3 a retry froze the camera); check the clips on a computer.")
    if a.what == "apply57":
        say("The files are 5760x3840. They are not set up to play in the camera (on giovaaaaar's ZV-E10 II playing one froze it, issue 14): check them on a")
        say("  computer. Do not open playback while this is applied.")
    if "U37" in steps:
        say("The De-Squeeze Display menu (U37): MENU, the page of Brightness Setup, De-Squeeze Display: 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1, 1.33V,")
        say("  1.5V, 1.6V, 1.7V, for movie and stills (greyed in playback). It works on giovaaaaar's ZV-E10 II (issue 14). If the item does not appear on")
        say("  yours, nothing else changed; please report it. Before a put back without a cold boot: choose 3:2 in it, then put back with --dsq-menu.")
    if "S16" in steps:
        say("The screen step: on Movie the 3:2 rear screen should now be filled with the whole picture at its true shape. A circle should look round.")
        say("  While it is applied every 16:9 picture is shown stretched to 3:2 (other movie formats look wrong on the rear screen).")
        say("  Please report whether the focus and tracking frames sit on the subject, and what an HDMI monitor shows, if you use one.")
    if "R16" in steps:
        say("Keep stored records (R16): drvparam vtable slot +0x10 (0x00d5ce68) points to stock movs r0, #0; bx lr (0x00136295) so mode switches preserve L5 / W5 stored_records.")
        say("  Testers saw no effect on the restarts (issues 3, 7 and 14).")
    if "P17" in steps:
        say("The flag of the withdrawn option --no-vdseq-panic is cleared in the camera's memory (if P17 said NOTHING TO DO, it was not set).")
        for line in FLAG_SAVE_STEPS:
            say(line)
    if "G37" in steps:
        say("The Bright Monitoring Focus Magnifier step (G37, brightmag_zve10m2_v1) is applied: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.")
    if "G38" in steps:
        say("The Bright Monitoring Focus Magnifier step (G38, brightmag_zve10m2_v1) is put back: stock exclusion at 0x3290a8c restored.")
    if a.what == "brightmag-check":
        f = step_outcome()[1] or {}
        say("The Bright Monitoring Focus Magnifier site: %s." % (f.get("outcome_line") or "see the lines above"))
    if closing:
        in_place = None
        if not movie:
            if a.replug:
                say(">>> Unplug USB and set %s." % MOVIE)
            else:
                say(">>> Unplug USB and leave the camera on Movie. (If you applied with the mode on Still: set it to Movie now.)")
            say(">>> Touch no other dial, menu or lens. Look at the rear screen and record a short clip at once.")
            say(">>> Then plug USB in again, still on Movie, and run dump_info: its last lines say whether the steps are still in place, or whether the camera")
            say("    restarted by itself.")
        else:
            in_place = movie_session(a.what if a.what in TESTS else None)
        say()
        if a.what in TESTS:
            if in_place is False:
                say("The camera restarted, so this diagnostic does not hold on it: it does not take the taller window in this setup.")
            else:
                for line in AFTER[a.what]:
                    say(line)
                say("NEXT, for open gate itself: USB unplugged, battery out for 10 seconds, switch on with the mode on Movie, and run open_gate_apply.")
            say("Please send the newest folders in camera_private, and what the screen did on Movie: a picture (which shape?), flashing,")
            say("  a restart? If it recorded: the clip's properties (size, frame rate), or the clip. To return to stock: USB unplugged, battery out for 10 seconds.")
            return
        if a.what in APPLY_SETS:
            say("The size of a file does not prove open gate. Compare it with an ordinary clip from the same spot: open gate shows more at the top and bottom")
            say("  (README, Is it really open gate).")
        say("Use only XAVC HS 4K or XAVC S 4K at 24p (25p on PAL) while it is applied: other formats and frame rates are not set up and fail.")
        say("Do not switch between Still, Movie and S&Q, change the frame rate or SteadyShot, or swap a lens while it is applied: each of these restarted a tester's camera.")
        say("If the camera restarts: do NOT take the battery out yet (that clears its log). Leave the mode as it is, plug USB in, run dump_info, then send")
        say("  camera_private. If it freezes: take the battery out, there is no other way.")
        say("To return to stock: USB unplugged, battery out for 10 seconds.")


if __name__ == "__main__":
    try:
        main()
    finally:
        say("(ZV-E10 II open gate kit %s, zve10m2_apply.py %s: finished)" % (KIT_VERSION, " ".join(sys.argv[1:2])))
