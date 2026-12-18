#!/bin/bash
cd /home/simon/bench/bin
python3 ladder2.py --arms a-ap,g-ap,f-ap --rungs 750,1000,1250,1500,1750,2000,2250 --secs 45 --out /home/simon/bench/logs/squeeze2-results.jsonl --done /tmp/sq-apache.done >> /home/simon/bench/logs/squeeze3_runner.log 2>&1
python3 ladder2.py --arms g-ng --rungs 4750,4875,5000,5250,5500,6000 --secs 45 --out /home/simon/bench/logs/squeeze2-results.jsonl --done /tmp/sq-gng.done >> /home/simon/bench/logs/squeeze3_runner.log 2>&1
date > /home/simon/bench/logs/squeeze3.done
