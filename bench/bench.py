#!/usr/bin/env python
"""Local reproduction of the Laravel 2026 benchmark harness.

Runs the published k6 script against one arm, samples that arm's process CPU
and working set once a second, then applies the blog's own analysis rules:
  - bucket http_req_duration samples into 10-second windows from run start
  - ramp  : pick the full window with the most successful requests and zero
            HTTP failures; throughput = successes / 10
  - capacity: same rule as ramp, for the saturation profile (50 to 1000 rps
            over 10 minutes) that finds the knee rather than the queue
  - steady: pick the full window with the most successful requests; percentiles
            from that window's durations, interpolate at (n-1)*p/100

Usage:
  python bench.py --name laravel-rust --base http://localhost:8000 --profile steady --pids name:chirper-laravel-rust.exe

  python bench.py --name trongate-frankenphp --base http://localhost:8101 --profile steady --pids wsl:Debian:frankenphp

--pids accepts:
  name:<image>           match a Windows process image name
  cmdline:<substring>    match a Windows command line
  wsl:<distro>:<comm>    sum processes inside a WSL distro, via ps
  parent:<pid>           a process and its children
  <pid>,<pid>            an explicit list
Omit it and the run still completes, just without the CPU and memory columns.
"""
import argparse, datetime, json, os, re, subprocess, sys, threading, time
from array import array

K6 = os.environ.get("K6", "k6")  # set K6 to an absolute path if k6 is not on PATH
HERE = os.path.dirname(os.path.abspath(__file__))

def wsl_stats(spec):
    """CPU seconds and RSS for processes inside a WSL distro.

    Format is wsl:<distro>:<comm>. Windows cannot see these processes, so the
    numbers come from ps inside the distro, converting ps's cumulative CPU
    clock into seconds.
    """
    _, distro, comm = spec.split(":", 2)
    cmd = ["wsl.exe", "-d", distro, "--", "bash", "-lc",
           f"ps -C {comm} -o time=,rss="]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return 0.0, 0.0
    cpu = ws = 0.0
    for line in out.splitlines():
        bits = line.split()
        if len(bits) != 2:
            continue
        clock = bits[0]
        days = 0
        if "-" in clock:
            d, _, clock = clock.partition("-")
            days = int(d)
        parts = [int(x) for x in clock.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0)
        cpu += days * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]
        ws += int(bits[1]) / 1024.0
    return cpu, ws


