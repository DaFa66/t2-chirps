#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/laravel-progress.log
DONE=/home/simon/bench/logs/laravel.done
OUT=/home/simon/bench/logs/laravel-results.jsonl
: > "$LOG"; : > "$OUT"; rm -f "$DONE"

(
  while [ ! -f "$DONE" ]; do
    sensors 2>/dev/null | grep "Package id 0" | sed "s/^/$(date +%H:%M:%S) /"
    sleep 15
  done
) > /home/simon/bench/logs/laravel-temps.txt 2>&1 &

run() {
  name="$1"; base="$2"; pids="$3"; profile="$4"
  echo "$(date +%H:%M:%S) start $name $profile" >> "$LOG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile "$profile" --script benchmark.js --pids "$pids" > "/tmp/lar_${name}_${profile}.txt" 2>&1
  line=$(tail -1 "/tmp/lar_${name}_${profile}.txt")
  echo "$line" >> "$OUT"
  echo "$(date +%H:%M:%S) done $name $profile: $line" >> "$LOG"
}

run laravel-rust       http://127.0.0.1:8000 "cmdline:chirper-laravel-rust"                        steady
run laravel-go         http://127.0.0.1:8001 "cmdline:laravel-go/app"                               steady
run laravel-php-octane http://127.0.0.1:8002 "cmdline:octane/src/Commands/stubs/Caddyfile"          steady
run laravel-php-apache http://127.0.0.1:8087 "name:apache2|cmdline:pool bench-on"                   steady
run laravel-php-nginx  http://127.0.0.1:8207 "name:nginx|cmdline:pool bench-on"                     steady

run laravel-rust       http://127.0.0.1:8000 "cmdline:chirper-laravel-rust"                        ramp
run laravel-go         http://127.0.0.1:8001 "cmdline:laravel-go/app"                               ramp
run laravel-php-octane http://127.0.0.1:8002 "cmdline:octane/src/Commands/stubs/Caddyfile"          ramp
run laravel-php-apache http://127.0.0.1:8087 "name:apache2|cmdline:pool bench-on"                   ramp
run laravel-php-nginx  http://127.0.0.1:8207 "name:nginx|cmdline:pool bench-on"                     ramp

date +%H:%M:%S > "$DONE"
