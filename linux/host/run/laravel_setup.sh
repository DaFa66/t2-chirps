#!/bin/bash
set -u
LOG=/home/simon/bench/logs/laravel-setup.log
DONE=/home/simon/bench/logs/laravel-setup.done
B=/home/simon/bench/laravel-framework-benchmarking-2026
SEED=/home/simon/bench/t2-chirps-repo/database/seed.sql
export PATH="$HOME/.cargo/bin:$HOME/opt/go/bin:$PATH"
: > "$LOG"; rm -f "$DONE"
log() { echo "$(date +%H:%M:%S) $*" >> "$LOG"; }

log "=== toolchains ==="
if [ ! -x "$HOME/.cargo/bin/cargo" ]; then
  curl -fsSL https://sh.rustup.rs -o /tmp/rustup-init.sh
  sh /tmp/rustup-init.sh -y --default-toolchain 1.99.1 --profile minimal --component rustfmt --component clippy >> "$LOG" 2>&1
fi
log "rust: $(rustc --version 2>&1) / $(cargo --version 2>&1)"

if [ ! -x "$HOME/opt/go/bin/go" ]; then
  mkdir -p "$HOME/opt" /home/simon/bench/dl
  J=$(curl -fsS 'https://go.dev/dl/?mode=json')
  F=$(printf '%s' "$J" | python3 -c "import sys,json;d=json.load(sys.stdin);v=next(r for r in d if r['version'].startswith('go1.27'));print(next(f['filename'] for f in v['files'] if f['filename'].endswith('linux-amd64.tar.gz')))")
  log "go file: $F"
  curl -fsSL -o "/home/simon/bench/dl/$F" "https://go.dev/dl/$F"
  tar -C "$HOME/opt" -xzf "/home/simon/bench/dl/$F"
fi
log "go: $(go version 2>&1)"

log "=== databases ==="
mysql -u root -e "CREATE DATABASE IF NOT EXISTS chirper_rust CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; CREATE DATABASE IF NOT EXISTS chirper_go CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; CREATE DATABASE IF NOT EXISTS chirper_php CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" >> "$LOG" 2>&1

log "=== laravel-php ==="
cd "$B/laravel-php" || exit 1
composer install --no-dev --prefer-dist --optimize-autoloader --no-interaction >> "$LOG" 2>&1
[ -f .env ] || cp .env.example .env
python3 - <<'EOF' >> "$LOG" 2>&1
import re, pathlib
p = pathlib.Path('.env'); s = p.read_text()
def setv(k, v):
    global s
    if re.search(rf'^{k}=.*$', s, flags=re.M): s = re.sub(rf'^{k}=.*$', f'{k}={v}', s, flags=re.M)
    else: s += f'\n{k}={v}\n'
for k, v in dict(APP_ENV='production', APP_DEBUG='false', APP_URL='http://localhost:8002',
                 DB_CONNECTION='mysql', DB_HOST='127.0.0.1', DB_PORT='3306', DB_DATABASE='chirper_php',
                 DB_USERNAME='root', DB_PASSWORD='', OCTANE_SERVER='frankenphp', OCTANE_WORKERS='4').items():
    setv(k, v)
p.write_text(s); print('php env written')
EOF
php artisan key:generate --force >> "$LOG" 2>&1
php artisan migrate --force >> "$LOG" 2>&1
mysql -u root chirper_php < "$SEED" >> "$LOG" 2>&1
php artisan config:cache >> "$LOG" 2>&1
php artisan route:cache >> "$LOG" 2>&1
log "php rows: $(mysql -N -u root -e 'select count(*) from chirper_php.chirps; select count(*) from chirper_php.authors;' 2>&1 | tr '\n' ' ')"

log "=== laravel-rust ==="
cd "$B/laravel-rust" || exit 1
[ -f .env ] || cp .env.example .env
python3 - <<'EOF' >> "$LOG" 2>&1
import re, pathlib
p = pathlib.Path('.env'); s = p.read_text()
def setv(k, v):
    global s
    if re.search(rf'^{k}=.*$', s, flags=re.M): s = re.sub(rf'^{k}=.*$', f'{k}={v}', s, flags=re.M)
    else: s += f'{k}={v}\n'
for k, v in dict(APP_ENV='production', APP_DEBUG='false', DATABASE_URL='mysql://root@127.0.0.1:3306/chirper_rust', DB_MAX_CONNECTIONS='20').items():
    setv(k, v)
p.write_text(s); print('rust env written')
EOF
cargo build --release --locked >> "$LOG" 2>&1
[ -x target/release/chirper-laravel-rust ] && target/release/chirper-laravel-rust migrate --force >> "$LOG" 2>&1
mysql -u root chirper_rust < "$SEED" >> "$LOG" 2>&1
log "rust rows: $(mysql -N -u root -e 'select count(*) from chirper_rust.chirps; select count(*) from chirper_rust.authors;' 2>&1 | tr '\n' ' ')"

log "=== laravel-go ==="
cd "$B/laravel-go" || exit 1
go build -mod=readonly -trimpath -ldflags="-s -w" -o app . >> "$LOG" 2>&1
export DATABASE_URL="mysql://root@127.0.0.1:3306/chirper_go" APP_ENV=production PORT=8001 DB_MAX_CONNECTIONS=20 PORT=8001
export APP_KEY="base64:$(openssl rand -base64 32)"
./app migrate --force >> "$LOG" 2>&1
mysql -u root chirper_go < "$SEED" >> "$LOG" 2>&1
log "go rows: $(mysql -N -u root -e 'select count(*) from chirper_go.chirps; select count(*) from chirper_go.authors;' 2>&1 | tr '\n' ' ')"

log "=== done ==="
date +%H:%M:%S > "$DONE"
