#!/bin/bash
# feed17.sh [SYSROOT] [IMAGE]: build an Android 17 Tinydroid system image
# from an extracted Android 17/AOSP 17 tree (tools/dev/sysroot17.py).
# Needs: python3, debugfs, java (PATH), Android build-tools d8.jar.
# Env: ANDROID17_GEN15 (default /tmp/opencode/gen15), ALAT (default ~/tinydroid-alat),
#      EROFS (optional fsck.erofs for EROFS APEX payloads).
set -euo pipefail
. "$(dirname "$0")/env.sh"
SYS17=${1:-$R/sysroot17}
IMAGE17=${2:-$R/image17}
GEN=${ANDROID17_GEN15:-/tmp/opencode/gen15}
D8=${D8:-$ALAT/android-15/lib/d8.jar}
API=${API:-37}
[ -f "$D8" ] || { echo "missing d8 jar: $D8" >&2; exit 1; }
python3 "$R/tools/dev/sysroot17.py" --android17-dir "$GEN" --erofs "${EROFS:-}" "$SYS17"
python3 "$R/tools/mkimage.py" "$SYS17" "$IMAGE17" --api "$API" --d8 "$D8" --locales "${LOCALES:-en}"
echo "Android 17 image ready: $IMAGE17"
