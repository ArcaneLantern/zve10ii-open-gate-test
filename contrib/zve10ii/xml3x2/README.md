# `xml3x2_zve10m2_v1` — ZV-E10 II (1.02) Scoped 3:2 NRT XML Sidecar & Long-GOP AVC Level

**STATUS: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**

Ports `xml3x2` from ZV-E1 to Sony ZV-E10 II (`ZV-E10M2`, firmware `1.02`),
patching `libmpr.so` in volatile RAM only (nothing persisted to flash; cold boot restores stock).

## What It Changes (`libmpr.so`)

1. **84-byte AArch64 cave at `0x67128..0x6717c`** (4 whole 24-byte `R_AARCH64_ABS64` records in `.rela.dyn` `0x67128..0x67188`, unused after dynamic linking), hooked at `0x22d938` (`NrtMetaWrapper::Init`):
   - Only activates when stock `[x20, #0x5c..0x5e]` is `3840x2160` AND live `g_videoParamComb[0]` (`0x2a7f84`) has `height > 2160` (`3840x2560` from `ogfile2560_hs_s_zve10m2_v2` or `5760x3840` from `ogfile57r300m1_zve10m2_v4`).
   - Writes live `(w, h)` into `VideoLayout.pixel` (`[x29, #0x70]`) and `numOfVerticalLine` (`[x29, #0x74]`) and clears `b_aspectValid = 0` (`[x29, #0x78]`).
   - Leaves `1280x720`, `1920x1080`, `4096x2160`, and stock `3840x2160` untouched.
2. **`L2-lvl-avc` at `0x1fd250`**: `20040054` (`b.eq #0x1fd2d4`) -> `22040054` (`b.hs #0x1fd2d4`) for Long-GOP AVC level (`h >= 2160`).

## Steps (`LEVELS["X"] = 3100`)

- `X19` (`xml3x2`, level `3119`): `libJit_zve10m2_xml19.so` — applies cave FIRST, `L2-lvl-avc` SECOND, hook `0x22d938` LAST (`#define MP_LM_ORDERED 1`).
- `X20` (`xml3x2-putback`, level `3120`): `libJit_zve10m2_xml20.so` — puts back hook FIRST, `L2-lvl-avc` SECOND, cave LAST.

## Emulation & Tests

```bash
ZVE10M2_LIBMPR=/path/to/libmpr.so ZVE10M2_AVCAM=/path/to/av-cam.bin python3 -m pytest tests/test_xml3x2_zve10ii.py -v
```
