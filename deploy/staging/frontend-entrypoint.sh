#!/bin/sh
set -eu
# Fail closed before serving. Valid shape is NOT provider connectivity evidence.
node production-config.mjs
exec "$@"
