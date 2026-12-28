#!/usr/bin/env bash
# Start the spike server, request both routes, and stop it.
set -euo pipefail

./studio-spike.exe &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 3

curl -sSf -m 10 http://127.0.0.1:8787/ | grep -q 'Studio spike'
result=$(curl -sSf -m 10 --data-binary $'city,code\nHanoi,001' http://127.0.0.1:8787/count)
echo "count: $result"
test "$result" = "rows=2 columns=2"
