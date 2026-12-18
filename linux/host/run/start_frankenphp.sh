#!/bin/bash
# start the FrankenPHP arms A-G as simon
export PHPRC=/home/simon/bench/php/frankenphp.ini
export XDG_DATA_HOME=/home/simon/bench/frankenphp-data
for port in 8101 8102 8103 8104 8105 8106; do
  nohup /home/simon/bench/bin/frankenphp run --config /home/simon/bench/caddy/Caddyfile-$port \
    > /home/simon/bench/logs/frankenphp-$port.log 2>&1 &
done
