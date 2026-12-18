#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/redo-progress.log
DONE=/home/simon/bench/logs/redo.done
OUT=/home/simon/bench/logs/redo-results.jsonl
: > "$LOG"; : > "$OUT"; rm -f "$DONE"

(
  while [ ! -f "$DONE" ]; do
    sensors 2>/dev/null | grep "Package id 0" | sed "s/^/$(date +%H:%M:%S) /"
    sleep 15
  done
) > /home/simon/bench/logs/redo-temps.txt 2>&1 &

run() {
  name="$1"; base="$2"; pids="$3"; profile="$4"; tag="$5"
  find /dev/shm/bench-sessions -maxdepth 1 -type f -delete 2>/dev/null || true
  echo "$(date +%H:%M:%S) start $name $profile $tag" >> "$LOG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile "$profile" --script benchmark.js --pids "$pids" "--tag=$tag" > "/tmp/redo_${name}_${profile}.txt" 2>&1
  line=$(tail -1 "/tmp/redo_${name}_${profile}.txt")
  echo "$line" >> "$OUT"
  echo "$(date +%H:%M:%S) done $name $profile $tag: $line" >> "$LOG"
}

run a-fp http://127.0.0.1:8101 "cmdline:Caddyfile-8101" capacity -capclean
run d-fp http://127.0.0.1:8104 "cmdline:Caddyfile-8104" capacity -capclean
run a-fp http://127.0.0.1:8101 "cmdline:Caddyfile-8101" ramp -rampclean

date +%H:%M:%S > "$DONE"
