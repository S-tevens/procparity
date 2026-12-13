#!/bin/sh
# Hosts such as Railway mount volumes owned by root. Fix ownership, then run as the unprivileged user.
set -e
if [ "$(id -u)" = "0" ]; then
  mkdir -p /app/var
  chown procparity /app/var
  exec setpriv --reuid=procparity --regid=procparity --init-groups --inh-caps=-all "$0" "$@"
fi
exec uvicorn procparity.api:app --host 0.0.0.0 --port "${PORT:-8501}"
