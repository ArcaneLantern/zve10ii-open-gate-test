# Sony ZV-E10 II (ZV-E10M2) open gate test kit — firmware 1.02

**A test kit that works on some ZV-E10 IIs and not on others.** Two testers report open gate recordings with it. On eight other cameras the
camera restarted by itself and was back to normal afterwards. Why is not known yet: read "What testers found" below before you start. This is kit 0.6;
every launcher shows the kit version when it starts. Kit 0.6 has kit 0.5's steps, unchanged. New: the closing session of the tests waits until you
have really unplugged the cable.

What it aims for: a true **3840 x 2560 (3:2) recording of the whole APS-C sensor** in XAVC HS 4K and XAVC S 4K at 24p (23.98p), or 25p
on a PAL camera, with the rear screen showing the picture at 3:2. A second state records **5760 x 3840** (300 Mbps, no B frames).
Kit 0.2 adds a **De-Squeeze Display menu** for anamorphic lenses (below).

Everything is written into the running camera's **memory** over USB, and nothing to the firmware. A cold boot (unplug USB, then take the
battery out for 10 seconds) returns the camera to stock. Only two put-backs here touch a value that the camera saves, and both set
it to the camera's own: clearing the saved 5.7K setting, and clearing the flag of an option that kit 0.5 withdrew ("The withdrawn freeze
option", below).

**If you used 5.7K (5760 x 3840) from a kit before 0.4, clear one setting the camera saved** (taking the battery out does not): see "The saved 5.7K setting" below. With it left behind, S&Q in HD at 240 fps restarted a tester's FX30.

## What testers found

Reports up to 24 December 2026. The steps go in on every camera: each one ends in DONE. What the camera does afterwards differs:

| Result | Cameras | What happened |
|---|---|---|
| **Records** | 2: [issue 6](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/6), [issue 14](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/14) | 3840 x 2560 and 5760 x 3840 at 24p. Issue 14 compared the picture with an ordinary clip: with `open_gate_apply_a6700_window` it really is taller; with the default window it was the 16:9 picture, stretched. Issue 6 uses the default window; its picture has not been compared yet. |
| **Restarts by itself** | 8: [issue 2](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/2), [issue 3](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/3) (three cameras), [issue 4](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/4), [issue 7](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/7), [issue 9](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/9), [issue 17](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/17) | On entering Movie, on pressing REC, or when the USB session ends. The screen often turns red, purple or black first. Where both windows were tried, neither held. |

- **What the two that record have in common:** the steps went in with the camera on **Movie**, and the mode was never changed afterwards.
  "Order of work" below now asks for exactly that; until kit 0.4 it said to apply on Still. **It is not a cure:** two cameras of issue 3
  restarted although the steps went in on Movie, one of them on Movie from before the cold boot.
- **NTSC or PAL:** both cameras that record are NTSC, and so are at least four of those that restart. The one PAL camera reported so far
  restarts (issue 7).
- **Also seen on a real camera** (issue 14): the De-Squeeze Display menu works, autofocus works, 4K clips play in the camera, and 5.7K clips
  freeze it.
- **No lasting harm is known** from such a restart. The camera is at stock afterwards.

### The steps said DONE, but the clip is 3840 x 2160 and `dump_info` reads stock

Both are right. DONE means that every place was written, and read back from the camera, in that USB session. It holds until the camera
restarts. A camera that restarts by itself is back at stock: its next clip is an ordinary 3840 x 2160 one, and `dump_info` finds the
camera's own values ([issue 17](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/17)). The restart is easy to miss: the screen goes dark for a moment, and the camera is on again.

Since kit 0.5 `dump_info` says so itself. Its last lines, **WHAT THIS SAYS**, compare the camera with your newest apply and read the crash
record in the camera's own log. The camera keeps that log over a restart and loses it when the battery comes out, so run `dump_info`
**before** you take the battery out.

