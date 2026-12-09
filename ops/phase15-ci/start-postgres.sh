#!/usr/bin/env bash
# Runner-only disposable cluster. Never connects to or drops a supplied database.
set -euo pipefail
[[ ${CI:-} == true && ${RUNNER_TEMP:-} == /home/runner/* ]] || { echo 'Requires GitHub-hosted CI runner' >&2; exit 1; }
[[ $(id -u) != 0 ]] || { echo 'Refusing root database process' >&2; exit 1; }
# Distribution-managed or pre-existing servers are never valid acceptance targets.
if pgrep -x postgres >/dev/null; then
  echo 'Unexpected PostgreSQL process; refusing to start isolated tests' >&2
  exit 1
fi
PG_BIN=/usr/lib/postgresql/16/bin
for tool in initdb pg_ctl createdb pg_dump pg_restore psql pg_isready; do
  [[ -x "$PG_BIN/$tool" ]] || { echo "Missing PostgreSQL 16 $tool" >&2; exit 1; }
done
root=$(mktemp -d /tmp/fixnear-phase15-XXXXXXXX)
chmod 700 "$root"
printf '%s\n' "$root" > "$RUNNER_TEMP/fixnear-phase15-root"
"$PG_BIN/initdb" -D "$root/data" -A trust --no-instructions > "$RUNNER_TEMP/fixnear-initdb.log"
# Trust is restricted to the owner-only Unix-socket directory; TCP is disabled.
printf "\nlisten_addresses = ''\nunix_socket_directories = '%s'\nunix_socket_permissions = 0700\nfsync = on\n" "$root" >> "$root/data/postgresql.conf"
"$PG_BIN/pg_ctl" -D "$root/data" -l "$RUNNER_TEMP/fixnear-postgres.log" -w start
"$PG_BIN/createdb" -h "$root" -U "$(id -un)" fixnear_test_phase15
[[ $(stat -c %a "$root") == 700 && -S "$root/.s.PGSQL.5432" ]] || { echo 'Socket is not isolated' >&2; exit 1; }
[[ $("$PG_BIN/psql" -h "$root" -U "$(id -un)" -d fixnear_test_phase15 -Atqc 'SHOW listen_addresses') == '' ]] || { echo 'PostgreSQL TCP unexpectedly enabled' >&2; exit 1; }
if ss -ltn '( sport = :5432 )' | grep -q LISTEN; then
  echo 'Unexpected PostgreSQL TCP listener' >&2
  exit 1
fi
# Check the only running postmaster belongs to this runner-owned cluster.
expected=$(head -n 1 "$root/data/postmaster.pid")
[[ $(pgrep -x postgres | grep -v -E "^${expected}$" | while read -r pid; do
  [[ $(ps -o ppid= -p "$pid" | tr -d ' ') == "$expected" ]] || echo "$pid"
done | wc -l) -eq 0 ]] || { echo 'Unmanaged PostgreSQL process detected' >&2; exit 1; }
url="postgresql+psycopg://$(id -un)@/fixnear_test_phase15?host=$root"
{
  printf 'FIXNEAR_TEST_POSTGRES_URL=%s\n' "$url"
  printf 'FIXNEAR_TEST_PG_BIN=%s\n' "$PG_BIN"
  printf 'DATABASE_URL=%s\n' "$url"
  printf 'ALEMBIC_DATABASE_URL=%s\n' "$url"
} >> "$GITHUB_ENV"
"$PG_BIN/pg_isready" -h "$root" -U "$(id -un)" -d fixnear_test_phase15
printf 'Disposable PostgreSQL 16 ready on a private /tmp Unix socket; TCP disabled.\n'
