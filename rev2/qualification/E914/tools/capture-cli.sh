#!/usr/bin/env bash
# Used as DISPLAY_CLI. Capture the builder's actual flash arguments before cleanup.
set -euo pipefail
"${ARDUINO_CLI:?}" "$@"
while (( $# > 0 )); do
    if [[ $1 == --build-path ]]; then
        cp -- "$2/flash_args" "${DISPLAY_FLASH_ARGS:?}"
        break
    fi
    shift
done
