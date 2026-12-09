#!/usr/bin/env bash
# Idempotent cleanup for normal failure and GitHub Actions if:always() fallback.
set -euo pipefail
[[ ${CI:-} == true && ${RUNNER_TEMP:-} == /home/runner/* ]] || exit 1
marker="$RUNNER_TEMP/fixnear-phase15-browser-root"
[[ -f "$marker" ]] || exit 0
root=$(cat "$marker")
[[ $root =~ ^/tmp/fixnear-phase15-tls-[A-Za-z0-9]{8}$ && -d $root && ! -L $root && $(stat -c %a "$root") == 700 && $(stat -c %u "$root") == $(id -u) ]] || {
  echo 'Unsafe browser resource path; manual inspection required' >&2; exit 1;
}
for name in gateway api next; do
  if [[ -f $root/$name.pid ]]; then
    pid=$(cat "$root/$name.pid")
    if [[ $pid =~ ^[0-9]+$ && $(ps -o pgid= -p "$pid" | tr -d ' ') == "$pid" ]]; then
      kill -TERM -- "-$pid" 2>/dev/null || true
    fi
  fi
done
certutil -D -d "sql:$HOME/.pki/nssdb" -n fixnear-phase15-local-ca 2>/dev/null || true
sudo rm -f /usr/local/share/ca-certificates/fixnear-phase15-ci.crt
sudo update-ca-certificates >/dev/null 2>&1 || true
rm -rf -- "$root"
rm -f -- "$marker"
echo 'Synthetic identity, TLS files and browser service processes cleaned up.'
