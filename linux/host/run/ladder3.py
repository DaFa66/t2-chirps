#!/usr/bin/env python3
"""The squeeze, second pass: lean client (no body parsing), adaptive rungs.

For each arm: run quick.js at 2,000 rps for --secs, then the next rung (2,500,
3,000 ...) until a rung stops being clean. A clean rung has zero failed
requests and no material number of dropped iterations. With no JSON trace the
generator costs a fraction of what it did on the 20 minute ramp, so the arms,
not the generator, decide where each one stops.

Appends one JSON line per rung and skips rungs already recorded, so it can be
re-run after an interruption. k6's own --summary-export is the measurement.
"""
import argparse, json, os, subprocess, threading, time

K6 = "/usr/local/bin/k6"
BENCH = "/home/simon/bench/t2-chirps-repo/bench"
LOGS = "/home/simon/bench/logs"
CLK = os.sysconf("SC_CLK_TCK")

ARMS = [
    ("g-ng", 8205, "name:nginx|cmdline:pool bench-off"),
    ("g-fp", 8106, "cmdline:Caddyfile-8106"),
    ("laravel-rust", 8000, "cmdline:chirper-laravel-rust"),
    ("laravel-go", 8001, "cmdline:laravel-go/app"),
    ("a-fp", 8101, "cmdline:Caddyfile-8101"),
    ("a-ng", 8200, "name:nginx|cmdline:pool bench-on"),
    ("f-ng", 8206, "name:nginx|cmdline:pool bench-phalcon"),
    ("a-ap", 8080, "name:apache2|cmdline:pool bench-on"),
    ("g-ap", 8085, "name:apache2|cmdline:pool bench-off"),
    ("f-ap", 8086, "name:apache2|cmdline:pool bench-phalcon"),
]


def _stat(pid):
    with open(f"/proc/{pid}/stat") as fh:
        f = fh.read()
    rest = f[f.rfind(")") + 2:].split()
    return int(rest[1]), int(rest[11]), int(rest[12])  # ppid, utime, stime


def children_of(parent):
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                if _stat(d)[0] == int(parent):
                    out.append(int(d))
            except (OSError, ValueError, IndexError):
                pass
    return out


def by_image(image):
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/comm") as fh:
                    if fh.read().strip() == image:
                        out.append(int(d))
            except OSError:
                pass
    return out


def by_cmdline(needle):
    roots = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/cmdline", "rb") as fh:
                    c = fh.read().replace(b"\0", b" ").decode(errors="ignore")
                if needle in c:
                    roots.append(int(d))
            except OSError:
                pass
    kids = [k for r in roots for k in children_of(r)]
    return sorted(set(roots + kids))


def resolve(part):
    part = part.strip()
    if part.startswith("name:"):
        return by_image(part.split(":", 1)[1])
    if part.startswith("cmdline:"):
        return by_cmdline(part.split(":", 1)[1])
    return [int(x) for x in part.split(",") if x.strip()]


def arm_pids(selector):
    pids = set()
    for part in selector.split("|"):
        pids.update(resolve(part))
    return sorted(pids)


def arm_stats(selector):
    ticks = rss = 0
    for pid in arm_pids(selector):
        try:
            _, ut, st = _stat(pid)
            ticks += ut + st
            with open(f"/proc/{pid}/status") as fh:
                for ln in fh:
                    if ln.startswith("VmRSS:"):
                        rss += int(ln.split()[1])
                        break
        except (OSError, ValueError, IndexError):
            pass
    return ticks / CLK, rss / 1024.0


def package_temp():
    try:
        out = subprocess.run(["sensors"], capture_output=True, text=True, timeout=10).stdout
        for ln in out.splitlines():
            if "Package id 0" in ln:
                return float(ln.split("+")[1].split("°")[0])
    except Exception:
        pass
    return None


def sample(selector, stop, out):
    cpu, rss = arm_stats(selector)
    prev = time.time()
    last_temp = 0.0
    while not stop.is_set():
        time.sleep(1.0)
        now = time.time()
        dt = now - prev
        cur_cpu, cur_rss = arm_stats(selector)
        rec = {"cpu_pct": round((cur_cpu - cpu) / dt * 100, 1) if dt > 0 else 0.0,
               "rss_mb": round(cur_rss, 1)}
        if now - last_temp >= 5:
            rec["temp_c"] = package_temp()
            last_temp = now
        out.append(rec)
        prev, cpu = now, cur_cpu


