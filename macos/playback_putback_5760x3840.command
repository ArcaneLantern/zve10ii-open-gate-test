#!/bin/bash
# ZV-E10 II (firmware 1.02): put back 5.7K in-camera playback (PL30 -> PL20).
# OFFLINE-EMULATED ONLY — not yet tested on physical ZV-E10 II hardware.
# Cold boot (battery out for 10 seconds) to restore K19 to stock.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply playback57-putback "$@"
