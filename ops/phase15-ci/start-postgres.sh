#!/usr/bin/env bash
# Start ONLY a new runner-owned cluster; existing distribution clusters are irrelevant.
set -euo pipefail
# Non-CI test injection is restricted to private /tmp paths. CI always uses
# the pinned PostgreSQL binaries and a GitHub-runner-owned marker.
if [[ ${PHASE15_ISOLATION_TEST:-} == 1 && ${CI:-} != true && ${RUNNER_TEMP:-} == /tmp/* && ${PHASE15_TEST_PG_BIN:-} == /tmp/* ]]; then
  PG_BIN=$PHASE15_TEST_PG_BIN
else
  [[ ${CI:-} == true && ${RUNNER_TEMP:-} == /home/runner/* && $(id -u) != 0 ]] || {
    echo 'Requires an unprivileged GitHub runner' >&2; exit 1;
  }
  PG_BIN=/usr/lib/postgresql/16/bin
fi
for tool in initdb pg_ctl createdb pg_dump pg_restore psql pg_isready; do
  [[ -x $PG_BIN/$tool ]] || { echo "Missing PostgreSQL 16 $tool" >&2; exit 1; }
done
marker="$RUNNER_TEMP/fixnear-phase15-root"
[[ ! -e $marker ]] || { echo 'This job already has a cluster marker' >&2; exit 1; }
root=$(mktemp -d /tmp/fixnear-phase15-XXXXXXXX)
chmod 700 "$root"
printf '%s\n' "$root" > "$marker"
mkdir "$root/data"
# Record the directory identity before initdb; partial initialization is safe to clean.
stat -c '%d:%i' "$root/data" > "$root/data.identity"
"$PG_BIN/initdb" -D "$root/data" -A trust --no-instructions > "$RUNNER_TEMP/fixnear-initdb.log"
chmod 600 "$root/data.identity"
# Trust is limited to an owner-only Unix socket; no TCP listener is opened.
printf "\nlisten_addresses = ''\nunix_socket_directories = '%s'\nunix_socket_permissions = 0700\nfsync = on\n" "$root" >> "$root/data/postgresql.conf"
"$PG_BIN/pg_ctl" -D "$root/data" -l "$RUNNER_TEMP/fixnear-postgres.log" -w start
[[ -S $root/.s.PGSQL.5432 && $(stat -c %a "$root") == 700 ]] || {
  echo 'Isolated socket not created in private directory' >&2; exit 1;
}
pid=$(head -n 1 "$root/data/postmaster.pid")
[[ $pid =~ ^[0-9]+$ && $(ps -o args= -p "$pid") == *"-D $root/data"* ]] || {
  echo 'Postmaster identity mismatch' >&2; exit 1;
}
printf '%s\n' "$pid" > "$root/postmaster.identity"
chmod 600 "$root/postmaster.identity"
# Query via the new socket, not libpq's default host or the pre-existing cluster.
directory=$("$PG_BIN/psql" -X -h "$root" -p 5432 -U "$(id -un)" -d postgres -Atqc 'SHOW data_directory')
network=$("$PG_BIN/psql" -X -h "$root" -p 5432 -U "$(id -un)" -d postgres -Atqc 'SHOW listen_addresses')
sockets=$("$PG_BIN/psql" -X -h "$root" -p 5432 -U "$(id -un)" -d postgres -Atqc 'SHOW unix_socket_directories')
[[ $directory == "$root/data" && -z $network && $sockets == "$root" ]] || {
  echo 'Connected PostgreSQL server is not this private socket-only cluster' >&2; exit 1;
}
"$PG_BIN/createdb" -h "$root" -p 5432 -U "$(id -un)" fixnear_test_phase15
url="postgresql+psycopg://$(id -un)@/fixnear_test_phase15?host=$root&port=5432"
{
  printf 'FIXNEAR_TEST_POSTGRES_URL=%s\n' "$url"
  printf 'FIXNEAR_TEST_PG_BIN=%s\n' "$PG_BIN"
  printf 'DATABASE_URL=%s\n' "$url"
  printf 'ALEMBIC_DATABASE_URL=%s\n' "$url"
} >> "$GITHUB_ENV"
"$PG_BIN/pg_isready" -h "$root" -p 5432 -U "$(id -un)" -d fixnear_test_phase15
printf 'Job-owned PostgreSQL 16 ready; socket and data directory verified.\n'