def load_rows(path):
    rows = {}
    if os.path.exists(path):
        with open(path) as fh:
            for ln in fh:
                ln = ln.strip()
                if ln:
                    try:
                        r = json.loads(ln)
                        rows[(r["arm"], r["rate"])] = r
                    except Exception:
                        pass
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="all")
    ap.add_argument("--rungs", default="1500,2000,2500,3000,3500,4000,4500")
    ap.add_argument("--secs", type=int, default=45)
    ap.add_argument("--out", default=os.path.join(LOGS, "squeeze2-results.jsonl"))
    ap.add_argument("--done", default=os.path.join(LOGS, "squeeze4.done"))
    ap.add_argument("--refine", type=int, default=125)
    args = ap.parse_args()

    rungs = [int(x) for x in args.rungs.split(",")]
    wanted = None if args.arms == "all" else set(args.arms.split(","))
    rows = load_rows(args.out)
    open(args.done, "w").close()
    os.remove(args.done)

    for arm, port, selector in ARMS:
        if wanted is not None and arm not in wanted:
            continue
        lo = None
        hi = None
        prior = [r for (a, rt), r in rows.items() if a == arm]
        plos = [r["rate"] for r in prior if r.get("clean")]
        if plos:
            lo = max(plos)
        phis = [r["rate"] for r in prior if not r.get("clean") and (lo is None or r["rate"] > lo)]
        if phis:
            hi = min(phis)
        queue = list(rungs)
        if hi is not None:
            queue = [q for q in queue if q < hi]
        if lo is not None and hi is not None and hi - lo > args.refine:
            mid = (lo + hi) // 2
            if (arm, mid) not in rows:
                queue.insert(0, mid)
        while queue:
            rate = queue.pop(0)
            if (arm, rate) in rows:
                r0 = rows[(arm, rate)]
                if r0.get("clean"):
                    lo = rate
                elif hi is None or rate < hi:
                    hi = rate
                continue
            subprocess.run("find /dev/shm/bench-sessions -maxdepth 1 -type f -delete 2>/dev/null || true",
                           shell=True)
            samples, stop = [], threading.Event()
            th = threading.Thread(target=sample, args=(selector, stop, samples), daemon=True)
            th.start()
            summary = "/tmp/squeeze-summary.json"
            if os.path.exists(summary):
                os.remove(summary)
            t0 = time.time()
            env = dict(os.environ, K6=K6)
            proc = subprocess.run(
                [K6, "run", "-q", "--summary-export", summary,
                 "-e", f"BASE_URL=http://127.0.0.1:{port}", "-e", f"RATE={rate}",
                 "-e", f"DURATION={args.secs}", "squeeze.js"],
                cwd=BENCH, env=env, capture_output=True, text=True)
            wall = time.time() - t0
            stop.set()
            th.join(timeout=5)
            if proc.returncode != 0 or not os.path.exists(summary):
                print(f"{arm} {rate}: k6 failed {proc.stderr[-400:]}", flush=True)
                with open(os.path.join(LOGS, "squeeze2-progress.log"), "a") as fh:
                    fh.write(f"{time.strftime('%H:%M:%S')} {arm} {rate} K6-FAILED\n")
                break
            with open(summary) as fh:
                m = json.load(fh)["metrics"]
            req = m["http_reqs"]
            fail = m.get("http_req_failed", {})
            dur = m["http_req_duration"]
            dropped = int(m.get("dropped_iterations", {}).get("count", 0) or 0)
            cpus = [s["cpu_pct"] for s in samples] or [0.0]
            rss = [s["rss_mb"] for s in samples] or [0.0]
            temps = [s["temp_c"] for s in samples if s.get("temp_c") is not None] or [None]
            row = {
                "arm": arm, "port": port, "rate": rate, "secs": args.secs, "wall_s": round(wall, 1),
                "achieved": round(req["rate"], 1), "requests": int(req["count"]),
                "failed": int(fail.get("passes", 0) or 0),
                "dropped": dropped,
                "p50": round(dur["med"], 2), "p95": round(dur["p(95)"], 2),
                "p99": round(dur["p(99)"], 2), "avg": round(dur["avg"], 2), "max": round(dur["max"], 2),
                "cpu_mean_pct": round(sum(cpus) / len(cpus), 1),
                "cpu_max_pct": round(max(cpus), 1),
                "rss_max_mb": round(max(rss), 1),
                "pid_count": len(arm_pids(selector)),
                "temp_max": max([t for t in temps if t is not None], default=None),
            }
            clean = row["failed"] == 0 and dropped <= max(2, int(0.001 * rate * args.secs))
            row["clean"] = clean
            with open(args.out, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            with open(os.path.join(LOGS, "squeeze2-progress.log"), "a") as fh:
                fh.write(f"{time.strftime('%H:%M:%S')} {arm} {rate} -> achieved {row['achieved']} "
                         f"failed {row['failed']} dropped {dropped} p50 {row['p50']} p95 {row['p95']} "
                         f"cpu {row['cpu_mean_pct']}/{row['cpu_max_pct']} clean {clean}\n")
            print(json.dumps(row), flush=True)
            rows[(arm, rate)] = row
            if clean:
                lo = rate
            else:
                hi = rate if hi is None else min(hi, rate)
                queue = [r for r in queue if r < rate]
                if lo is not None and hi - lo > args.refine:
                    mid = (lo + hi) // 2
                    if (arm, mid) not in rows and mid not in queue:
                        queue.insert(0, mid)
                if lo is None:
                    break
    with open(args.done, "w") as fh:
        fh.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")


if __name__ == "__main__":
    main()

