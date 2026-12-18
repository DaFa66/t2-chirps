#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/ramp-progress.log
DONE=/home/simon/bench/logs/ramp.done
OUT=/home/simon/bench/logs/ramp-results.jsonl
: > "$LOG"; : > "$OUT"; rm -f "$DONE"

while [ ! -f /home/simon/bench/logs/capacity.done ]; do sleep 15; done

(
  while [ ! -f "$DONE" ]; do
    sensors 2>/dev/null | grep "Package id 0" | sed "s/^/$(date +%H:%M:%S) /"
    sleep 15
  done
) > /home/simon/bench/logs/ramp-temps.txt 2>&1 &

run() {
  name="$1"; base="$2"; pids="$3"
  find /dev/shm/bench-sessions -maxdepth 1 -type f -delete 2>/dev/null || true
  echo "$(date +%H:%M:%S) start $name" >> "$LOG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile ramp --script benchmark.js --pids "$pids" > "/tmp/ramp_$name.txt" 2>&1
  line=$(tail -1 "/tmp/ramp_$name.txt")
  echo "$line" >> "$OUT"
  echo "$(date +%H:%M:%S) done $name: $line" >> "$LOG"
}

run a-ap http://127.0.0.1:8080 "name:apache2|cmdline:pool bench-on"
run a-fp http://127.0.0.1:8101 "cmdline:Caddyfile-8101"
run a-ng http://127.0.0.1:8200 "name:nginx|cmdline:pool bench-on"

date +%H:%M:%S > "$DONE"
