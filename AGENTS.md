# AGENTS.md

Orientation for a coding assistant working in this repository. Read this first; the
README is the long form, and the two published write-ups are the narrative.

## What this is

A Trongate v2 implementation of Laravel's Chirper JSON API, the k6 harness that ran it
against Laravel's Rust, Go and PHP apps, and the raw results from two benchmark runs on
two machines:

- **Windows desktop (first run)**. Write-up:
  https://phpup.org/blog/laravel-rust-go-trongate-v2-benchmark. Data: `bench/results.jsonl`
  (rows 1 to 21).
- **Debian 13 laptop (rerun)**. Write-up:
  https://phpup.org/blog/trongate-v2-benchmark-on-linux. Data: `linux/results.jsonl`
  (steady, capacity, ramp), `linux/squeeze.jsonl` (the flat-hold top-end ladder),
  host configuration in `linux/host/`.

Both write-ups link to this repository. MIT licence, see `LICENSE`.

## Files at a glance

| Path | What it is |
| --- | --- |
| `README.md` | Everything: results, setup for every arm, the Linux rig, run order, limits |
| `database/schema.sql`, `database/seed.sql` | Tables and the shared seed (10 authors, 200 chirps) |
| `trongate/` | The Trongate v2 module (`modules/chirps/`) and routes |
| `rawPHP/index.php` | Arm G: the whole API as one plain PHP file |
| `phalcon/index.php`, `phalcon/fpm.conf.example` | Arm F: Phalcon 5.24.1 Micro, and its FPM pool |
| `bench/bench.py` | Runner and analyser: samples CPU/RSS, applies the window rules |
| `bench/benchmark.js` | k6 workload (50/20/10/20 mix; steady, ramp, capacity profiles) |
| `bench/squeeze.js`, `quick.js`, `quick_lean.js` | Flat-rate squeeze workloads (no body parsing, no JSON trace) |
| `bench/peak.js`, `benchmark-smoke.js` | The old 2,000 rps ceiling test; a smoke workload |
| `bench/results.jsonl` | Windows rows, good and bad (21) |
| `linux/results.jsonl` | Linux rows from `bench.py` (63: 29 steady, 25 capacity, 9 ramp) |
| `linux/squeeze.jsonl` | Linux squeeze ladder (90 rows, one per arm and rate) |
| `linux/host/` | Configs and batch scripts from the Linux rig: Apache, nginx, Caddy, FPM pools, preload scripts, `run/` |
| `charts/` | Figures used in the README (Windows PNGs, Linux WebPs) |

## Rules of evidence (do not break these)

1. **Never edit, retouch or delete a results row.** Both JSONL files are append-only
   history, including the runs that went wrong. A fixed run is appended as a new row, not
   swapped in for a bad one.
2. **Never mix profiles or clients.** `steady`, `capacity` and `ramp` come from
   `bench.py` + `benchmark.js` (a JSON trace read in 10-second windows). Squeeze rows come
   from `squeeze.js` + k6's `--summary-export` (a flat 45-second hold). They are different
   measurements and must not be pooled or averaged together.
3. **Laravel PHP has no squeeze row.** Its roughly 210 rps figure is the best window of the
   1 to 2,000 ramp and has already stopped; do not present it beside the flat holds as the
   same kind of number.
4. **A clean squeeze rung** has `failed == 0` and `dropped <= max(2, int(0.001 * rate * secs))`.
   An arm's top-end figure is its highest clean rung. `linux/squeeze.jsonl` carries
   `clean` on every row; trust it, or recompute with that rule.
5. **Derived columns.** CPU milliseconds per request is `cpu_mean_pct / rps * 10`
   (`cpu_mean_pct` is a percentage of one core). In squeeze rows, `p50`/`p95` come from
   k6's summary for the run; in `bench.py` rows they come from the selected 10-second
   window. Peak RSS is summed across sampled worker processes.
6. **If you change a number in the README**, check both blog posts for the same number
   (they were written from these same rows) and any chart that shows it.

## Which rows are the trusted ones

- `bench/results.jsonl`: the 21 Windows rows, as committed on the first run's day.
- `linux/results.jsonl`: for `a-fp` and `d-fp`, there are two `capacity` rows, and for
  `a-fp` two `ramp` rows. Use the rows with `total_failures` 0 (the clean re-runs); the
  other ones are the FrankenPHP session-file collapse, kept on purpose. Tags are not
  stored in the row; the good row is the one with no failures and `window_index` near the
  end (`windows - 2`).
- Steady baseline for the 8-row framework matrix: `a-*`, `b-*`, `c-*`, `d-*`, `e-*`,
  `f-*`, `g-*`, `c-lad-*` at `profile: steady`.
- Preload rows are `c-lad-ap`, `c-lad-ng`, `c-lad-fp`.
- Top end: `linux/squeeze.jsonl`, highest `clean: true` per `arm`.
- Laravel: `laravel-rust`, `laravel-go`, `laravel-php-octane`, `laravel-php-apache`
  (plus `laravel-php-apache-steady2`), `laravel-php-nginx` in `linux/results.jsonl`.

## Reproducing the Linux rerun (short version)

