# `cardspeed400_zve10m2_v1` — ZV-E10 II (1.02) Tiered V30/V60 Card-Speed Cap (`<= 400 Mbps`)

**STATUS: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**

Ports `cardspeed400` from the A7S III / ZV-E1 implementation to Sony ZV-E10 II (`ZV-E10M2`, firmware `1.02`),
patching `libmpr.so` in volatile RAM only (nothing persisted to flash; cold boot restores stock).

## What It Changes

1. **Tiered threshold in `RateCheck::GetMediaTransferRateInh` (`0xedfd4`, 604 B)**:
   - `0xee194`: `mov w0, #0x190` (`00328052`, 400 Mbps) -> `mov w0, #0x78` (`000f8052`, 120 Mbps)
   - `0xee1a4`: `cset w1, eq` (`e1179f1a`, UHS-II required) -> `mov w1, #1` (`21008052`, accept UHS-I V30 + UHS-II)
   - High-bitrate tiers (`rateClass 4` >= 500M, `rateClass 5` >= 600M, `rateClass 6/7`) remain untouched and still blocked on V30/V60.

2. **`Normal_AVC_Intra_4K` & `Normal_AVC_Intra_FHD` tables (`libmpr.so` `PT_LOAD[1]`, `DATA_DELTA=0x10000`)**:
   - `Normal_AVC_Intra_4K` (`VA 0x2e20d0`, `foff 0x2d20d0`): lowers `rateClass` `4 -> 3` for `dual=0` 24p/25p/30p (`vq = 15, 20, 16`, 240/250/300 Mbps). `vq = 17` (60p) and `vq = 19` (50p) remain `rateClass 4`.
   - `Normal_AVC_Intra_FHD` (`VA 0x2e23b8`, `foff 0x2d23b8`): lowers `rateClass` `4 -> 3` for `dual=0` all 5 rates (`vq = 51, 50, 47, 49, 48`).

## Steps (`LEVELS["c"] = 3800`)

- `c36` (`cardspeed400-check`, level `3836`): `libJit_zve10m2_cs400_36.so` — read-only preflight check.
- `c37` (`cardspeed400`, level `3837`): `libJit_zve10m2_cs400_37.so` — apply code + data sites (with full guard checks & rollback on error).
- `c38` (`cardspeed400-putback`, level `3838`): `libJit_zve10m2_cs400_38.so` — put back all sites to stock.

## Emulation & Tests

Run unit + AArch64 Unicorn ELF + real `libmpr.so` functional tests:

```bash
ZVE10M2_LIBMPR=/path/to/libmpr.so python3 -m pytest tests/test_cardspeed400_zve10ii.py -v
```
