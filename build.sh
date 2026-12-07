#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build/classes
javac --release 17 -Xlint:all -d build/classes src/main/java/cedar/*.java
printf 'Compiled Cedar Campus for Java 17.\n'