Long form: README, "The Linux rerun: the box, the services and the run order", plus
`linux/host/README.md`. The host files assume the rig's layout under
`/home/simon/bench`; adjust paths and ports.

1. **Box**: Debian 13, phpup's Linux stack (PHP 8.6.0, MariaDB 13.1.2, Apache 2.4.72),
   nginx 1.26, FrankenPHP 1.14.1 static binary, k6 v1.4.0, CPU governor `performance`,
   `lm-sensors`, `php8.6-dev`, Rust 1.99.1, Go 1.27.
2. **Databases**: `chirper_t2`, `chirper_rust`, `chirper_go`, `chirper_php`; schema and
   seed as in README section 1.
3. **Laravel arms**: `linux/host/run/laravel_setup.sh` builds Rust and Go, installs the PHP
   app, runs migrations, and loads the seed.
4. **Trongate arms**: five app trees A to E from `trongate/`; A is stock, B removes
   `session_start()` from `engine/ignition.php`, C adds the guarded `STATELESS_ROUTES`
   policy, D is C with an empty list, E strips three unused helpers and the interceptor
   block (code in the README). Arm F is `phalcon/index.php`; arm G is `rawPHP/index.php`;
   C + preload adds an `opcache.preload` script from `linux/host/preload/`.
5. **Services**: FPM pools from `linux/host/php/` (main ini = stock 8.6 + `php-extras.ini`),
   Apache site `linux/host/apache/bench.conf`, nginx with `linux/host/nginx/nginx.conf`,
   FrankenPHP via `linux/host/run/start_frankenphp.sh`, Phalcon FPM master as in the
   README's Phalcon section.
6. **Batches**, one at a time, never two on the box at once: `preload_runs.sh`,
   `matrix_runs.sh` (steady), `ladder_rerun.sh`, `capacity_runs.sh`,
   `ramp_after_capacity.sh`, `redo_runs.sh`, `laravel_setup.sh` then `laravel_runs.sh`,
   and last the ladder `ladder3.py` (or the k6 command in the README). The
   scripts append to `/home/simon/bench/logs/*.jsonl`; `bench.py` itself appends to
   `bench/results.jsonl`, so run new work in a copy of `bench/` or move the file first.
   Delete `/dev/shm/bench-sessions/sess_*` with `find ... -delete` before each run.
7. **Ladder**: `ladder3.py` uses `squeeze.js`, 45-second holds, 25 preallocated VUs,
   `--summary-export`, rungs from 1,500 upward, clean rule above, bisect in 125 rps steps.

## Traps that bit on this rig

- **k6's JSON trace is not free.** `--out json=...` cost the generator about 2 ms of CPU
  per request and capped every fast arm at about 1,975 rps on the 20-minute ramp. For the
  top end, measure with `--summary-export` only.
- **Apache keep-alive and big VU pools.** With `KeepAliveTimeout 5` and 600 preallocated
  VUs, all three Apache squeeze arms failed about 2% of requests at five seconds (idle VUs
  on closed sockets). `squeeze.js` preallocates 25; that version is the valid one.
- **Session files.** Every session-on PHP arm writes a session file per request when the
  client keeps no cookie. Keep `session.save_path` on `/dev/shm`, clear with
  `find ... -delete` (not `rm sess_*`, which fails with "Argument list too long"), and set
  `session.gc_probability=0`, especially for FrankenPHP, whose embedded PHP defaults to
  1 in 100 and can walk millions of files while holding a worker (a 19.5-second request).
- **`opcache.validate_timestamps=0`.** No code change is seen until FPM/FrankenPHP is
  restarted.
- **Pool-name collisions.** `--pids` matches `cmdline:pool <name>` as a substring;
  `bench-ladder` also matched `bench-ladder-ng` children, so the nginx ladder pool was
  renamed `ladng`.
- **PHPRC for FrankenPHP.** It only loads the benchmark ini if started with
  `PHPRC=/home/simon/bench/php/frankenphp.ini` (and an `XDG_DATA_HOME`).
- **Debian's `fastcgi_params`** sets `HTTP_HOST` to `$host` (port dropped); the nginx
  blocks include it and then set `fastcgi_param HTTP_HOST $http_host`.
- **DB user.** `root` is a `localhost` account with an empty password; the apps connect
  through `127.0.0.1` and MariaDB's host resolution matches it.
- **VU pool for `bench.py` runs.** `bench.py` passes `PREALLOC_VUS`/`MAX_VUS` through only
  if exported; otherwise `benchmark.js` uses its defaults (200 preallocated, 1,500 max),
  which is what the Linux steady/capacity/ramp runs used.

## Where the write-ups live

The blog posts are part of the separate `DaFa66/phpup-org` site (local working copy
`C:\phpup\www\phpup-org`). Article bodies are `tools/seed/linux-benchmark-post.php`
(Linux rerun) and `tools/seed/benchmark-post.php` (Windows run). The importers are
`tools/seed_linux_benchmark_post.php` and `tools/seed_blog.php`. Publishing is
`deploy.sh` from that repo (needs a clean git tree) followed by the importer inside the
`phpup-org-fpm` container.
