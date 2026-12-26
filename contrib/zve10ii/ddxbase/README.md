# ddxbase_zve10m2_v1

**Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**

Dynamic DDX base patch (`ddxbase_zve10m2_v1`) for Sony ZV-E10 II (`ZV-E10M2`, firmware `1.02`, `cpapp-b.bin` SHA-256 `99a1d5ac2f1c873cb560cdb8983c9f001fcdf3efbc1f0b68a323fbfb86f7331c`).

## Purpose

Stock `cpapp-b.bin` uses static descriptor tables (`0x140e364` / `0x1410454`) indexed by drive mode when loading sensor DDX setups via `0x864c44` -> `0x31a548` (sole caller `0x8649c4`). `ddxbase_zve10m2_v1` redirects `0x8649c4` (`bl 0x31a548`) into a 164-byte Thumb-2 code cave (`0xbc3f40..0xbc3fe4`, strictly `< 0xbc4000` executable `.text` boundary) that inspects the loaded descriptor's `rect_h` and, for affected open-gate/high-height drive modes (`(mode & ~0x2010) in {0x0820, 0x0880, 0x08c0}` when `rect_h > 3348` and `rect_h != desc.rect_h`), calls `0x864c44` for BASE (`0x8000`, preserving `flip_v`/`flip_h` and setting `hwid2=0x10`) so the camera does not load mismatched DDX base settings.

## Two-Step Apply / Putback

- `D16` (`libJit_zve10m2_ddx16.so`, `LEVEL=3216`): writes the 41-word Thumb-2 cave at `0xbc3f40..0xbc3fe4` (`< 0xbc4000`; `cpapp-b.bin` tail zeros `0xbc3320..0xbc4000`, 3,296 B).
- `E16` (`libJit_zve10m2_ddxc16.so`, `LEVEL=3316`): atomically redirects `0x8649c4` (`b5f6c0f5` -> `5ff3bcba`, `b.w 0xbc3f40`).
- `E17` (`libJit_zve10m2_ddxc17.so`, `LEVEL=3317`): restores `0x8649c4` (`5ff3bcba` -> `b5f6c0f5`).
- `D17` (`libJit_zve10m2_ddx17.so`, `LEVEL=3217`): zeros the cave `0xbc3f40..0xbc3fe4`.

## Verification

- Offline Unicorn ARM32 Thumb-2 emulation (`emu_ddxbase_zve10ii.py`): 27/27 test cases passed, with strict `XN=0` code boundary (`< 0xbc4000`) and `UC_PROT_READ`-only mapping on `.rodata >= 0xbc4000`.
- Build & `.so` emulation (`build_ddxbase_zve10ii.py`): 33 checks passed (108/108 guard/site refusals, 8/8 readback rollbacks, 27/27 Thumb-2 cases).
- Physical hardware testing: **OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE**.

## Paired `ddxcopy_zve10m2_v1` Shifter Routine

`ddxbase` apply (`D16`, `E16`, `Y16`, `Z16`) and putback (`Z17`, `Y17`, `E17`, `D17`) also install/remove the paired Thumb-2 `ddxcopy` shifter cave (`0xbc3900..0xbc3a74`, 93 words) and atomic hook (`0x31a73c`: `bl 0x74f096` -> `bl 0xbc3900`, 5 unique 16B guards across `expected_words_ddxcopy_zve10m2_cave.h` and `expected_words_ddxcopy_zve10m2_main.h`).
- `Y16` (`libJit_zve10m2_ddxcopy16.so`, `LEVEL=3416`): writes the 93-word cave.
- `Z16` (`libJit_zve10m2_ddxcopyc16.so`, `LEVEL=3516`): commits `0x31a73c`.
- `Z17` (`libJit_zve10m2_ddxcopyc17.so`, `LEVEL=3517`): restores `0x31a73c` FIRST.
- `Y17` (`libJit_zve10m2_ddxcopy17.so`, `LEVEL=3417`): zeros the cave.
