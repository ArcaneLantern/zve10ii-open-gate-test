# Sony ZV-E10 II (ZV-E10M2) open gate test kit — firmware 1.02

**UNTESTED. Nothing in this kit has run on a ZV-E10 II.** Every step was built from the ZV-E10 II's own firmware 1.02 files and checked
in emulation only. It is a test kit for people who accept that. This is kit 0.4; every launcher shows the kit version when it starts.

What it aims for: a true **3840 x 2560 (3:2) recording of the whole APS-C sensor** in XAVC HS 4K and XAVC S 4K at 24p (23.98p), or 25p
on a PAL camera, with the rear screen showing the picture at 3:2. A second state records **5760 x 3840** (300 Mbps, no B frames).
Kit 0.2 adds a **De-Squeeze Display menu** for anamorphic lenses (below).

Everything is written into the running camera's **memory** over USB. Nothing is written to the firmware or to the settings. A cold boot
(battery out for 10 seconds) returns the camera to stock.

**If you used 5.7K (5760 x 3840) from a kit before 0.4, clear one setting the camera saved** (taking the battery out does not): see "The saved 5.7K setting" below. With it left behind, S&Q in HD at 240 fps restarted a tester's FX30.

## Where it comes from

The ZV-E10 II has the sensor family of the A6700 and FX30. Its sensor tables are the A6700's (three pairs of drive-mode names are
swapped on this body), and its encoder and MP4 writer are the ZV-E1's. So this kit is the A6700 / FX30 open gate rebuilt on the
ZV-E10 II's own files:

- the sensor window is the **FX30 kit's exact 3:2 window** (5952 x 3968 from row 94), which records on FX30s;
- `open_gate_apply_a6700_window` uses the window an A6700 contributor chose instead (5952 x 3876 from row 214; its picture is 2.4 %
  too tall). Use it only if the default does not work;
- the 4K encoder step holds the same bytes as the ZV-E1 kit's design that records on a ZV-E1; the 5.7K encoder step is the FX30 kit's
  300 Mbps form.

## De-Squeeze Display menu (kit 0.2, optional)

The ZV-E10 II has no De-Squeeze Display item of Sony's (the texts are in the firmware, the item is not), so the menu of the A7 IV /
A7C II / FX2 kits could not simply be carried over. Kit 0.2 brings a **new menu item built for this body**: the camera's hidden
*Viewfinder Magnifi.* item (the ZV-E10 II has no viewfinder) is shown as **De-Squeeze Display**, in the menu page of *Brightness Setup*.

- **Nine choices:** 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1 and, for a lens turned 90 degrees, 1.33V, 1.5V, 1.6V and 1.7V. One setting for
  movie and stills; greyed in playback. 3:2 is the normal open-gate view.