def proc_stats(pids):
    """CPU seconds and working set for the given PIDs in one call.

    Get-Process is far cheaper than a CIM query, and both metrics come back
    together, which matters when this runs twice a second for 20 minutes.
    """
    if not pids:
        return 0.0, 0.0
    if isinstance(pids, list) and pids and isinstance(pids[0], str) and pids[0].startswith("wsl:"):
        return wsl_stats(pids[0])
    ids = ",".join(str(p) for p in sorted(set(pids)))
    cmd = ["powershell", "-NoProfile", "-Command",
           f"Get-Process -Id {ids} -ErrorAction SilentlyContinue | "
           "ForEach-Object { '{0};{1};{2}' -f $_.Id, "
           "$_.TotalProcessorTime.TotalSeconds, $_.WorkingSet64 }"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return 0.0, 0.0
    cpu = ws = 0.0
    for line in out.splitlines():
        bits = line.strip().split(";")
        if len(bits) != 3:
            continue
        try:
            cpu += float(bits[1])
            ws += float(bits[2]) / 1048576.0
        except ValueError:
            continue
    return cpu, ws


def children_of(parent):
    cmd = ["powershell", "-NoProfile", "-Command",
           f"Get-CimInstance Win32_Process -Filter \"ParentProcessId={parent}\" | "
           "ForEach-Object { $_.ProcessId }"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
        return [int(x) for x in out.split()]
    except Exception:
        return []


def by_image(image):
    cmd = ["powershell", "-NoProfile", "-Command",
           f"Get-CimInstance Win32_Process -Filter \"name='{image}'\" | "
           "ForEach-Object { $_.ProcessId }"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
        return [int(x) for x in out.split()]
    except Exception:
        return []


def by_cmdline(needle):
    """A process whose command line contains `needle`, plus its children."""
    cmd = ["powershell", "-NoProfile", "-Command",
           "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "
           f"'*{needle}*' -and $_.Name -eq 'httpd.exe' }} | "
           "ForEach-Object { $_.ProcessId }"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
        roots = [int(x) for x in out.split()]
    except Exception:
        roots = []
    kids = []
    for r in roots:
        kids += children_of(r)
    return sorted(set(roots + kids))


def sampler(pids_fn, stop, out):
    cpu, rss = proc_stats(pids_fn())
    prev_t = time.time()
    while not stop.is_set():
        time.sleep(1.0)
        now = time.time()
        dt = now - prev_t
        cur_cpu, cur_rss = proc_stats(pids_fn())
        out.append({"t": round(dt, 2),
                    "cpu_pct": round((cur_cpu - cpu) / dt * 100, 1) if dt > 0 else 0.0,
                    "rss_mb": round(cur_rss, 1)})
        prev_t, cpu = now, cur_cpu


def pct(sorted_vals, p):
    n = len(sorted_vals)
    if n == 0:
        return None
    pos = (n - 1) * p / 100.0
    lo, hi = int(pos), min(int(pos) + 1, n - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


PATTERN = re.compile(
    rb'"metric":"http_req_(duration|failed)".*?'
    rb'"time":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?[^"]*",'
    rb'"value":([-\d.eE+]+)[^\n]*?"phase":"load"')


def analyse(json_path, profile):
    """Stream the k6 trace in 64 MB blocks, applying the blog's windowing rules.

    A per-line json.loads pass over a 3.7 GB trace takes ~290 s; scanning blocks
    with one compiled regex takes ~45 s. Per-window state is an array of doubles,
    so memory stays in the tens of MB.
    """
    wins, start_ts, sec_cache = {}, None, {}
    iso = datetime.datetime.fromisoformat
    tail = b""
    with open(json_path, "rb") as fh:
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
            for m in PATTERN.finditer(data):
                sec = m.group(2).decode()
                frac = m.group(3)
                val = float(m.group(4))
                base = sec_cache.get(sec)
                if base is None:
                    base = sec_cache[sec] = iso(sec).timestamp()
                ts = base + (float(b"0." + frac) if frac else 0.0)
                if start_ts is None or ts < start_ts:
                    start_ts = ts
                w = int((ts - start_ts) // 10)
                d = wins.get(w)
                if d is None:
                    d = wins[w] = [array("d"), 0, 0]   # durations, ok, failed
                if m.group(1) == b"failed":
                    if val >= 1:
                        d[2] += 1
                    else:
                        d[1] += 1
                else:
                    d[0].append(val)

    if not wins:
        return {"error": "no load points"}
    full = sorted(w for w, d in wins.items() if len(d[0]) > 0)
    if len(full) > 1:
        full = full[:-1]          # drop the partial trailing window
    if profile in ("ramp", "capacity"):
        cands = [w for w in full if wins[w][2] == 0] or full
        best = max(cands, key=lambda w: wins[w][1])
    else:
        best = max(full, key=lambda w: wins[w][1])

    vals = sorted(wins[best][0])
    return {
        "window_index": best,
        "rps": round(wins[best][1] / 10.0, 1),
        "p50": round(pct(vals, 50), 1),
        "p95": round(pct(vals, 95), 1),
        "p99": round(pct(vals, 99), 1),
        "window_samples": len(vals),
        "window_failures": wins[best][2],
        "total_failures": sum(d[2] for d in wins.values()),
        "total_requests": sum(d[1] + d[2] for d in wins.values()),
        "windows": len(wins),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--profile", required=True, choices=["steady", "ramp", "capacity"])
    ap.add_argument("--script", default=os.path.join(HERE, "benchmark.js"))
    ap.add_argument("--pids", default="", help="comma separated PIDs, or 'parent:NNN'")
    ap.add_argument("--tag", default="")
    ap.add_argument("--prune", action="store_true", help="delete the k6 trace after analysis")
    args = ap.parse_args()

    def _one(spec):
        if spec.startswith("parent:"):
            parent = int(spec.split(":")[1])
            return lambda: [parent] + children_of(parent)
        if spec.startswith("name:"):
            image = spec.split(":", 1)[1]
            return lambda: by_image(image)
        if spec.startswith("wsl:"):
            return lambda: [spec]
        if spec.startswith("cmdline:"):
            needle = spec.split(":", 1)[1]
            return lambda: by_cmdline(needle)
        fixed = [int(x) for x in spec.split(",") if x.strip()]
        return lambda: fixed

    parts = [p for p in args.pids.split("|") if p.strip()]
    fns = [_one(p) for p in parts] or [lambda: []]
    pids_fn = lambda: sorted(set(sum((fn() for fn in fns), [])))

    # warm up so opcache / connection pools are hot before measuring
    import urllib.request
    for _ in range(5):
        try:
            urllib.request.urlopen(args.base + "/api/v1/chirps", timeout=10).read()
        except Exception as e:
            print("warmup failed:", e, file=sys.stderr)

    out_json = os.path.join(HERE, f"run-{args.name}{args.tag}.json")
    samples, stop = [], threading.Event()
    th = threading.Thread(target=sampler, args=(pids_fn, stop, samples), daemon=True)
    th.start()

    t_start = time.time()
    # Forward the optional VU pool overrides so the workload can be tuned the
    # same way Laravel's published generator is.
    extra = []
    for key in ("PREALLOC_VUS", "MAX_VUS"):
        if os.environ.get(key):
            extra += ["-e", f"{key}={os.environ[key]}"]

    proc = subprocess.run([K6, "run", "-q", "--out", f"json={out_json}",
                           "-e", f"BASE_URL={args.base}", "-e", f"PROFILE={args.profile}",
                           *extra, args.script], capture_output=True, text=True)
    wall = time.time() - t_start
    stop.set()
    th.join(timeout=5)

    if proc.returncode != 0:
        print("k6 failed:", proc.stdout[-2000:], proc.stderr[-2000:])
        sys.exit(1)

    res = analyse(out_json, args.profile)
    if args.prune:
        try:
            os.remove(out_json)
        except OSError:
            pass
    cpus = [s["cpu_pct"] for s in samples] or [0]
    rss = [s["rss_mb"] for s in samples] or [0]
    res.update({
        "arm": args.name, "profile": args.profile, "wall_s": round(wall, 1),
        "cpu_mean_pct": round(sum(cpus) / len(cpus), 1),
        "cpu_max_pct": round(max(cpus), 1),
        "rss_max_mb": round(max(rss), 1),
        "rss_mean_mb": round(sum(rss) / len(rss), 1),
        "pid_count": len(pids_fn()),
    })
    print(json.dumps(res))
    with open(os.path.join(HERE, "results.jsonl"), "a") as fh:
        fh.write(json.dumps(res) + "\n")


LINUX = sys.platform.startswith("linux")
_CLK = os.sysconf("SC_CLK_TCK") if LINUX else 100

if LINUX:
    def _stat(pid):
        with open(f"/proc/{pid}/stat") as fh:
            f = fh.read()
        rest = f[f.rfind(")") + 2:].split()
        return int(rest[1]), int(rest[11]), int(rest[12])  # ppid, utime, stime

    def proc_stats(pids):
        ticks = rss_kb = 0
        for pid in sorted(set(int(p) for p in pids)):
            try:
                _, ut, st = _stat(pid)
                ticks += ut + st
                with open(f"/proc/{pid}/status") as fh:
                    for ln in fh:
                        if ln.startswith("VmRSS:"):
                            rss_kb += int(ln.split()[1])
                            break
            except (OSError, ValueError, IndexError):
                continue
        return ticks / _CLK, rss_kb / 1024.0

    def children_of(parent):
        parent = int(parent)
        out = []
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    if _stat(d)[0] == parent:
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



if __name__ == "__main__":
    main()
