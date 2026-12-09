#!/usr/bin/env bash
# Never stop or remove a cluster unless this job's recorded directory and PID match.
set -euo pipefail
if [[ ${PHASE15_ISOLATION_TEST:-} == 1 && ${CI:-} != true && ${RUNNER_TEMP:-} == /tmp/* && ${PHASE15_TEST_PG_BIN:-} == /tmp/* ]]; then
  PG_BIN=$PHASE15_TEST_PG_BIN
else
  [[ ${CI:-} == true && ${RUNNER_TEMP:-} == /home/runner/* && $(id -u) != 0 ]] || exit 1
  PG_BIN=/usr/lib/postgresql/16/bin
fi
marker="$RUNNER_TEMP/fixnear-phase15-root"
[[ -f $marker ]] || exit 0
root=$(cat "$marker")
[[ $root =~ ^/tmp/fixnear-phase15-[A-Za-z0-9]{8}$ && -d $root && ! -L $root && $(stat -c %a "$root") == 700 && $(stat -c %u "$root") == $(id -u) ]] || {
  echo 'Unsafe cluster directory; refusing cleanup' >&2; exit 1;
}
[[ -d $root/data && ! -L $root/data && -f $root/data.identity && ! -L $root/data.identity && $(stat -c %u "$root/data") == $(id -u) && $(stat -c '%d:%i' "$root/data") == "$(cat "$root/data.identity")" ]] || {
  echo 'Data directory identity changed; refusing cleanup' >&2; exit 1;
}
if [[ -f $root/data/postmaster.pid ]] && "$PG_BIN/pg_ctl" -D "$root/data" status >/dev/null 2>&1; then
  pid=$(head -n 1 "$root/data/postmaster.pid")
  [[ -f $root/postmaster.identity && $pid == "$(cat "$root/postmaster.identity")" && $pid =~ ^[0-9]+$ && $(ps -o args= -p "$pid") == *"-D $root/data"* ]] || {
    echo 'Running postmaster identity changed; refusing to stop it' >&2; exit 1;
  }
  "$PG_BIN/pg_ctl" -D "$root/data" -m immediate -w stop
elif [[ -f $root/data/postmaster.pid ]]; then
  pid=$(head -n 1 "$root/data/postmaster.pid")
  if [[ $pid =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
    echo 'Unverified live postmaster; refusing cleanup' >&2; exit 1
  fi
fi
# Recheck ownership and inode immediately before deletion, including partial initdb.
[[ $(stat -c '%d:%i' "$root/data") == "$(cat "$root/data.identity")" && $(stat -c %u "$root/data") == $(id -u) ]] || exit 1
rm -rf -- "$root"
rm -f -- "$marker" "$RUNNER_TEMP/fixnear-initdb.log" "$RUNNER_TEMP/fixnear-postgres.log"
echo 'Removed only the recorded job-owned PostgreSQL cluster.'
