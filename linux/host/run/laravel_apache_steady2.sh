#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/laravel-apache-steady2.log
DONE=/home/simon/bench/logs/laravel-apache-steady2.done
OUT=/home/simon/bench/logs/laravel-steady2-results.jsonl
# keep ramp traces under distinct names so the steady rerun cannot overwrite them
for f in run-laravel-*.json; do case "$f" in *-ramp.json) ;; *) mv -f "$f" "${f%.json}-ramp.json";; esac; done
ls -la run-laravel-*.json | awk '{print $5, $9}'
rm -f "$DONE"; : > "$LOG"; : > "$OUT"
echo "$(date +%H:%M:%S) start laravel-php-apache steady (rerun)" >> "$LOG"
sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name laravel-php-apache-steady2 --base http://127.0.0.1:8087 --profile steady --script benchmark.js --pids "name:apache2|cmdline:pool bench-on" > /tmp/lar_apache_steady2.txt 2>&1
line=$(tail -1 /tmp/lar_apache_steady2.txt)
echo "$line" >> "$OUT"
echo "$(date +%H:%M:%S) done: $line" >> "$LOG"
date +%H:%M:%S > "$DONE"
