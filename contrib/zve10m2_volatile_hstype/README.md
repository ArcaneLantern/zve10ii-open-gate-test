# ZV-E10 II 1.02 — Volatile Movie-Only `HsTypeToIndex` Patch

Offline-designed and Unicorn-verified 100% volatile coprocessor `.text` RAM patch (`cpapp-b.bin`) that switches Movie 4K (`r0 == 1`, `r6 in {2, 3}`) to `idx = 4` (`{5, 7, 2, 4}` -> 12 bpp, `8,928 B/line` in `RcResize` `0x00505fb4` at 5952w) without ever writing `0x015ff090` (`CamShadow` NVRAM `BKID 0x00030072`).

> **Status:** Offline-verified via Capstone + Unicorn (ARM32 Thumb-2 + AArch64 `.so`). **Not yet run on physical ZV-E10 II hardware.** Cold boot / battery pull restores stock `.text`.

## Why not write `0x015ff090`?

In `cpapp-b.bin`, `0x015ff080..0x015ff17f` is non-volatile `CamShadow` backup memory (`BKID 0x00030072`). Writing `0x015ff090 = 3` (legacy `og57cp_zve10m2_v1` word 0):
1. Persists across battery pulls and crashes.
2. Unconditionally overrides `r1 = 4` at `0x004839aa..0x004839c0` in `HsTypeToIndex` (`0x00483950..0x00483a1e`), even in Still mode (`r0 == 0`), hitting `FATAL! Mode/GetInfo.cpp:0x4c0` (`0x004839e6`).

## Patch (`0x0048399c`)

Inside `HsTypeToIndex` (`0x00483950..0x00483a30`), the `r6 in {2, 3}` (4K) path at `0x0048399a..0x004839a8` already contains an explicit `r0 == 0` guard:

```text
0x0048399a: 0222        movs  r2, #2
0x0048399c: 0221 -> 0421 movs r1, #2  ->  movs r1, #4    ; H1 (file_off 0x37b99c)
0x0048399e: 002c        cmp   r4, #0
0x004839a0: 18bf        it    ne
0x004839a2: 0421        movne r1, #4
0x004839a4: 0028        cmp   r0, #0
0x004839a6: 08bf        it    eq
0x004839a8: 1146        moveq r1, r2                     ; restores r1 = 2 when r0 == 0 (Still)
```

- **Movie 4K (`r0 == 1`, `r6 in {2, 3}`):** `r1` becomes `4`, returning `idx = 4` -> `0x00483f34` writes `{5, 7, 2, 4}` -> `RcResize` (`0x00505fb4`) selects 12 bpp (`8,928 B/line` at 5952w instead of 20 bpp `14,880 B/line`).
- **Still modes (`r0 == 0`):** `0x004839a4` sets `r1 = r2 = 2` for `r6 in {2, 3}`, returning stock `idx = 1` (`{1, 5, 1, 2}`), never hitting `FATAL! Mode/GetInfo.cpp:0x4c0`.
- **Movie HD & S&Q (`r6 not in {2, 3}`):** never reaches `0x0048399c`, stays 100% stock.
- **NVRAM (`0x015ff090`):** zero writes; guarded to verify `0x015ff090 == 0x00000000` before applying.

## Files

| File | Purpose |
|---|---|
| `volatile_hstype_zve10m2_102.json` | Design JSON (1 site / 4B at `0x0048399c`, 4x 16B code anchors, `0x015ff090 == 0` guard) |
| `expected_sites_vol_hstype_zve10m2.h` | C header matching design JSON |
| `src/zve10m2_vol_hstype.c` | Freestanding AArch64 helper (`LEVEL=41` apply, `LEVEL=42` putback, 4 KiB page verify + rollback, `readcheck_result.txt` contract) |
| `build.sh` | Reproducible Zig 0.13.0 (`clang 18.1.6`) AArch64 `.so` builder |
| `libJit_zve10m2_vol_hstype_apply.so` | Compiled apply helper (8,848 B) |
| `libJit_zve10m2_vol_hstype_putback.so` | Compiled putback helper (8,848 B) |
| `verify_volatile_hstype.py` | Offline Capstone + Unicorn ARM32/ARM64 + 2-build reproducibility verifier |
| `SHA256SUMS` | SHA-256 manifest for all committed artifacts |

## Offline Verification

```bash
"/Users/jeromykovatana/Camera Upgrades/sony-opengate-studio/.venv/bin/python" verify_volatile_hstype.py
shasum -a 256 -c SHA256SUMS
```
