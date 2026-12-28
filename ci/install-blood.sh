#!/usr/bin/env bash
# Install the pinned Blood release on a Windows runner and put it on PATH.
set -euo pipefail

version=0.0.25
sha256=5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914
archive="blood-$version-windows-x86_64.zip"

cd "$RUNNER_TEMP"
curl -sSfL -o "$archive" "https://github.com/anomalyco/blood/releases/download/v$version/$archive"
echo "$sha256 *$archive" | sha256sum -c -
7z x -y -oblood "$archive" >/dev/null
cygpath -w "$RUNNER_TEMP/blood/bin" >>"$GITHUB_PATH"
