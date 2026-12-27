<!--
SPDX-FileCopyrightText: 2026 giovaaaaar <https://github.com/giovaaaaar>
SPDX-License-Identifier: GPL-3.0-only
-->

# Running the kit on Windows (NTSC body)

This guide covers the **Windows** side of the kit: the USB/driver setup that differs
from macOS/Linux, plus the recording recipe verified on a real **ZV-E10 II
(ILCE-ZVE10M2), firmware 1.02, NTSC** body (one of the cameras that record — see #14).
Everything is **RAM-only** — a cold boot (battery out ~10 s) returns the camera to stock.

## What you need
- ZV-E10 II on **firmware 1.02**.
- A **USB-C data cable** (not charge-only).
- **Python 3.10+** from python.org, then run the kit's `windows/setup.cmd`.
- [Zadig](https://zadig.akeo.ie) for the one-time driver setup.

## 1. USB drivers — two different drivers (the key Windows step)
The kit is proven on macOS/Linux (native libusb). On Windows the working setup is
**two different Zadig drivers**:

| Device | USB ID | Driver |
|---|---|---|
| Camera / mass-storage | `054C:0EE6` | **libusb-win32** |
| Service mode | `054C:0336` | **libusbK** |

They must be different: `libusbK` on `0EE6` breaks the MSC/SCSI stage, and
`libusb-win32` on `0336` makes authentication unreliable.

Steps:
1. On the camera: **MENU → Setup → USB → USB Connection Mode → Mass Storage**. Connect by USB.
2. Zadig (as admin) → **Options → List All Devices** → pick `054C:0EE6` → **libusb-win32** → Replace Driver.
3. The `054C:0336` device only appears **while the camera is in service mode**, and the
   camera auto-reverts to MSC after a few idle seconds. Hold it in service mode long
   enough to assign the driver (a small keep-alive that switches to service and pings it
   works well), then in Zadig pick `054C:0336` → **libusbK** → Install Driver.

Notes that save time:
- The run must **start from a fresh Mass-Storage state** and do its own MSC→service
  switch. Authenticating against a camera already sitting in service mode (stale) fails.
- The `StartSenser`/`StopSenser` vendor control-OUT transfers **STALL (Pipe error)** on
  Windows libusb, but the kit swallows that and bulk authentication still completes — so
  that stall is **not** the blocker.

## 2. Apply the open gate
On this NTSC body the default window is **rejected by the sensor** (it comes out as a
vertically stretched 16:9, not real open gate). The **A6700 window is accepted** and gives
genuine extra field of view:

```
zve10m2_apply.py apply --a6700-window
```

Then on the camera: **XAVC HS 4K, 24p, up to 100M 4:2:2**, record. The 3:2 clip is `3840×2560`.
Revert with a cold boot.

## 3. Mode-switch crash and the fix
Switching the dial **Photo↔Video after patching** re-initializes the video pipeline; on this
body a garbled black band appears at the bottom and AF/REC then crashes (`CAM_VD_SEQUENCE`,
pc `0x00481c16`). `keep-records` did not help and `no-vdseq-panic` made it worse (hard freeze).
The fix that works on hardware is **`opengate-zpd-fix`** (the ZV-E10 II port of the A6700
ZpdController live-view band fix): with it applied, Movie↔Still switching, power-cycle and
recording all run clean, no external monitor needed. (An external HDMI monitor with
`--hdmi32 --hdmi32-pro` also survives mode switches, but the zpd-fix is the better path.)

## 4. 5.76K open gate — native
Use the zero-NVRAM **`apply57-vol`** path for 5.76K:

```
zve10m2_apply.py apply57-vol --a6700-window
```

This records **5760×3840 HEVC 10-bit 4:2:2 ~300 Mbps 24p** and is **native, not an upscale**
(the readout window is set to 5952×3968, larger than the output). Prefer `apply57-vol` over
plain `apply57`, which writes a persistent CamShadow word a battery pull won't clear. V60
cards are near their limit at 300M; a card-speed patch + Proxy OFF help long clips.
In-camera playback of 5.76K is restored by **`playback57`**.

## 5. Troubleshooting
- **Red screen / reboot on record:** cold boot and try again; try a lower bitrate. The patch
  is gone after any reboot, so re-run the apply.
- **USB not detected:** unplug/replug, or use a rear / USB 2.0 port; re-check the two drivers.
- **`apply` stalls at the check step:** on this body the power switch is only suspend/resume —
  do a **real cold boot** (battery out ~10 s) so leftover RAM-disk result files are cleared.
- **50/60p open gate does not work** (sensor readout speed); 24p is the only usable open-gate
  frame rate on this body.

---

*Windows recipe, the two-driver Zadig split, the A6700-window finding and one-click `.cmd`
launchers are maintained as field notes at
[giovaaaaar/zve10ii-opengate-windows-notes](https://github.com/giovaaaaar/zve10ii-opengate-windows-notes).
Full hardware test report with measurements: #14.*
