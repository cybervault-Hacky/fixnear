#!/bin/sh
set -eu
# Codes only. Never enable shell tracing or print environment variables.
python -m app.core.production
exec "$@"
