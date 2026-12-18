#!/usr/bin/env python3
"""Per-window shape of a capacity ramp trace: offered rps vs p50/p95 and failures."""
import json, re, sys, glob, os
from array import array

PAT = re.compile(
    rb'"metric":"http_req_(duration|failed)".*?'
    rb'"time":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?[^"]*",'
    rb'"value":([-\d.eE+]+)[^\n]*?"phase":"load"'
)

def windows(path):
    wins, start = {}, None
    tail = b""
    with open(path, "rb") as fh:
        while True:
            block = fh.read(1 << 26)
            if not block:
                break
            data = tail + block
            cut = data.rfind(b"\n")
            if cut == -1:
                tail = data
                continue
            tail = data[cut + 1:]
            data = data[:cut + 1]
            for m in PAT.finditer(data):
                # coarse bucketing by wall seconds is enough for 10 s windows
                sec = m.group(2).decode()
                # 10 s bucket on the last two digits of the second
                try:
                    ss = int(sec[-2:])
                except ValueError:
                    continue
                key = sec[:-2] + "%02d" % (ss - ss % 10)
                if start is None or key < start:
                    start = key
                d = wins.setdefault(key, [array("d"), 0, 0])
                if m.group(1) == b"failed":
                    if float(m.group(4)) >= 1:
                        d[2] += 1
                    else:
                        d[1] += 1
                else:
                    d[0].append(float(m.group(4)))
    out = []
    for k in sorted(wins):
        v, ok, bad = wins[k]
        v = sorted(v)
        if not v and ok == 0 and bad == 0:
            continue
        p50 = v[len(v) // 2] if v else 0
        p95 = v[int(len(v) * 0.95)] if v else 0
        out.append({"win": k[11:], "ok": ok, "bad": bad, "rps": round(ok / 10.0, 1),
                    "p50": round(p50, 1), "p95": round(p95, 1)})
    return out

def main():
    files = sys.argv[1:] or sorted(glob.glob("/home/simon/bench/t2-chirps-repo/bench/run-*.json"))
    for f in files:
        name = os.path.basename(f)[4:-5]
        w = windows(f)
        if not w:
            print(name, "no points")
            continue
        base = sorted(x["p50"] for x in w[:3])[1] if len(w) >= 3 else w[0]["p50"]
        knee = 0
        first_bad = None
        tot_bad = sum(x["bad"] for x in w)
        tot_ok = sum(x["ok"] for x in w)
        for x in w:
            if x["p95"] <= max(2 * base, base + 3):
                knee = max(knee, x["rps"])
            if x["bad"] and first_bad is None:
                first_bad = x
        peak_ok = max(x["rps"] for x in w)
        print(f"{name:10} base_p50 {base:5}  flat_to {knee:6.1f} rps  peak_ok {peak_ok:6.1f}  "
              f"first_fail {first_bad['rps'] if first_bad else 0:6.1f} rps"
              f"  ok {tot_ok} bad {tot_bad}")
        if os.environ.get("DETAIL"):
            for x in w:
                print(f"  {x['win']} rps {x['rps']:6.1f} p50 {x['p50']:7.1f} p95 {x['p95']:8.1f} bad {x['bad']}")

if __name__ == "__main__":
    main()
