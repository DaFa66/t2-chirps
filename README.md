# Trongate v2 Chirper benchmark

A Trongate v2 implementation of the Chirper JSON API used in [Laravel's 2026 framework benchmark](https://laravel.com/blog/laravel-rust-benchmark), together with the harness and the raw results from running it against Laravel's Rust, Go and PHP ports on the same machine.

The short version: on identical hardware and identical data, Trongate v2 costs about a quarter of the CPU per request that Laravel's PHP does, and the web server you put in front of it matters more than the language you write in.

This repository holds two runs of the benchmark. The first is the Windows desktop run described below (write-up: [What Trongate v2 actually costs](https://phpup.org/blog/laravel-rust-go-trongate-v2-benchmark)); its data is `bench/results.jsonl`. The second is a rerun on a wiped Debian 13 laptop (write-up: [The cost of abstraction](https://phpup.org/blog/trongate-v2-benchmark-on-linux)), with its data in `linux/` and its findings next.

## The Linux rerun (Debian 13)

The same harness and the same two endpoints, on a dedicated laptop: a wiped Clevo with Debian 13, an Intel i7-3740QM (four cores, eight threads), 32 GB of RAM and a Crucial SSD. Apache 2.4 with PHP-FPM (not mod_php), nginx 1.26 with the same FPM pools, FrankenPHP 1.14.1 in classic mode; MariaDB 13.1.2, OPcache on with timestamp checks off, sixteen static FPM workers, no access logs, CPU governor pinned to performance. PHP 8.6.0 on every PHP arm, k6 1.4.0 on the same machine, otherwise idle.

The comparison grew: Trongate v2 in five configurations (stock with sessions on, `session_start()` removed, the `STATELESS_ROUTES` switch with `chirps` listed, the same block listing nothing, and stripped to what the endpoint needs), plus an OPcache preload run, Phalcon 5.24.1 as a Micro app, and a raw PHP file with no framework, on every server each can run on. Phalcon is a C extension and does not load on FrankenPHP. Laravel's Rust and Go ports and its PHP app (Octane, plus copies on the Apache and nginx FPM pools) ran on the same box.

Steady load, 50 requests per second for five minutes, one application at a time, zero failed requests on every row:

| Application | Median | CPU per request | Peak RSS |
| --- | --- | --- | --- |
| Laravel Rust | 1.7 ms | 1.6 ms | 195 MB |
| Raw PHP on FrankenPHP | 1.7 ms | 1.8 ms | 330 MB |
| Laravel Go | 1.9 ms | 2.3 ms | 209 MB |
| Trongate v2 on FrankenPHP | 1.9 ms | 2.7 ms | 664 MB |
| Raw PHP on nginx + FPM | 1.5 ms | 4.2 ms | 587 MB |
| Raw PHP on Apache + FPM | 1.5 ms | 4.4 ms | 594 MB |
| Trongate v2 on nginx + FPM | 1.8 ms | 4.5 ms | 576 MB |
| Phalcon Micro on nginx + FPM | 1.8 ms | 4.5 ms | 767 MB |
| Trongate v2 on Apache + FPM | 1.8 ms | 4.6 ms | 584 MB |
| Phalcon Micro on Apache + FPM | 1.9 ms | 4.6 ms | 774 MB |
| Laravel PHP on Octane | 17.7 ms | 16.2 ms | 385 MB |
| Laravel PHP on nginx + FPM | 21.3 ms | 23.2 ms | 826 MB |
| Laravel PHP on Apache + FPM | 21.5 ms | 23.4 ms | 833 MB |

Peak RSS is summed across worker processes; every FPM worker counts the shared OPcache in its own RSS, so the PHP rows overstate the memory the application itself uses and are not directly comparable with the single-process Rust and Go rows.

![Median response time and CPU per request at 50 requests per second on the Linux box](charts/linux-steady.webp)

What the framework costs, CPU milliseconds per request at 50 requests per second (median response time was 1.5 to 1.9 ms on every row and nothing failed):

| Build | Apache + FPM | nginx + FPM | FrankenPHP |
| --- | --- | --- | --- |
| A. Stock Trongate v2, sessions on | 4.63 | 4.47 | 2.65 |
| B. `session_start()` removed | 4.51 | 4.39 | 2.40 |
| C. `STATELESS_ROUTES` with `chirps` listed | 4.49 | 4.39 | 2.40 |
| D. the same guard, nothing listed | 4.61 | 4.47 | 2.61 |
| E. stripped to essentials | 4.49 | 4.43 | 1.94 |
| F. Phalcon Micro | 4.63 | 4.53 | not available |
| G. Raw PHP, no framework | 4.37 | 4.19 | 1.78 |
| C + OPcache preload | 4.51 | 4.39 | 2.14 |

Stock Trongate v2 (A) costs about 0.3 ms per request more than raw PHP (G) on FPM and 0.9 ms more on FrankenPHP; the stripped build (E) is closer still. Phalcon's compiled extension is no cheaper than Trongate on this workload. The preload rung's 2.14 ms against C's 2.40 ms on FrankenPHP is the largest single step in the table and still small. The rows are in `linux/results.jsonl` under their arm names (`a-ap`, `b-ng`, `c-lad-fp` and so on); [the run order](#the-run-order-and-the-commands) explains the names.

Top end, the flat-hold squeeze. A 1 to 2,000 ramp first capped every fast arm at 1,975 to 1,977 rps, which turned out to be k6 writing a JSON trace at about 2 ms of CPU per request, not the applications. The ceiling was then measured with k6 exporting only its summary and holding one flat rate for 45 seconds per run. A rung is clean when every request succeeds and at most 0.1 percent of iterations are dropped; each arm's break was bracketed down in 125 rps steps. Laravel PHP had already stopped at about 210 rps in the 1 to 2,000 ramp and was not run in the squeeze, so that figure is a ramp result, not a comparable hold.

| Application | Highest clean hold | Median | 95th |
| --- | --- | --- | --- |
| Raw PHP on nginx + FPM | 4,500 rps | 19.8 ms | 52.7 ms |
| Raw PHP on FrankenPHP | 3,750 rps | 4.6 ms | 25.2 ms |
| Laravel Rust | 3,750 rps | 2.0 ms | 23.7 ms |
| Raw PHP on Apache + FPM | 3,750 rps | 1.5 ms | 8.4 ms |
| Trongate v2 on nginx + FPM | 3,625 rps | 18.1 ms | 50.2 ms |
| Phalcon Micro on nginx + FPM | 3,625 rps | 7.0 ms | 38.4 ms |
| Trongate v2 on FrankenPHP | 3,250 rps | 13.3 ms | 33.1 ms |
| Trongate v2 on Apache + FPM | 3,125 rps | 1.8 ms | 10.1 ms |
| Phalcon Micro on Apache + FPM | 3,125 rps | 2.0 ms | 7.0 ms |
| Laravel Go | 3,000 rps | 2.6 ms | 72.5 ms |

![Highest clean 45 second hold per arm on the Linux box](charts/linux-peak.webp)

Three findings from the write-up:

- **The execution environment matters more than the framework.** The same Trongate code took 39.5 ms per request on Windows Apache with mod_php and 1.8 ms on Debian Apache with PHP-FPM. The machine, the operating system and the way Apache runs PHP all changed together, so that is an observed difference between two environments rather than proof that PHP-FPM alone accounts for it. It is the largest gap across either run.
- **Trongate adds little to raw PHP.** On FPM the whole stock framework costs about 0.3 ms per request above a raw PHP file (4.47 against 4.19 on nginx, 4.63 against 4.37 on Apache), and 0.9 ms on FrankenPHP (2.65 against 1.78). In this workload it runs about a fifth of the CPU that Laravel PHP does on the same FPM pool (4.5 against 23.2 ms).
- **Cheapest at 50 rps is not the most room at the top.** FrankenPHP had the lowest CPU cost per request for Trongate at 50 rps (2.65 ms), but nginx + FPM carried the highest sustained throughput (3,625 rps). The ordering is interesting rather than portable: the generator shares the four cores and this is one old laptop.

Files for the rerun:

- `rawPHP/index.php` and `phalcon/index.php`: the two no-Trongate arms, G and F (see [Setting up the raw PHP and Phalcon arms](#setting-up-the-raw-php-and-phalcon-arms)).
- `linux/host/`: every config file and batch script the rig used: Apache vhosts, the nginx config, Caddyfiles, FPM pools, php.ini extras, preload scripts, the batch scripts and the squeeze ladder.

- `linux/results.jsonl`: the Linux rows from `bench.py` (steady, capacity and ramp), including the clean re-runs after the FrankenPHP session-file collapse.
- `linux/squeeze.jsonl`: every rung of the flat-hold ladder (90 runs, clean and unclean).
- `bench/quick.js`, `bench/quick_lean.js`, `bench/squeeze.js`: the flat-rate squeeze workloads. `squeeze.js` is the lean client (status and timeout checks, no body parsing) used for the ladder, with 25 preallocated VUs.
- `bench/bench.py` now reads CPU and RSS from `/proc` on Linux, accepts a `capacity` profile (50 to 1,000 rps over ten minutes), a `|`-separated list of `--pids` specs, and defaults to `benchmark.js`.

A ladder rung, run from `bench/`:

```sh
k6 run -q --summary-export /tmp/summary.json \
  -e BASE_URL=http://127.0.0.1:8105 -e RATE=4500 -e DURATION=45 squeeze.js
```

Raw k6 JSON traces from the Linux runs were 1 to 5 GB each and are not committed; the analysed rows above, the summary-export ladders and the harness are.

## The Windows desktop run

The first run, on a day-to-day Windows desktop with other processes alive and the FrankenPHP arms in WSL2.

### Results

Steady load, 50 requests per second for five minutes, one application at a time.

![Median response time and CPU per request at 50 requests per second](charts/steady.png)

| Application | p50 | p95 | CPU per request | Peak RSS |
| --- | --- | --- | --- | --- |
| Laravel Rust | 6.3 ms | 11.3 ms | 2.1 ms | 22 MB |
| Trongate v2 on FrankenPHP, no sessions | 7.1 ms | 11.7 ms | 2.4 ms | 139 MB |
| Trongate v2 on FrankenPHP | 7.1 ms | 11.7 ms | 2.8 ms | 277 MB |
| Laravel Go | 8.8 ms | 17.1 ms | 3.5 ms | 28 MB |
| Laravel PHP on Octane / FrankenPHP | 18.5 ms | 28.3 ms | 14.4 ms | 299 MB |
| Trongate v2 on Apache, no sessions | 35.2 ms | 61.5 ms | 25.3 ms | 87 MB |
| Trongate v2 on Apache | 39.5 ms | 63.0 ms | 38.3 ms | 235 MB |
| Laravel PHP on mod_php | 96.6 ms | 208.4 ms | 84.0 ms | 268 MB |

Peak throughput, ramping offered load from 1 to 2,000 requests per second over 20 minutes, counting the fullest ten-second window with zero HTTP failures:

| Application | Peak sustained |
| --- | --- |
| Trongate v2 on FrankenPHP, no sessions | 1,334 rps |
| Laravel Rust | 1,227 rps |
| Laravel Go | 858 rps |
| Trongate v2 on FrankenPHP | 663 rps |
| Laravel PHP on Octane | 360 rps |
| Laravel PHP on mod_php | collapsed around 82 rps |

![Peak sustained throughput, best ten second window with zero failed requests](charts/peak.png)

A figure of 2,000 rps has been quoted for Trongate in earlier write-ups. It came from `bench/peak.js`, a separate 90 second flat test against the no-session build, where Trongate held the generator's ceiling without dropping a request. It is a real result, but it is not this ramp and not directly comparable with the rows above, so it is not in the table. The ramp is the test every other arm ran.

Sessions decide more than anything else at this end of the range. The same Trongate build with sessions on flattened at 663 and began refusing requests, because k6 never returns the session cookie and every request therefore created a session file. At 50 requests per second that cost 2.8 ms and went unnoticed. At 1,500 it was decisive.

CPU per request is the column worth reading. It removes queueing, so it compares how much work each application actually does rather than how long it waited behind someone else.

![Trongate v2 across two web servers, with sessions on and off](charts/sessions.png)

## Setting up the raw PHP and Phalcon arms

The two ends of the comparison are single files, kept whole here. Each hard-codes the database connection from the benchmark (`127.0.0.1:3306`, database `chirper_t2`, user `root`, empty password) and answers the same two routes, `/api/v1/chirps` and `/api/v1/chirps/{id}`.

- `rawPHP/index.php` is arm G, the whole API in plain PHP with no framework. Copy it into a document root and send unknown paths to it (`FallbackResource /index.php` on Apache; `try_files $uri $uri/ @app` with `rewrite ^ /index.php last;` on nginx). Nothing else is needed.
- `phalcon/index.php` is arm F, the same API as a Phalcon Micro app. It needs Phalcon 5.24.1 for PHP 8.6.

Phalcon 5.24.1 was built from the PECL source on Debian 13:

```sh
wget https://pecl.php.net/get/phalcon-5.24.1.tgz
tar xzf phalcon-5.24.1.tgz && cd phalcon-5.24.1
phpize8.6
./configure --with-php-config=/usr/bin/php-config8.6
make -j4
sudo mkdir -p /opt/phalcon && sudo cp modules/phalcon.so /opt/phalcon/
```

The extension was loaded by a separate FPM master rather than by the main pool, so the Trongate and Laravel arms never carried it. Copy the PHP 8.6 FPM ini, append one line to it, and start FPM with both the ini and its own pool file (`phalcon/fpm.conf.example`):

```sh
sudo cp /etc/php/8.6/fpm/php.ini /opt/phalcon/php.ini
sudo sh -c 'echo "extension=/opt/phalcon/phalcon.so" >> /opt/phalcon/php.ini'
sudo php-fpm8.6 --fpm-config /opt/phalcon/fpm.conf -c /opt/phalcon/php.ini
```

Then point a web server at that pool socket, keeping the same routing to `/index.php`: nginx `fastcgi_pass unix:/run/php/bench-phalcon.sock;`, Apache `SetHandler "proxy:unix:/run/php/bench-phalcon.sock|fcgi://localhost"`. Phalcon is a C extension and does not load under FrankenPHP, so it has no FrankenPHP row in either run.

## How the test works

The workload is Laravel's, not mine. This repository does not reinvent it.

- Source: [laravel/laravel-framework-benchmarking-2026](https://github.com/laravel/laravel-framework-benchmarking-2026)
- Two endpoints: `GET /api/v1/chirps?page=N` returns 50 chirps with their author, `GET /api/v1/chirps/{id}` returns one.
- Traffic mix: 50% latest feed, 20% next page, 10% previous page, 20% detail reads.
- Profiles: `steady` holds 50 rps for 5 minutes; `ramp` climbs from 1 to 2,000 rps over 20 minutes.
- Results are read in non-overlapping 10-second windows: for ramp, the fullest window with zero HTTP failures; for steady, the fullest window, with percentiles computed from that window's samples.

Four deviations from upstream, all deliberate and all in this repository's notes:

1. **k6 version.** Upstream ran k6 v2.3.0. These runs used k6 v1.4.0 on Windows. The metric format and the windowing rules are the same, but treat cross-machine comparisons with Laravel's published figures cautiously.
2. **VU pool.** Upstream allocates 200 VUs and caps at 1,500. Windows Apache cannot hold 200 idle keep-alive sockets without exhausting its worker threads, so steady runs used `PREALLOC_VUS=20 MAX_VUS=200`. The VU pool does not change the offered request rate, only how many connections stay open.
3. **PHP version.** Laravel's published runs used PHP 8.5 on their Cloud runtime. These runs used PHP 8.6.0 everywhere: the phpup stack on Windows and the FrankenPHP build on Debian.
4. **Generator location.** Upstream runs k6 on a separate Linux instance in the same region. Here the generator ran on the same Windows box, and the FrankenPHP arms sat behind a WSL2 network boundary.

None of that affects the comparison that matters most: Trongate against Laravel on the same web server, same database, same machine, same load.

The Linux rerun kept the same rules. Its deviations: k6 ran natively on the same box (no WSL2); the steady, capacity and ramp runs used `benchmark.js` with its default VU pool (200 preallocated, 1,500 max) and a JSON trace; and the top end used the flat-hold squeeze (`squeeze.js`, 25 preallocated VUs, no trace) instead of a ramp. The full rig is in [The Linux rerun: the box, the services and the run order](#the-linux-rerun-the-box-the-services-and-the-run-order).

## Repository layout

```
database/schema.sql        tables only, matching what the Laravel apps create
database/seed.sql          10 authors, 200 chirps, deterministic
trongate/modules/chirps/   the Trongate v2 module (controller and model)
trongate/config/           the routes and an example database config
rawPHP/index.php           arm G: the whole API as one PHP file, no framework
phalcon/index.php          arm F: the same API on Phalcon 5.24.1 Micro
phalcon/fpm.conf.example   the separate FPM pool that loads the Phalcon extension
bench/benchmark.js         k6 workload, derived from Laravel's with changes marked
bench/peak.js              flat 2,000 rps for 90 seconds; the separate ceiling test
bench/bench.py             runner and analyser: samples CPU/RSS, applies the window rules
bench/README.md            how the harness works and how to read the results file
bench/results.jsonl        the Windows runs, good and bad, with field notes in bench/README.md
bench/quick.js             flat-rate squeeze workload (earlier client, still parses bodies)
bench/quick_lean.js        flat-rate squeeze workload, status and timeout checks only
bench/squeeze.js           the squeeze workload used for the Linux ladder (same as quick_lean)
linux/results.jsonl        the Linux runs from bench.py: steady, capacity and ramp
linux/squeeze.jsonl        every rung of the Linux flat-hold ladder, clean and unclean
linux/host/                the Linux rig's configs, preload scripts and batch scripts
charts/                    the figures above, light and dark
AGENTS.md                  short orientation for an AI assistant working in this repo
```

## Prerequisites

- **A PHP stack.** On Windows the easiest route is [phpup](https://phpup.org), which installs Apache, PHP, MariaDB and phpMyAdmin natively in one command. The Linux rerun used phpup's Linux stack on Debian 13: PHP 8.6.0 (deb.sury.org), MariaDB 13.1.2 (deb.mariadb.org), Apache 2.4.72 with PHP-FPM in place of mod_php, and phpMyAdmin; nginx 1.26.3 came from Debian. Every run here used PHP 8.6.0.
- **Composer** for the Laravel PHP arm.
- **k6** v1.4 or newer.
- **Rust** (stable) for the Laravel Rust arm.
- **Go 1.27+** for the Laravel Go arm.
- **[FrankenPHP](https://frankenphp.dev) 1.14.1** static binary (bundles the same PHP 8.6.0, so the PHP arms all ran the identical PHP build). On Windows it ran inside WSL2 with Debian; on Linux it ran natively. See [The Linux rerun: the box, the services and the run order](#the-linux-rerun-the-box-the-services-and-the-run-order) for the exact rig.
- **For the Linux rerun:** Debian 13, `php8.6-dev` (for `phpize`), `lm-sensors`, the Rust 1.99.1 and Go 1.27 toolchains the Laravel arms were built with, and k6 v1.4.0.

## 1. The database

Every arm gets its own database so they can be seeded and migrated independently. Create one empty database per arm:

```sql
CREATE DATABASE chirper_rust  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE chirper_go    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE chirper_php   CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE chirper_t2    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Then create the tables and load the shared seed. The Trongate arm has no migrations, so it needs both files:

```sh
mysql -u root chirper_t2 < database/schema.sql
mysql -u root chirper_t2 < database/seed.sql
```

The two Laravel arms ship their own migrations. Run those for their tables and then load only the seed, because `schema.sql` drops and recreates the two benchmark tables:

```sh
php artisan migrate --force
mysql -u root chirper_php < database/seed.sql
```

`seed.sql` deletes and reinserts, so it is safe to run twice. Verify the counts before benchmarking:

```sql
SELECT COUNT(*) FROM authors;   -- 10
SELECT COUNT(*) FROM chirps;    -- 200
```

### Why the SQL is not inside the module

Trongate's Import Wizard scans `modules/<module>/*.sql` and, in dev mode only, redirects any request to that module to a prompt that runs whatever it finds. That is the right home for a module you distribute on its own. It is the wrong home here, for three reasons.

1. The dataset is shared by five applications. Only one of them is Trongate, so the files belong where every reader will find them.
2. The wizard fires on requests, not on install. A fresh clone served in dev mode would redirect `/api/v1/chirps` to the wizard until the files were imported, and a benchmark run against it would record the wizard's HTML instead of JSON.
3. The wizard deletes each file after importing it, so a committed copy would immediately show as deleted in your working tree.

If you do want the one-click flow, copy both files into `modules/chirps/` and open the module in dev mode. They are written to pass its safety check, which scans the whole file for a list of destructive keywords, comments included: there are none, and both files are safe to run more than once.

Both Laravel apps ship their own migrations and seeders. Running those instead is fine and produces the same 10/200 dataset, but the Trongate arm needs `schema.sql` and `seed.sql` because the framework does not generate migrations.

## 2. Laravel Rust

The application lives in the benchmarking repository, not in the framework repository.

```sh
git clone https://github.com/laravel/laravel-framework-benchmarking-2026.git
cd laravel-framework-benchmarking-2026/laravel-rust

cp .env.example .env
# APP_ENV=production
# APP_DEBUG=false
# APP_KEY=base64:...        generate with: printf 'base64:%s\n' "$(openssl rand -base64 32)"
# DATABASE_URL=mysql://root@127.0.0.1:3306/chirper_rust
# DB_MAX_CONNECTIONS=20

cargo build --release --locked
cargo run --release -- migrate --force
cargo run --release -- serve
```

It listens on port 8000 by default. The first release build takes several minutes and pulls roughly 300 crates; later builds are incremental.

## 3. Laravel Go

```sh
cd laravel-framework-benchmarking-2026/laravel-go

go build -mod=readonly -trimpath -ldflags="-s -w" -o app .

./app migrate --force

# the framework reads these from the environment
export DATABASE_URL=mysql://root@127.0.0.1:3306/chirper_go
export APP_ENV=production
export PORT=8001
./app
```

On Windows use `set` rather than `export` and run `app.exe`. The binary reads `DATABASE_URL`, `PORT`, `APP_KEY`, `APP_ENV` and `DB_MAX_CONNECTIONS` from the environment.

## 4. Laravel PHP on Octane and FrankenPHP

This is the arm Laravel actually publishes. It needs the `frankenphp` binary on `PATH`.

```sh
cd laravel-framework-benchmarking-2026/laravel-php

composer install --no-dev --prefer-dist --optimize-autoloader --no-interaction
cp .env.example .env
php artisan key:generate

# in .env
# APP_ENV=production
# APP_DEBUG=false
# APP_URL=http://localhost:8002
# DB_CONNECTION=mysql
# DB_DATABASE=chirper_php
# DB_USERNAME=root
# DB_PASSWORD=
# OCTANE_SERVER=frankenphp
# OCTANE_WORKERS=4

php artisan migrate --force
php artisan config:cache
php artisan route:cache
php artisan octane:start --server=frankenphp --host=0.0.0.0 --port=8002 --workers=4
```

Laravel's API routes do not use the session middleware, so this arm never opens a PHP session. That asymmetry matters when reading the Trongate numbers, which do.

## 5. Laravel PHP on Apache with mod_php

Same application, no Octane. This row exists so the two frameworks can be compared on one web server.

Copy the application under your Apache document root, point `APP_URL` at it, and hit the public directory:

```
http://localhost/laravel-php/public/api/v1/chirps
```

Laravel ships `public/.htaccess`, so no rewrite work is needed beyond making sure `mod_rewrite` and `AllowOverride All` are on. Keep `config:cache` and `route:cache` in place, as above; an uncached Laravel boot costs far more per request and would not be a fair comparison.

## 6. Trongate v2 on Apache

Install Trongate v2 the way you normally would (the setup wizard, or a fresh download), then:

1. Copy `trongate/modules/chirps/` into your application's `modules/` directory.
2. Merge the two routes into `config/custom_routing.php`:

```php
$routes = [
    'api/v1/chirps' => 'chirps/index',
    'api/v1/chirps/(:num)' => 'chirps/show/$1'
];
define('CUSTOM_ROUTES', $routes);
```

3. Point `config/database.php` at `chirper_t2` (see `trongate/config/database.php.example`).
4. Set `BASE_URL` in `config/config.php` to the address you serve it from, trailing slash included.

Then:

```sh
curl -s http://localhost/t2-chirps/api/v1/chirps | head -c 200
curl -s http://localhost/t2-chirps/api/v1/chirps/1 | head -c 200
```

The module is deliberately small: a controller of about 60 lines and a model of about 70. It runs one count query and one joined page query per feed request, so there is no N+1 and no query builder between you and the SQL.

## 7. Trongate v2 on FrankenPHP

FrankenPHP serves the same application with no rewrite rules and no Apache. Put a `Caddyfile` beside the app:

```
:8101 {
    root * /path/to/t2-chirps/public
    php_server
}
```

Set `BASE_URL` in `config/config.php` to `http://localhost:8101/`, then:

```sh
frankenphp run --config Caddyfile
```

`php_server` handles the front-controller rewrite, so `/api/v1/chirps` reaches `public/index.php` without an `.htaccess`. This is the configuration that took Trongate from 39.5 ms to 7.1 ms without a line of application code changing.

### About the session setting

`engine/ignition.php` calls `session_start()` on every request. To measure what that costs, the benchmark ran a second copy of the application with the call guarded:

```php
// public/index.php, before ignition is required
define('TG_NO_SESSION', true);
```

```php
// engine/ignition.php
if (!defined('TG_NO_SESSION')) { session_start(); }
```

That is a measurement hack, not a recommendation. Editing framework files is not how you should run a real application, and any endpoint that uses CSRF tokens, flash data or logins needs the session. It is here so the numbers can be reproduced, nothing more.

## 8. Trongate v2 on nginx with PHP-FPM

The same application as section 6, served by nginx and a static PHP-FPM pool. This is the setup that carried the highest sustained throughput in the Linux rerun (3,625 rps for Trongate, 4,500 for raw PHP).

Prepare the application as in section 6, then add a server block:

```nginx
server {
    listen 8200;
    root /path/to/t2-chirps/public;
    index index.php;

    location / { try_files $uri $uri/ @app; }
    location @app { rewrite ^ /index.php last; }

    location ~ \.php$ {
        include /etc/nginx/fastcgi_params;
        fastcgi_param HTTP_HOST $http_host;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/bench-on.sock;
        fastcgi_keep_conn on;
    }
}
```

The surrounding `http` block in the rerun used `worker_processes 4`, `worker_connections 2048`, `sendfile on`, `keepalive_timeout 5`, `access_log off` and `server_tokens off`.

The explicit `fastcgi_param HTTP_HOST $http_host;` line matters here. Debian's stock `fastcgi_params` sets `HTTP_HOST` to `$host`, which drops the port, and the raw PHP and Phalcon apps build their pagination links from `$_SERVER['HTTP_HOST']`. Including `fastcgi_params` first and then overriding `HTTP_HOST` keeps the port in those links.

The pool behind `fastcgi_pass` (in `/etc/php/8.6/fpm/pool.d/bench.conf`) is static with sixteen workers, OPcache on and timestamp checks off:

```ini
[bench-on]
user = www-data
group = www-data
listen = /run/php/bench-on.sock
listen.owner = www-data
listen.group = www-data
listen.mode = 0660
listen.backlog = 1024
pm = static
pm.max_children = 16
pm.max_requests = 0
clear_env = yes
php_admin_value[opcache.validate_timestamps] = 0
php_admin_value[opcache.jit] = disable
php_admin_value[zend.assertions] = -1
php_admin_value[expose_php] = Off
```

The main FPM ini was PHP 8.6's stock file with OPcache enabled (`opcache.enable=1`, `opcache.memory_consumption=256`, `opcache.interned_strings_buffer=16`, `opcache.max_accelerated_files=20000`). Reload `php8.6-fpm` after adding the pool, set `BASE_URL` in `config/config.php` to `http://127.0.0.1:8200/` (trailing slash included) and check:

```sh
curl -s http://127.0.0.1:8200/api/v1/chirps | head -c 200
```

## The Linux rerun: the box, the services and the run order

This section is what the Debian 13 rerun actually used, in enough detail to build it again or rebuild it with an AI assistant. The files are in `linux/host/`; paths inside them assume the rig's working directory, `/home/simon/bench`. Change the paths and ports if you rebuild elsewhere.

### Base system and packages

- Debian 13 (trixie), kernel 6.12.122. A wiped laptop with nothing else running on it.
- Intel i7-3740QM, four cores and eight threads, 2.7 GHz base and 3.7 GHz max; 32 GB of RAM; 63 GB SSD.
- CPU governor pinned to `performance` for the whole run. Swap was on (an 8 GB swapfile and 16 GB zram) and saw no real use.
- phpup's Linux stack wrote `/etc/apt/sources.list.d/phpup-php.list` (deb.sury.org, trixie) and `phpup-mariadb.list` (deb.mariadb.org 13.1), which is where PHP 8.6.0, MariaDB 13.1.2, Apache 2.4.72 and phpMyAdmin 5.2.3 came from. nginx 1.26.3 came from Debian 13 itself.
- FrankenPHP 1.14.1 (static binary; PHP 8.6.0 and Caddy 2.11.9 inside) at `/home/simon/bench/bin/frankenphp`; k6 v1.4.0 at `/usr/local/bin/k6`.
- Rust 1.99.1 (via rustup) and Go 1.27 for the two compiled Laravel arms; `php8.6-dev` for `phpize`; `lm-sensors` for the package temperature. `linux/host/run/laravel_setup.sh` shows the toolchain installs and builds.
- MariaDB was stock: InnoDB buffer pool at the default 128 MB, `max_connections` 151, no tuning. The four databases are created as in [1. The database](#1-the-database). `root` has an empty password and only a `localhost` account; the applications' `root@127.0.0.1` connections match it through MariaDB's host resolution.

### The arms and their ports

| Arm | Build | Apache + FPM | nginx + FPM | FrankenPHP |
| --- | --- | --- | --- | --- |
| A | Trongate v2, sessions on | 8080, pool `bench-on` | 8200, pool `bench-on` | 8101 |
| B | `session_start()` removed | 8081, pool `bench-off` | 8210, pool `bench-off` | 8102 |
| C | `STATELESS_ROUTES` = `['chirps']` | 8082, pool `bench-off` | 8202, pool `bench-off` | 8103 |
| D | `STATELESS_ROUTES` = `[]` | 8083, pool `bench-on` | 8211, pool `bench-on` | 8104 |
| E | stripped to essentials | 8084, pool `bench-off` | 8204, pool `bench-off` | 8105 |
| F | Phalcon Micro | 8086, pool `bench-phalcon` | 8206, pool `bench-phalcon` | none |
| G | raw PHP | 8085, pool `bench-off` | 8205, pool `bench-off` | 8106 |
| C + preload | C with `opcache.preload` | 8090, pool `bench-ladder` | 8220, pool `ladng` | 8110 |

Each arm has its own directory (`/home/simon/bench/a-ap`, `a-ng`, `a-fp`, `c-lad-ng` ...) holding a full application tree, and its `config/config.php` has `BASE_URL` set to that arm's own `http://127.0.0.1:<port>/`.

Laravel ran on its own ports: Rust on 8000 (`./target/release/chirper-laravel-rust serve --host 0.0.0.0 --port 8000`), Go on 8001 (`PORT=8001 ./app`), Laravel PHP on Octane/FrankenPHP on 8002 (`php artisan octane:start --server=frankenphp --host=0.0.0.0 --port=8002 --workers=4`), and the same Laravel PHP application served by Apache on 8087 and nginx on 8207 through the `bench-on` pool. Those last two are the Linux counterpart of section 5, with PHP-FPM in place of mod_php.

### How the Trongate builds differ

A is the module in this repo, unchanged. B removes the `session_start()` line from `engine/ignition.php`. C puts a guarded policy at that point:

```php
$sessions_off = defined('STATELESS_ROUTES') && is_array(STATELESS_ROUTES) ? STATELESS_ROUTES : [];
$session_module = strtolower(explode('?', SEGMENTS[1] ?? DEFAULT_MODULE)[0]);
$session_route = $session_module . '/' . strtolower(explode('?', SEGMENTS[2] ?? DEFAULT_METHOD)[0]);
$is_asset = strpos(ASSUMED_URL, '/vendor/') !== false || strpos(ASSUMED_URL, MODULE_ASSETS_TRIGGER) !== false;
$is_off = $is_asset || in_array($session_module, $sessions_off, true) || in_array($session_route, $sessions_off, true);
if ($is_off === false) {
    session_start();
}
```

with `define('STATELESS_ROUTES', ['chirps']);` in `config/config.php`. D is that code with the route list left empty. E is C with `engine/ignition.php` trimmed further: the `flashdata_helper.php`, `form_helper.php` and `string_helper.php` requires and the interceptor block are removed. C + preload also sets `opcache.preload` to a file that calls `opcache_compile_file()` on `engine/*.php`, `engine/tg_helpers/*.php` and `modules/chirps/*.php` (`linux/host/preload/`).

### PHP-FPM

The main FPM ini is PHP 8.6's stock file with the lines in `linux/host/php/php-extras.ini` appended: OPcache on with `validate_timestamps=0`, JIT off, assertions off, `expose_php=Off`, and `session.save_path=/dev/shm/bench-sessions`.

`linux/host/php/fpm-bench.conf` defines pools `bench-on` and `bench-off`: both static with 16 children, `pm.max_requests = 0`, `clear_env = yes`, `listen.backlog = 1024`, and per-pool `php_admin_value` lines repeating the OPcache, assertion and session settings. The Phalcon pool is a separate FPM master with its own pool file and its own copy of the ini that adds `extension=/home/simon/bench/phalcon/phalcon.so`. The preload ladder uses two more masters with their own pool files and ini copies that add `opcache.preload` and `opcache.preload_user=www-data`.

Because `validate_timestamps=0`, a code change needs an FPM restart: `sudo systemctl restart php8.6-fpm` for the main pools, and kill plus re-run the extra masters (`php-fpm8.6 --fpm-config <conf> -c <ini>`) for Phalcon and the ladder.

### nginx, Apache and FrankenPHP

- **nginx** is started with `nginx -c /home/simon/bench/nginx/nginx.conf`; `linux/host/nginx/nginx.conf` is the complete file, one server block per arm, plus the two Laravel PHP blocks (8207 nginx, and 8220 for the preload arm). Section 8 shows the server block for a Trongate arm.
- **Apache** runs the nine bench vhosts in `linux/host/apache/bench.conf` (symlinked into `sites-enabled`), with `mod_proxy_fcgi` handling PHP: `KeepAlive On`, `MaxKeepAliveRequests 0`, `KeepAliveTimeout 5`, `CustomLog /dev/null`, and each vhost's `DocumentRoot` set to the arm's `public` directory with `FallbackResource /index.php` and `SetHandler "proxy:unix:/run/php/<pool>.sock|fcgi://localhost"`.
- **FrankenPHP** has one Caddyfile per arm in `linux/host/caddy/`, each `admin off`, `auto_https off`, `frankenphp { num_threads 16 }` and `php_server` on the arm's document root. Start them with `PHPRC=/home/simon/bench/php/frankenphp.ini XDG_DATA_HOME=/home/simon/bench/frankenphp-data frankenphp run --config Caddyfile-<port>`; `linux/host/php/frankenphp.ini` is the PHPRC file (OPcache as above plus `memory_limit=128M`, `session.gc_probability=0`, `session.gc_maxlifetime=14400`). The preload instance (8110) uses `frankenphp-ladder.ini`, which adds `opcache.preload`.
- **Sessions** from every PHP arm go to `/dev/shm/bench-sessions`, and each run starts by deleting `sess_*` files in there so one arm's sessions never leak into the next.

### The night FrankenPHP fell over

Worth keeping because it is the kind of thing that makes a rig lie. On the first pass, two FrankenPHP capacity cells and one ramp collapsed: the stock sessions build dropped to a few dozen requests per second with over half a million failed requests. It looked like a framework ceiling. The batch scripts cleared sessions with `rm -f /dev/shm/bench-sessions/sess_*`, which silently does nothing once the directory holds enough files ("Argument list too long"), so millions of session files accumulated in `/dev/shm`. Debian's PHP-FPM ships `session.gc_probability=0` and leaves cleaning to a cron job, but FrankenPHP's embedded PHP keeps the production default of 1 in 100, so every hundredth session start walked millions of files while it held its worker. One sequential request to the collapsed arm took 19.5 seconds; through another instance the same request never passed 16 ms.

Emptying the directory, setting `session.gc_probability=0` in the FrankenPHP ini and switching the cleanup to `find /dev/shm/bench-sessions -maxdepth 1 -type f -delete` fixed all three cells. The collapsed rows are still in `linux/results.jsonl`; the clean re-runs sit beside them, tagged `-capclean` and `-rampclean` (`redo_runs.sh`), and the tables use the re-runs.

### The run order and the commands

Every run went through a shell script in `linux/host/run/`, which loops over the arms and appends one JSON line per run. Each invokes `bench.py` as the unprivileged user, because the sampler reads `/proc`:

```sh
sudo -u simon -H env K6=/usr/local/bin/k6 python3 bench.py --name a-ng \
  --base http://127.0.0.1:8200 --profile steady --script benchmark.js \
  --pids "name:nginx|cmdline:pool bench-on"
```

The `--pids` selectors are what the sampler and the capacity and squeeze tooling use: `name:apache2|cmdline:pool bench-on` sums every Apache process plus the FPM pool's children whose command line names the pool; FrankenPHP instances are matched by `cmdline:Caddyfile-8101`. Some batches run in the background and drop a `*.done` file when finished; `matrix_runs.sh` waits for `preload-ladder.done` and `ramp_after_capacity.sh` waits for `capacity.done`. The batches, in the order they ran (real time; the laptop's clock ran 11 hours ahead until `systemd-timesyncd` was installed and fixed it just before the Laravel builds, so timestamps inside logs written earlier read 11 hours ahead):

1. `preload_runs.sh`: steady on C and C + preload across the three servers (3 preload cells).
2. `matrix_runs.sh`: steady, 50 rps for five minutes, 20 cells (A to G on each server that supports them). It waits for `preload-ladder.done`.
3. `ladder_rerun.sh`: re-ran the three preload cells after the nginx ladder pool was renamed `ladng` (the `cmdline:pool bench-ladder` selector had been matching that pool's children too) and rebuilt the tail of `results.jsonl`.
4. `capacity_runs.sh`: the `capacity` profile, 50 to 1,000 rps over ten minutes, on the 20 cells and the three preload cells. `analyse_cap.py` reads a trace and prints the per-window shape behind the "knee" numbers in the write-up.
5. `ramp_after_capacity.sh`: the 1 to 2,000 ramp for A on the three servers; it waits for `capacity.done`.
6. `redo_runs.sh`: the clean capacity re-runs for `a-fp` and `d-fp` and the clean ramp for `a-fp` (see above), after the session directory was emptied.
7. `laravel_setup.sh`, then `laravel_runs.sh`: build, migrate and seed the Laravel arms, then steady and the 1 to 2,000 ramp on each of the five. `laravel_apache_steady2.sh` is a steady re-run of `laravel-php-apache`.
8. `ladder3.py`: the squeeze ladder that produced `linux/squeeze.jsonl`, run in more than one invocation (it resumes). `squeeze3.sh` is an earlier, superseded partial pass with `ladder2.py`; its rows were the validation run for the ladder and are not in `linux/squeeze.jsonl`.

Every batch samples the package temperature every 15 seconds (`sensors | grep "Package id 0"`), written to `logs/*-temps.txt`. The flat-hold ladder also records the maximum temperature per rung.

### The squeeze ladder, precisely

`squeeze.js` holds one offered rate for 45 seconds with `constant-arrival-rate`, `preAllocatedVUs` 25 and `maxVUs` 4000, no JSON trace, and leaves the measurement to k6's `--summary-export`. For each arm, `ladder3.py` walks rungs up from 1,500 until one is not clean, then bisects the gap down in steps of 125 rps. A rung is clean when `http_req_failed`, counted as passes of the check, is zero and `dropped_iterations` is at most `max(2, int(0.001 * rate * secs))`. It appends one JSON line per rung and skips rungs already present, so it can be resumed after an interruption. Its defaults are `--rungs 1500,2000,2500,3000,3500,4000,4500`, `--secs 45`, `--refine 125`, output `logs/squeeze2-results.jsonl` (copied to `linux/squeeze.jsonl`). The arms it covers are the ten listed in `ARMS` at the top of the file.

The first lean pass (`quick.js`, 600 preallocated VUs) put every Apache arm at about 2% failures at five seconds, because Apache closes idle keep-alive connections after `KeepAliveTimeout 5` and the idle preallocated VUs were sitting on those sockets. `squeeze.js` with 25 preallocated VUs removed the failures; those Apache rungs were re-run and are the ones in the table.

## 9. Running a benchmark

Start the arm you want to measure, then run one profile at a time. Never run two arms at once: they will compete for the machine and the numbers become meaningless.

```sh
# steady: 50 rps for 5 minutes
python bench/bench.py --name laravel-rust --base http://localhost:8000 --profile steady --pids name:chirper-laravel-rust.exe

# ramp: 1 to 2,000 rps over 20 minutes
python bench/bench.py --name laravel-rust --base http://localhost:8000 --profile ramp --pids name:chirper-laravel-rust.exe
```

`--base` is the origin (optionally with a path prefix) and must not end in a slash. The script appends `/api/v1/chirps` itself.

To reproduce the exact runs in `results.jsonl`, lower the VU pool, which is what these numbers used:

```sh
python bench/bench.py --name ... --base ... --profile steady --pids ... --tag "-pool20"
```

with `PREALLOC_VUS=20` and `MAX_VUS=200` exported. For a like-for-like comparison against Laravel's published figures, leave the defaults alone.

If k6 is not on `PATH`, set `K6` to the executable:

```sh
K6=/path/to/k6 python bench/bench.py ...
```

Each run writes one JSON object to `bench/results.jsonl` and prints the same object. It also leaves the raw k6 trace in the working directory unless you pass `--prune`.

### What the numbers mean

- `rps` is the measured throughput of the selected window, not the offered rate.
- `p50`, `p95`, `p99` are computed from that same window.
- `cpu_mean_pct` is the mean CPU of the sampled processes as a percentage of one core. Divide by `rps` for CPU milliseconds per request, which is the column the results table uses.
- `rss_max_mb` is the peak working set of the sampled processes. For a FrankenPHP process this includes shared memory, so it overstates private memory.
- `cpu_mean_pct` can come out slightly negative on a saturated machine. That is a sampler artefact when a process sample times out, not a negative measurement.

## 10. Honest limits

- **One machine (Windows run).** Everything ran on a shared Windows desktop with other processes alive. A dedicated Linux box would move every row.
- **Different generators (Windows run).** The FrankenPHP arms ran in WSL2 behind a virtual network, while the Windows arms did not. That penalises Trongate on FrankenPHP, not the reverse.
- **Two k6 versions.** Upstream used k6 v2.3.0; these runs used v1.4.0.
- **Apache is the floor, not PHP.** The mod_php numbers measure Windows Apache's thread-per-connection model as much as they measure PHP. Apache ran out of worker threads during the ramp and returned errors, which is why that row shows a collapse rather than a peak.
- **Sessions are worst case.** The load generator does not return the session cookie, so every request during the Apache session-on runs created a new session file. A real browser reuses one session. The session cost measured here is an upper bound.
- **The Laravel PHP on mod_php row is mine, not Laravel's.** They publish Octane. Running their code on mod_php is the only way to compare the two frameworks on one web server, and it is labelled that way throughout.

The Linux rerun has its own limits:

- **One laptop.** The generator shared the same four cores with the application and took a third to half of the machine at the top rung. The squeeze shows where this laptop runs out, not where each arm does.
- **The squeeze is bracketed, not exact.** Each ceiling was narrowed in 125 rps steps from 45 second runs with zero failed requests and at most 0.1 percent dropped iterations.
- **Heat.** Package temperature reached 103 C against a 105 C limit during the Laravel PHP ramp cells (ten of 476 samples at or above 100 C); those rows were measured while the CPU throttled.
- **Keep-alive in the client.** An early squeeze pass with 600 preallocated VUs made all three Apache arms time out about 2 percent of requests at five seconds, because most VUs sat idle on sockets Apache had closed (KeepAliveTimeout 5). The Apache rungs were re-run with a pool of 25.
- **A remote generator did not help.** Moving k6 to another machine on the same LAN gave a 8.7 ms median at 200 rps and about one percent packet retransmits, and topped out lower, so the squeeze stayed on the box.

## Licence and credits

MIT, see `LICENSE`.

- The benchmark design, the k6 workload and the Laravel applications belong to Laravel and are used under their MIT licence: [laravel/laravel-framework-benchmarking-2026](https://github.com/laravel/laravel-framework-benchmarking-2026).
- Laravel Rust: [laravel/rust](https://github.com/laravel/rust). Laravel Go: [laravel/go](https://github.com/laravel/go).
- Trongate: [trongateframework.com](https://trongateframework.com), with the module in this repository written by Simon Field.
- The harness, the analysis and the numbers were produced with [phpup](https://phpup.org) on Windows, and with phpup's Linux stack plus FrankenPHP on Debian 13.
