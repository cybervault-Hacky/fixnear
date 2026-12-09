#!/usr/bin/env bash
# Also handles a failed initdb/start: marker is written before initialization.
set -euo pipefail
[[ ${CI:-} == true && ${RUNNER_TEMP:-} == /home/runner/* ]] || exit 1
marker="$RUNNER_TEMP/fixnear-phase15-root"
[[ -f "$marker" ]] || exit 0
root=$(cat "$marker")
[[ $root =~ ^/tmp/fixnear-phase15-[A-Za-z0-9]{8}$ && -d $root && ! -L $root && $(stat -c %a "$root") == 700 && $(stat -c %u "$root") == $(id -u) ]] || {
  echo 'Unsafe cluster path; manual inspection required' >&2; exit 1;
}
if [[ -d $root/data ]] && /usr/lib/postgresql/16/bin/pg_ctl -D "$root/data" status >/dev/null 2>&1; then
  /usr/lib/postgresql/16/bin/pg_ctl -D "$root/data" -m immediate -w stop
fi
rm -rf -- "$root"
rm -f -- "$marker" "$RUNNER_TEMP/fixnear-initdb.log" "$RUNNER_TEMP/fixnear-postgres.log"
echo 'Disposable cluster stopped and removed (including partial initialization).'
