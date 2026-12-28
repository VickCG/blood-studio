#!/usr/bin/env bash
# Run one CSV to JSONL pipeline with the built engine.
set -euo pipefail

binary=$(pwd)/blood-etl.exe
work=$(mktemp -d)
cd "$work"
mkdir out
printf '%s\n' '" Ha Noi ",001' >input.csv
cat >plan.json <<'JSON'
{"version":1,"input":"input.csv","directory":"out","format":"csv","output":"jsonl",
 "columns":[{"field":"city","alias":"label","trim":true,"required":true},
            {"field":"code","alias":"key","trim":false,"required":false}]}
JSON
"$binary" validate plan.json
"$binary" run plan.json
cat out/part-0.jsonl
grep -q '"label":"Ha Noi","key":"001"' out/part-0.jsonl
