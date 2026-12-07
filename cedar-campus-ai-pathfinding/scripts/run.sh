#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./build.sh
if [ "$#" -eq 0 ]; then set -- demo; fi
exec java -Xmx512m -cp build/classes cedar.Main "$@"