The restart is the camera's own doing: after 11 frames that did not finish, its software stops on purpose and starts again. This was worked
out by [jeromykovatana](https://github.com/jeromykovatana) and, from their own camera's dump, by
[preston-inter](https://github.com/preston-inter). `PORT_NOTES.md` has the technical side.

## Where it comes from

The ZV-E10 II has the sensor family of the A6700 and FX30. Its sensor tables are the A6700's (three pairs of drive-mode names are
swapped on this body), and its encoder and MP4 writer are the ZV-E1's. So this kit is the A6700 / FX30 open gate rebuilt on the
ZV-E10 II's own files:

- the sensor window is the **FX30 kit's exact 3:2 window** (5952 x 3968 from row 94), which records on FX30s;
- `open_gate_apply_a6700_window` uses the window an A6700 contributor chose instead (5952 x 3876 from row 214; its picture is 2.4 %
  too tall). Use it only if the default does not work. One of the two cameras that record needs it (issue 14);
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
- **It works on a tester's ZV-E10 II** (issue 14): *Setup, Finder/Monitor, De-Squeeze Display*, with its nine choices, and the preview
  follows them. If the item does not appear on your camera, nothing else changed: please report it.

## Requirements

- ZV-E10 II with firmware **1.02** exactly (Menu, Setup, Version).
- A charged battery, a USB cable that carries data, a memory card in the camera.
- Camera: **USB Connection Mode = Mass Storage (MSC)**, the Still/Movie/S&Q mode on **Movie**.
- Start from a cold boot (USB unplugged, battery out for 10 seconds) with the mode already on Movie, and leave it there ("Order of work").

## Setup

| System | Do once | Launchers |
|---|---|---|
| Windows | `windows\setup.cmd` (Python 3.10+ and the libusb driver: it explains) | `windows\*.cmd` |
| macOS | `macos/setup.command` | `macos/*.command` |
| Linux | `linux/setup.sh` | `linux/*.sh` (live runs ask for your password: the card's USB driver has to be taken over) |
| Android | install `android/ZVE10II-OpenGate.apk`, connect the camera with a USB-C cable (phone as host) | buttons in the app |

The Android app (0.2) sends every USB write in pieces of 16 KB, as a PC does. It has not run on a phone with a ZV-E10 II. It still tells you
to apply on Still and then set Movie: follow "Order of work" below instead.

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
`--replug` added (one connection per step, with an unplug and replug between, after a saved READY check). That way needs the camera on Still
until the last step; the script says how.

## Order of work

**Once, before the first apply.** Both only read, and the mode does not matter:

- **`check_readonly`** must end in `VERDICT READY`. It also prints `panel types: rear N (...)`; expected is `rear 3 (3:2)`.
- **`dump_info`** saves the camera's logs and some tables: the stock state, to compare later dumps with.

**Every time you apply** (this is how the camera of issue 6 records):

1. **Set the camera up first:** the Still/Movie/S&Q mode on **Movie**, File Format **XAVC HS 4K** (or XAVC S 4K), **24p** (25p on a PAL
   camera), **SteadyShot Off**, **proxy recording Off**, your exposure set, the lens on, a charged battery and a card in. A lens without
   electronic contacts is the safest, if you have one.
2. **Cold boot:** unplug USB, take the battery out for 10 seconds, put it back and switch on. The camera starts in Movie. **Leave it
   there: do not go to Still.**
3. Connect USB (Mass Storage) and run **`open_gate_apply`**: the read-only check, then five steps in ONE USB connection: L13 raw write
   buffer, L5 sensor window, L16 output size 3840 x 2560, L19 encoder with the MP4 headers at 3840 x 2560, S16 rear screen at 3:2.
4. When it says it is finished, unplug. **Touch no other dial, menu or lens.** Look at the rear screen and record a short clip at once.
5. Plug USB in again, still on Movie, and run **`dump_info`**. Its last lines say whether the steps are still in place, or whether the
   camera restarted by itself.
6. **Back to stock:** unplug USB and take the battery out for 10 seconds. Or run `open_gate_putback`.

**Is it really open gate?** The size of the file does not prove it. Record an ordinary clip from the same spot before you apply, and compare:
open gate shows **more at the top and at the bottom**. If the clip shows the same picture stretched (issue 14, with the default window) or a
16:9 picture between black bars (issue 7), the taller window was not in use. Then try the other window once, and please report it with a
`dump_info` taken on Movie.

If step L13 stops because the movie memory is in use, it has written nothing: do the same with the mode on Still, and set Movie after the
steps.

Variants: `open_gate_apply_no_screen`, `open_gate_apply_no_meta` (MP4 headers left at 3840 x 2160), `open_gate_apply_a6700_window`,
`open_gate_apply_dsq_menu` (with the De-Squeeze Display menu).

**5.7K (optional):** `open_gate_57k_apply`, from the same start: 5760 x 3840 files, 300 Mbps, no B frames. `open_gate_57k_putback` or a cold
boot returns to stock. It cannot be mixed with `open_gate_apply`. If you used it from a kit before 0.4, run `clear_5.7k_setting` once (below).

**If the camera restarts by itself:**

1. Do **not** take the battery out or switch the camera off yet: that clears its log. Leave the mode where it is, plug USB in, run
   `dump_info`, and send the folder (see below).
2. Then try `open_gate_apply_a6700_window` once, from the same start.
3. If the camera restarts with that window too, the kit does not hold on it yet, and no setting is known that changes this.

**If the camera freezes** and does not react any more: unplug USB and take the battery out. There is no other way, and its log is lost.

Two diagnostics show which step a camera does not take (neither is a state to shoot with): `test1_sensor_window` (raw buffer + sensor window
only: expected a steady picture and 3840 x 2160 clips holding the 3:2 window squeezed) and `test2_output_size` (plus the output size, without
the encoder: a recording that **stops by itself after about a second** is the expected and correct result). Both start like an apply and end
with a read-only session in Movie. For that session, unplug the cable and leave it out while you look at the screen and record; then plug it in
again. The script counts only a cable that has been out for 8 seconds, because a camera can also leave USB by itself for a moment when a session
ends. Kits before 0.6 could take that for your unplug and read the camera before you had recorded.
On every camera that restarted and ran `test1`, the sensor window alone was enough (issues 4, 7, 9 and 17).

The screen step is sent only if the check reads **rear panel type 3** (3:2). If it reads anything else the run stops before writing
anything and tells you to use `open_gate_apply_no_screen`; please report the panel line.

## The saved 5.7K setting: clear it once (kit 0.4)

**If this camera ever had 5.7K from a kit before 0.4, do this once:**

1. Take the battery out for 10 seconds, put it back, and switch on with the dial on stills.
2. Run `windows/clear_5.7k_setting.cmd`, `macos/clear_5.7k_setting.command` or `linux/clear_5.7k_setting.sh` (in the desktop window it is "Clear the saved 5.7K setting").
3. When it is done, unplug USB and switch the camera off **with the power switch**. Wait 10 seconds.
4. To check: take the battery out for 10 seconds, switch on, and run it once more. It must say "nothing to do".

**Why.** The 5.7K step in earlier kits set one byte that tells the camera how many scaler units to use. The camera saves that byte when you switch it off and loads it at every start, so **taking the battery out does not clear it**. With it left behind, a picture mode that runs on fewer scaler units can restart the camera: on a tester's FX30, **S&Q in HD at 240 fps** did ([the report](https://github.com/ArcaneLantern/fx30-open-gate-test/issues/31)). Setting the byte to 0 over USB and switching off with the power switch cured that FX30 on 17 December 2026.

**What changed in kit 0.4.** The step now changes one instruction of the camera's own rule in memory instead, and writes nothing that the camera saves: taking the battery out undoes all of it. The clearing step writes 0 only if the byte reads 3, and nothing in any other case.

**Emulated only.** Neither the new form of the step nor the clearing step has run on a camera yet; the 5.7K recordings of issues 6 and 14 were made with the earlier form. If a recording fails or the picture is wrong with this kit, please say so and send the session folder.

The 5.7K put-back launchers end with the same clearing step, so they also undo the step of an earlier kit.

**The phone app is older than this change.** `android/ZVE10II-OpenGate.apk` still uses the earlier step for the sizes above 4K and cannot clear the setting. Until a new app is published, use the computer launchers for those sizes, and clear the setting from a computer if you have used the app for them.

The cause was found by [jeromykovatana](https://github.com/jeromykovatana). This camera's form of the instruction change is also theirs ([zve10ii-open-gate-test pull request 15](https://github.com/ArcaneLantern/zve10ii-open-gate-test/pull/15)).

## The withdrawn freeze option: `--no-vdseq-panic`

Kits 0.2 to 0.4 had a diagnostic option (step P16) that switched off the camera's own stop, the one that restarts it. **Kit 0.5 withdraws
it.** It cured nothing: the picture failed all the same, and testers' cameras then **froze** instead of restarting (issues 3 and 14). Only
taking the battery out brought them back. An apply or a test with this option now stops before anything is sent.

**If you ever used it, clear what it left behind.** The flag it set lies in a block of values that the camera saves when it is switched off and
loads at every start. On one tester's camera it was still set after the battery had been out ([issue 7](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/7)). `dump_info` says so if it is set. To clear it,
the way that tester did:

1. In a terminal, run the put back launcher with the option added: `open_gate_putback` ... `--no-vdseq-panic`. Its first step, P17, clears
   the flag. Do not apply open gate for this: on a camera where nothing is applied, the other steps say NOTHING TO DO.
2. Unplug USB and leave the camera switched on, on Movie, for about 10 seconds.
3. Switch it off **with the power switch** and wait 30 seconds.
4. Take the battery out for 10 seconds, switch on, and run `dump_info`: it must not mention the flag any more.

`--keep-records` (step R16) is a diagnostic option that stays. It writes nothing that the camera saves. Testers saw no effect on the restarts
(issues 3, 7 and 14).

## While it is applied

- Use only XAVC HS 4K or XAVC S 4K at **24p (23.98p)** on an NTSC camera or **25p** on a PAL camera. Other frame rates of those formats
  find no encoder set-up and fail when recording starts. XAVC S-I 4K is not set up by this kit.
- **Change nothing else.** Switching between Still, Movie and S&Q, another frame rate, SteadyShot, and swapping a lens with electronic
  contacts each restarted a camera on which open gate records (issue 6). Proxy recording made 5.7K fail there.
- **Keep the camera switched on.** Switching it off and on with the battery in, or taking the battery out with the USB cable still in, can
  leave a mixed state: the sensor side back at stock, the encoder side not. A clip then comes out squashed (3840 x 3840 after 5.7K,
  issue 6). Only a cold boot (USB unplugged, battery out for 10 seconds) clears everything. If the camera goes to sleep, the
  open gate is gone too (issue 14).
- With the screen step every 16:9 picture on the rear screen is stretched over the 3:2 panel (the open-gate live view is then right;
  other movie formats and 16:9 playback look stretched until the put back).
- The MP4 headers say 3840 x 2560 (or 5760 x 3840); Sony's XML metadata still says 3840 x 2160.
- **In-camera playback of the open-gate clips is not set up by this kit.** On one tester's camera the 3840 x 2560 clips play and the 5.7K
  clips freeze it (issue 14): do not play 5.7K clips in the camera. If a clip says it cannot be displayed, do NOT try again (on an FX3 a
  retry froze the camera); check the clips on a computer.
- The 5.7K file is an enlargement of the 4336 x 2438 front end (as on the A6700), not more sensor detail than the 4K file.

## What nobody knows yet

- **Why the taller window holds on some cameras only.** The window alone sets the restart off, with either of the two; the larger raw
  buffer alone does not. On the camera of issue 7 a window of the stock height held at another place, and one with 40 more rows did not;
- whether any PAL camera records;
- which 4K drive mode the two cameras that record use at 24p (santiagoospy asked this in issue 7). The one of issue 17, which restarts, uses `0x8c0`, one of the five the kit
  changes. **If yours records, this is the most useful thing you can send:** one `dump_info` of kit 0.5 or later, taken on Movie at 24p. It only
  reads, and its last lines name the drive mode and the scaler-unit count;
- how the new form of the 5.7K step and the clearing step (kit 0.4) do on a camera.

## What to send back

Zip `windows/camera_private` (every OS writes there; the Android app has an Export logs button) and say:

- what the rear screen showed in Movie, and whether the camera restarted,
- the File Format and frame rate, SteadyShot, the lens, and where the Still/Movie/S&Q mode was from the cold boot on,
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

## 5.7K 10-bit In-Camera Playback (`play57_zve10m2_v1` / `play57end_zve10m2_v1`, `PL19`/`PL20` + `PL29`/`PL30`)

**Status:** **OFFLINE-EMULATED ONLY — not yet tested on physical ZV-E10 II hardware** (upstream FX2 1.01 result in `ArcaneLantern/fx2-open-gate-test#37` is FX2-only).

Ported from `@yanispap`'s `ArcaneLantern/fx2-open-gate-test#37` (original FX3 playback cause by Athiril, working FX3 fix by Seibeltron). On top of `K19` (`ogfile57r300m1_zve10m2_v4`, clip row `0x3a6450` = `(5760, 3840, 23)` and `L4-mp4size` words `0x200228`/`0x200664`/`0x2006a8`):
- `PL19`/`PL20` (`play57_zve10m2_v1`, levels `6619`/`6620`): `libmpr.so` `0xf4f80` (caller `0xfb388`), `mov w0, #7680` -> `mov w0, #5760`.
- `PL29`/`PL30` (`play57end_zve10m2_v1`, levels `6629`/`6630`): `av-cam.bin` `0xfc1d0`/`0xfc1d4`/`0xfc1dc` (height `+0xfaa80 = [x29, -0xf4]`, limit `+0xfab98 = [x22, #8]`), adds `height >> 12` to the underflow slot limit so 4320-line-labelled clips tolerate one missed slot.
- STILL ONLY; do NOT record while applied. Cold boot (battery out 10 s) to restore stock. Launchers: `windows/playback_5760x3840.cmd`, `windows/playback_putback_5760x3840.cmd`, `macos/playback_5760x3840.command`, `macos/playback_putback_5760x3840.command`, `linux/playback_5760x3840.sh`, `linux/playback_putback_5760x3840.sh`.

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

Thank you to jeromykovatana, Maximapple, leogenot (macOS layer) and gsaintmartin (Linux layer), and to the testers named in NOTICE. Sony-PMCA-RE (MIT, ma1co) is vendored in `windows/tools/third_party`. See NOTICE for every contribution and third-party licence.

Contributors keep the copyright in their own contributions (see NOTICE). Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.
