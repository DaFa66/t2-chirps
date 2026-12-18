# The harness

The harness files:

- `benchmark.js` is the k6 workload, derived from Laravel's with two changes,
  both marked `// LOCAL` in the source: `BASE_URL` may carry a path prefix, and
  the VU pool is settable with `PREALLOC_VUS` and `MAX_VUS`. Defaults match
  upstream (200 and 1,500).
- `peak.js` is the same workload with the ramp replaced by a flat 2,000
  requests per second for 90 seconds. It produced the "held the generator's
  ceiling" figure, and it is not comparable with a 20 minute ramp.
- `bench.py` runs one profile against one arm, samples that arm's CPU and RSS
  once a second, then applies Laravel's own windowing rules to the k6 samples.
  Profiles are `steady`, `ramp` and `capacity` (50 to 1,000 rps over ten minutes,
  analysed like the ramp to find the knee). On Linux it reads `/proc` for CPU
  ticks and `VmRSS`; on Windows it uses the performance counters, and the `wsl:`
  selector reads a distro's processes.
- `quick.js`, `quick_lean.js` and `squeeze.js` are flat-rate squeeze workloads:
  the same traffic mix, one offered rate for the whole run, no JSON trace, and
  k6's own summary export as the measurement. `quick.js` still parses response
  bodies; the other two only check status and timeouts, and `squeeze.js`
  preallocates 25 VUs. That is the one used for the Linux ladder.

```sh
python bench.py --name <label> --base http://host:port --profile steady|ramp|capacity \
    --pids <process selector> [--script benchmark.js] [--prune]
```

`--pids` is the only thing with any subtlety:

| Selector | Meaning |
| --- | --- |
| `name:httpd.exe` | processes by executable name (Windows image name, or Linux `comm`) |
| `cmdline:bench-httpd.conf` | a command-line substring, to pick one of several servers |
| `wsl:Debian:frankenphp` | sum processes inside a WSL distro, by comm |
| `parent:1234` | a process and its children |
| `1234,5678` | explicit PIDs |

Join several selectors with `|` to sum their processes, for example
`name:apache2|cmdline:pool bench-on` for one Apache instance and its FPM pool.
Omit `--pids` and the run still completes, just with the CPU and memory columns
at zero. A process that cannot be seen from Windows, such as anything inside
WSL, needs the `wsl:` form.

## results.jsonl

The Windows runs are in `results.jsonl`; the Linux runs (steady, capacity and
ramp) are in `../linux/results.jsonl`, and the Linux flat-hold ladder is in
`../linux/squeeze.jsonl`. Every run ever made is kept, including the bad ones.
One JSON object per line.

| Field | Meaning |
| --- | --- |
| `rps` | measured throughput of the selected window, not the offered rate |
| `p50` / `p95` / `p99` | percentiles from that same window, in milliseconds |
| `cpu_mean_pct` | mean CPU of the sampled processes, percentage of one core |
| `cpu_max_pct` | peak of the same, useful for spotting a saturation spike |
| `rss_max_mb` / `rss_mean_mb` | working set, peak and mean |
| `total_failures` / `total_requests` | over the whole run, not the window |
| `window_index` / `windows` | which 10-second window was selected |

Known bad rows, left in on purpose so nobody mistakes them for results:

- `laravel-php/ramp` and `laravel-php` rows with a negative `cpu_mean_pct`
  were taken while the machine was saturated and Apache was refusing
  connections. The throughput figure is real, the CPU figure is not.
- `trongate-v2/ramp` hit Windows Apache's thread ceiling and failed 17,979
  requests. It records the collapse, not a peak.
- Any row whose `total_failures` is a large fraction of `total_requests` should
  be read as a failure of the rig, not of the application.
