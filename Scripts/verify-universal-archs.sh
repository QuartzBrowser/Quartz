#!/usr/bin/env bash
# Verify that a Mach-O file contains each requested architecture.
# Xcode 27's lipo accepts only one -verify_arch value at a time.
set -euo pipefail

if [[ $# -lt 2 ]]; then
    echo "usage: verify-universal-archs.sh BINARY ARCH [ARCH...]" >&2
    exit 1
fi

binary="$1"
shift
for architecture in "$@"; do
    xcrun lipo "$binary" -verify_arch "$architecture"
done
