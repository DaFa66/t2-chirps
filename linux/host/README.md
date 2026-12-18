# Host files from the Linux rerun

The actual configuration and run scripts from the Debian 13 rig, kept for reference. They
assume the rig's layout under `/home/simon/bench`: one directory per arm (`a-ap` ... `g-ng`,
`c-lad-*`, `laravel-framework-benchmarking-2026`), plus `bin/`, `caddy/`, `nginx/`, `php/`,
`phalcon/`, `ladder/` and `logs/`. Adjust the paths and ports for a rebuild; the root
README's "The Linux rerun: the box, the services and the run order" section explains
what each file is for.

- `apache/bench.conf`: the nine bench vhosts (symlinked into /etc/apache2/sites-enabled).
- `nginx/nginx.conf`: the full nginx config, started with `nginx -c ...`.
- `caddy/`: one Caddyfile per FrankenPHP arm.
- `php/`: FPM pools, FrankenPHP ini files, and the lines appended to PHP's own ini.
- `preload/`: the OPcache preload scripts for the C + preload arm.
- `run/`: the batch scripts, the squeeze ladder (`ladder3.py`) and the capacity window
  analyser (`analyse_cap.py`).
