#!/usr/bin/env bash
# Run a command and repeat the end of its output as an annotation, which is readable without signing in.
set -uo pipefail

title=$1
shift
if output=$("$@" 2>&1); then code=0; else code=$?; fi
printf '%s\n' "$output"

level=notice
if [ "$code" -ne 0 ]; then level=error; fi
message=$(printf '%s\n' "$output" | tr -d '\r' | tail -n 30 | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')
echo "::$level title=$title (exit $code)::$message"
exit "$code"
