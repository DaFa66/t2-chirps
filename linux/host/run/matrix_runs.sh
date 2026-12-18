#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/matrix-progress.log
DONE=/home/simon/bench/logs/matrix.done
OUT=/home/simon/bench/logs/matrix-results.jsonl
: > "$LOG"
: > "$OUT"
rm -f "$DONE"

while [ ! -f /home/simon/bench/logs/preload-ladder.done ]; do sleep 10; done

(
  while [ ! -f "$DONE" ]; do
    sensors 2>/dev/null | grep "Package id 0" | sed "s/^/$(date +%H:%M:%S) /"
    sleep 15
  done
) > /home/simon/bench/logs/matrix-temps.txt 2>&1 &

run() {
  name="$1"; base="$2"; pids="$3"
  rm -f /dev/shm/bench-sessions/sess_* 2>/dev/null || true
  echo "$(date +%H:%M:%S) start $name" >> "$LOG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile steady --script benchmark.js --pids "$pids" > "/tmp/m_$name.txt" 2>&1
  line=$(tail -1 "/tmp/m_$name.txt")
  echo "$line" >> "$OUT"
  echo "$(date +%H:%M:%S) done $name: $line" >> "$LOG"
}

run a-ap http://127.0.0.1:8080 "name:apache2|cmdline:pool bench-on"
run b-ap http://127.0.0.1:8081 "name:apache2|cmdline:pool bench-off"
run c-ap http://127.0.0.1:8082 "name:apache2|cmdline:pool bench-off"
run d-ap http://127.0.0.1:8083 "name:apache2|cmdline:pool bench-on"
run e-ap http://127.0.0.1:8084 "name:apache2|cmdline:pool bench-off"
run g-ap http://127.0.0.1:8085 "name:apache2|cmdline:pool bench-off"
run f-ap http://127.0.0.1:8086 "name:apache2|cmdline:pool bench-phalcon"
run a-fp http://127.0.0.1:8101 "cmdline:Caddyfile-8101"
run b-fp http://127.0.0.1:8102 "cmdline:Caddyfile-8102"
run c-fp http://127.0.0.1:8103 "cmdline:Caddyfile-8103"
run d-fp http://127.0.0.1:8104 "cmdline:Caddyfile-8104"
run e-fp http://127.0.0.1:8105 "cmdline:Caddyfile-8105"
run g-fp http://127.0.0.1:8106 "cmdline:Caddyfile-8106"
run a-ng http://127.0.0.1:8200 "name:nginx|cmdline:pool bench-on"
run b-ng http://127.0.0.1:8210 "name:nginx|cmdline:pool bench-off"
run c-ng http://127.0.0.1:8202 "name:nginx|cmdline:pool bench-off"
run d-ng http://127.0.0.1:8211 "name:nginx|cmdline:pool bench-on"
run e-ng http://127.0.0.1:8204 "name:nginx|cmdline:pool bench-off"
run g-ng http://127.0.0.1:8205 "name:nginx|cmdline:pool bench-off"
run f-ng http://127.0.0.1:8206 "name:nginx|cmdline:pool bench-phalcon"

date +%H:%M:%S > "$DONE"