- **How:** the launchers `open_gate_apply_dsq_menu` / `open_gate_57k_apply_dsq_menu` (or `--dsq-menu`, the window's extra option, the
  app's *De-Squeeze menu* box). It is one more step (U37) after the screen step, so it needs the screen step.
- **Put back:** choose **3:2** in the menu first, then `open_gate_putback_dsq_menu` (the menu's put back U38 goes first). Or cold boot.
- **Memory only:** nothing of it is stored by the camera; a battery pull removes it. No custom key in this version.
- **Not run on a ZV-E10 II.** It was checked on a model of this body's own menu code (the item appears with its nine choices, each
  choice sets the preview) and on its display code. If the item does not appear on your camera, nothing else changed: please report it.

## Requirements

- ZV-E10 II with firmware **1.02** exactly (Menu, Setup, Version).
- A charged battery, a USB cable that carries data, a memory card in the camera.
- Camera: **USB Connection Mode = Mass Storage (MSC)**, the Still/Movie/S&Q mode on **Still**.
- Start from a cold boot (battery out for 10 seconds) that has not been in Movie or S&Q since.

## Setup

| System | Do once | Launchers |
|---|---|---|
| Windows | `windows\setup.cmd` (Python 3.10+ and the libusb driver: it explains) | `windows\*.cmd` |
| macOS | `macos/setup.command` | `macos/*.command` |
| Linux | `linux/setup.sh` | `linux/*.sh` (live runs ask for your password: the card's USB driver has to be taken over) |
| Android | install `android/ZVE10II-OpenGate.apk`, connect the camera with a USB-C cable (phone as host) | buttons in the app |

The Android app (0.2) sends every USB write in pieces of 16 KB, as a PC does. It has not run on a phone with a ZV-E10 II.

Every launcher accepts `--dry-run` (shows what would be sent; sends nothing) and `--selftest`.

**Windows driver (once):** install the libusb-win32 driver for the camera with [Zadig](https://zadig.akeo.ie): Options, List All
Devices, pick the camera, choose libusb-win32, Replace Driver. The first run switches the camera to service mode, where it shows up as a
new device: install the driver for that one too, then run the step again.

**macOS:** each live run asks for your Mac password (it hands the camera's USB connection to the script). If macOS refuses to open a
`.command` file: System Settings, Privacy & Security, "Open Anyway".

**The desktop window:** `windows/open_gate_window.cmd`, `macos/open_gate_window.command` and `linux/open_gate_window.sh` open a window
with every write launcher as a button, the boxes *Replug between steps* and *Movie check after apply*, the extra options, Self-test and
Dry run. It runs the same script as the launchers and asks its questions in dialogs. It needs a Python with Tk; more in
`desktop/README.md`.

## One USB connection

Every write launcher sends all its steps in **one** USB connection: plug in once and leave the cable in until the script says it is
finished. It starts with this kit's read-only check in that connection and writes nothing unless it says `VERDICT READY`. Each step is
one pinned program, checked against its hash before it is sent, and the run stops at the first step that does not end in DONE or NOTHING
TO DO. If a run stops at its second step saying the camera may not take a second program in one session, cold boot and run it again with
`--replug` added (one connection per step, with an unplug and replug between, after a saved READY check).

## Order of work

1. **`check_readonly`**: reads only. It must end in `VERDICT READY`. It also prints `panel types: rear N (...)`; expected is
   `rear 3 (3:2)`.
2. **`dump_info`**: reads only. It saves the camera's logs and some tables: the stock state, to compare later dumps with.
3. **`open_gate_apply`**: the read-only check, then five steps in ONE USB connection: L13 raw write buffer, L5 sensor window, L16 output
   size 3840 x 2560, L19 encoder with the MP4 headers at 3840 x 2560, S16 rear screen at 3:2. Then set Movie: XAVC HS 4K or XAVC S 4K
   at 24p (25p on PAL), and record a short clip. Variants: `open_gate_apply_no_screen`, `open_gate_apply_no_meta` (MP4 headers left at
   3840 x 2160), `open_gate_apply_a6700_window`, `open_gate_apply_dsq_menu` (with the De-Squeeze Display menu).
4. **`open_gate_putback`** (or a cold boot) returns to stock.
5. Optional: **`open_gate_57k_apply`** (from a cold boot): 5760 x 3840 files, 300 Mbps, no B frames. `open_gate_57k_putback` or a cold
   boot returns to stock. It cannot be mixed with `open_gate_apply`. If you used it from a kit before 0.4, run `clear_5.7k_setting` once (below).

If `open_gate_apply` does not work, the two diagnostics show which step a camera does not take (neither is a state to shoot with):
`test1_sensor_window` (raw buffer + sensor window only: expected a steady picture and 3840 x 2160 clips holding the 3:2 window squeezed)
and `test2_output_size` (plus the output size, without the encoder: a recording that **stops by itself after about a second** is the
expected and correct result). Both end with a read-only session in Movie.

The screen step is sent only if the check reads **rear panel type 3** (3:2). If it reads anything else the run stops before writing
anything and tells you to use `open_gate_apply_no_screen`; please report the panel line.

If the camera restarts or freezes: do **not** pull the battery or switch it off (that wipes the logs). Replug USB and run `dump_info`,
then send the folder (see below).

## The saved 5.7K setting: clear it once (kit 0.4)

**If this camera ever had 5.7K from a kit before 0.4, do this once:**

1. Take the battery out for 10 seconds, put it back, and switch on with the dial on stills.
2. Run `windows/clear_5.7k_setting.cmd`, `macos/clear_5.7k_setting.command` or `linux/clear_5.7k_setting.sh` (in the desktop window it is "Clear the saved 5.7K setting").
3. When it is done, unplug USB and switch the camera off **with the power switch**. Wait 10 seconds.
4. To check: take the battery out for 10 seconds, switch on, and run it once more. It must say "nothing to do".

**Why.** The 5.7K step in earlier kits set one byte that tells the camera how many scaler units to use. The camera saves that byte when you switch it off and loads it at every start, so **taking the battery out does not clear it**. With it left behind, a picture mode that runs on fewer scaler units can restart the camera: on a tester's FX30, **S&Q in HD at 240 fps** did ([the report](https://github.com/ArcaneLantern/fx30-open-gate-test/issues/31)). Setting the byte to 0 over USB and switching off with the power switch cured that FX30 on 17 December 2026.

**What changed in kit 0.4.** The step now changes one instruction of the camera's own rule in memory instead, and writes nothing that the camera saves: taking the battery out undoes all of it. The clearing step writes 0 only if the byte reads 3, and nothing in any other case.

**Emulated only.** Neither the new form of the step nor the clearing step has run on a camera yet. No step of this kit has. If a recording fails or the picture is wrong with kit 0.4, please say so and send the session folder.

The 5.7K put-back launchers end with the same clearing step, so they also undo the step of an earlier kit.

**The phone app is older than this change.** `android/ZVE10II-OpenGate.apk` still uses the earlier step for the sizes above 4K and cannot clear the setting. Until a new app is published, use the computer launchers for those sizes, and clear the setting from a computer if you have used the app for them.

The cause was found by [jeromykovatana](https://github.com/jeromykovatana). This camera's form of the instruction change is also theirs ([zve10ii-open-gate-test pull request 15](https://github.com/ArcaneLantern/zve10ii-open-gate-test/pull/15)).

## While it is applied

- Use only XAVC HS 4K or XAVC S 4K at **24p (23.98p)** on an NTSC camera or **25p** on a PAL camera. Other frame rates of those formats
  find no encoder set-up and fail when recording starts. XAVC S-I 4K is not set up by this kit.
- Keep the camera switched on between the steps. A cold boot clears the patch, and so does a restart of the camera core. Whether the
  power switch alone clears it is not known on the ZV-E10 II.
- With the screen step every 16:9 picture on the rear screen is stretched over the 3:2 panel (the open-gate live view is then right;
  other movie formats and 16:9 playback look stretched until the put back).
- The MP4 headers say 3840 x 2560 (or 5760 x 3840); Sony's XML metadata still says 3840 x 2160.
- **In-camera playback of the open-gate clips is not set up by this kit.** If a clip says it cannot be displayed, do NOT try again (on an
  FX3 a retry froze the camera); check the clips on a computer.
- The 5.7K file is an enlargement of the 4336 x 2438 front end (as on the A6700), not more sensor detail than the 4K file.

## What nobody knows yet

These come from the port notes (`PORT_NOTES.md`); a camera run answers them:

- whether the ZV-E10 II's sensor takes the exact 3:2 window: its first-row register gets 175, a value no stock movie mode uses (the FX30
  takes it). `open_gate_apply_a6700_window` keeps that register in the stock range;
- which menu setting picks which of the five 4K drive modes (the kit changes all five);
- the rear panel's type byte (expected 3 = 3:2);
- whether the De-Squeeze item shows where the model says (it relies on this body using menu column 3, inferred from the firmware's
  feature tables);
- whether the power switch removes the patch; colour and autofocus over the taller frame; 5.7K on this body.

## What to send back

Zip `windows/camera_private` (every OS writes there; the Android app has an Export logs button) and say:

- what the rear screen showed in Movie, and whether the camera restarted,
- for a recording: the file's resolution and whether the picture is the whole 3:2 frame,
- the `panel types:` line.

## What is inside

`windows/tools` holds everything every OS runs: the session scripts, 22 pinned helper libraries with their C source and build scripts,
the designs (JSON: every byte each step changes, with the stock bytes it must find first), the builders and emulations that produced
them, and a pinned copy of Sony-PMCA-RE for the USB service login. `PORT_NOTES.md` has the technical summary.

Safety rules the scripts keep: each library is checked against its pinned hash before it is sent; each step first compares the camera's
bytes with the stock firmware's and writes nothing if anything differs; a step that fails half way puts back what it wrote; the two
sensor steps refuse each other's state, and so do the 4K and 5.7K encoder steps; the camera's identity is checked by four code pages
unique to ZV-E10 II 1.02 and three library files (another camera, or another firmware version, is refused).

Licence: GPL-3.0 (see `LICENSE`). Use at your own risk.

## Licence and credit

Copyright (C) 2026 Arcane Lantern — https://github.com/ArcaneLantern

Licensed under the GNU General Public License, version 3 only (GPL-3.0-only), with additional terms under section 7. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

If you use this work, or anything taken from it (code, designs, patch sites and values, helper libraries, findings), including a port to another camera:

- keep the copyright line and the link above, and the LICENSE and NOTICE files;
- credit **Arcane Lantern** with a link to https://github.com/ArcaneLantern, in your source, your README and where your program shows its legal notices;
- mark your changes, and don't present this work, or a work based on it, as your own original work or claim copyright in it;
- keep the licence: a work based on this one stays GPL-3.0-only with the NOTICE terms, so it can't be relicensed (MIT, Apache or closed source);
- don't use the name Arcane Lantern, or our contributors' names, to promote your work or in its name: "based on Arcane Lantern's work" with the link is the credit to give.

Thank you to jeromykovatana, Maximapple, leogenot (macOS layer) and gsaintmartin (Linux layer). Sony-PMCA-RE (MIT, ma1co) is vendored in `windows/tools/third_party`. See NOTICE for every contribution and third-party licence.

Contributors keep the copyright in their own contributions (see NOTICE). Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.
