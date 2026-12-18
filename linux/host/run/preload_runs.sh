#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
OUT=/home/simon/bench/logs/preload-ladder.jsonl
PROG=/home/simon/bench/logs/preload-progress.log
DONE=/home/simon/bench/logs/preload-ladder.done
: > "$OUT"
: > "$PROG"
rm -f "$DONE"

# sample package temperature once every 15 seconds while the batch runs
(
  while [ ! -f "$DONE" ]; do
    sensors 2>/dev/null | grep "Package id 0" | sed "s/^/$(date +%H:%M:%S) /"
    sleep 15
  done
) > /home/simon/bench/logs/preload-temps.txt 2>&1 &

run() {
  name="$1"; base="$2"; pids="$3"
  echo "$(date +%H:%M:%S) start $name" >> "$PROG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile steady --script benchmark.js --pids "$pids" > "/tmp/out_$name.txt" 2>&1
  line=$(tail -1 "/tmp/out_$name.txt")
  echo "$line" >> "$OUT"
  echo "$(date +%H:%M:%S) done $name: $line" >> "$PROG"
}
run c-ap     http://127.0.0.1:8082 "name:apache2|cmdline:pool bench-off"
run c-lad-ap http://127.0.0.1:8090 "name:apache2|cmdline:pool bench-ladder"
run c-fp     http://127.0.0.1:8103 "cmdline:Caddyfile-8103"
run c-lad-fp http://127.0.0.1:8110 "cmdline:Caddyfile-8110"
run c-ng     http://127.0.0.1:8202 "name:nginx|cmdline:pool bench-off"
run c-lad-ng http://127.0.0.1:8220 "name:nginx|cmdline:pool bench-ladder-ng"
date +%H:%M:%S > "$DONE"
