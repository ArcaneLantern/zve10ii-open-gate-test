# `battpct_zve10m2_v1` — ZV-E10 II (1.02) Third-Party Battery Percentage & Caution Bypass

**STATUS: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**

Ports `battpct` from ZV-E1 / A7S III to Sony ZV-E10 II (`ZV-E10M2`, firmware `1.02`),
patching `appFw.so` `PT_LOAD[0]` in volatile RAM only (nothing persisted to flash; cold boot restores stock).

## What It Changes (`appFw.so`)

1. **12 percentage suppression sites** in `translator_battery_{using,sub,total_amount}` (`0x2256284..0x2256dcc`):
   - Forces the local NG-battery read (`ldrb wN, [reg, #0x1a0/#0x48/#0xb0]`) to `mov wN, #0`.
2. **4 accepted-caution reads** (`CTN-using`, `CTN-sub`, `CTN-start-A`, `CTN-start-B`):
   - Note: on ZV-E10 II 1.02 the non-InfoLITHIUM caution dialog ID is **`#0x41b`** (checked via `bl #0x26905ec`), at `0x1a77a20`, `0x1a77a94`, `0x1f5a430`, `0x1f5a888`.
   - Forces the accepted-caution `ldrb wN, [x0]` to `mov wN, #1`.
3. No authentication, charging, thermal, or shutdown logic is modified.

## Steps (`LEVELS["j"] = 3500`)

- `j36` (`battpct-check`, level `3536`): `libJit_zve10m2_batt_36.so` — read-only preflight check.
- `j37` (`battpct`, level `3537`): `libJit_zve10m2_batt_37.so` — apply all 16 `appFw.so` sites.
- `j38` (`battpct-putback`, level `3538`): `libJit_zve10m2_batt_38.so` — put back all 16 sites to stock.

## Emulation & Tests

```bash
ZVE10M2_APPFW=/path/to/appFw.so python3 -m pytest tests/test_battpct_zve10ii.py -v
```
