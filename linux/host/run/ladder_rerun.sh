#!/bin/bash
set -u
cd /home/simon/bench/t2-chirps-repo/bench || exit 1
LOG=/home/simon/bench/logs/ladder-rerun-progress.log
DONE=/home/simon/bench/logs/ladder-rerun.done
NEW=/home/simon/bench/logs/ladder-rerun.jsonl
: > "$LOG"; : > "$NEW"; rm -f "$DONE"

# distinct pool name so the Apache selector 'pool bench-ladder' cannot match the nginx ladder children
sed -i 's/\[bench-ladder-ng\]/[ladng]/' /home/simon/bench/ladder/fpm-ng.conf
if [ -f /run/php/bench-ladder-ng-fpm.pid ]; then kill "$(cat /run/php/bench-ladder-ng-fpm.pid)" 2>/dev/null || true; sleep 2; fi
/usr/sbin/php-fpm8.6 --fpm-config /home/simon/bench/ladder/fpm-ng.conf -c /home/simon/bench/ladder/php-ng.ini
sleep 2
echo "pools: $(ps -eo args | grep -c 'php-fpm: pool bench-ladder') ladder, $(ps -eo args | grep -c 'php-fpm: pool ladng') ladng" >> "$LOG"
curl -s -o /dev/null -w "8220 after rename: %{http_code}\n" http://127.0.0.1:8220/api/v1/chirps >> "$LOG"

run() {
  name="$1"; base="$2"; pids="$3"
  rm -f /dev/shm/bench-sessions/sess_* 2>/dev/null || true
  echo "$(date +%H:%M:%S) start $name" >> "$LOG"
  sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name "$name" --base "$base" --profile steady --script benchmark.js --pids "$pids" > "/tmp/lr_$name.txt" 2>&1
  line=$(tail -1 "/tmp/lr_$name.txt")
  echo "$line" >> "$NEW"
  echo "$(date +%H:%M:%S) done $name: $line" >> "$LOG"
}
run c-lad-ap http://127.0.0.1:8090 "name:apache2|cmdline:pool bench-ladder"
run c-lad-fp http://127.0.0.1:8110 "cmdline:Caddyfile-8110"
run c-lad-ng http://127.0.0.1:8220 "name:nginx|cmdline:pool ladng"

# rebuild results.jsonl: first 21 rows (Windows era) + 20 matrix rows + 3 fresh ladder rows
python3 - <<'PY'
import json
p='/home/simon/bench/t2-chirps-repo/bench/results.jsonl'
lines=open(p).read().splitlines()
keep=lines[:21]+lines[27:47]
new=[l for l in open('/home/simon/bench/logs/ladder-rerun.jsonl').read().splitlines() if l.strip()]
open(p,'w').write('\n'.join(keep+new)+'\n')
print('results rows:', len(keep)+len(new))
PY
date +%H:%M:%S > "$DONE"
