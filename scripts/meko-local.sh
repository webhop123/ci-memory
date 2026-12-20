#!/usr/bin/env bash
# Linux or WSL 2. Run with bash scripts/meko-local.sh [start|status|stop].
# The first start downloads Meko, including its local embedding and reranking models.
set -euo pipefail
umask 077

action=${1:-start}
case "$action" in
    start|status|stop) ;;
    *) echo "Usage: $0 [start|status|stop]" >&2; exit 2 ;;
esac

version=1.20261215.0
root="$HOME/ci-memory-tools"
meko="$root/meko-$version/bin/meko"
port=${CI_MEMORY_MEKO_PORT:-17990}
export HOME="$root/home" MEKO_HOME="$root/data"
export MEKO_WEB_ACCESS=local MEKO_AUTH=token MEKO_SECRETS=file
export MEKO_CALL_HOME=false MEKO_UPDATE_CHANNEL=off
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 GOMAXPROCS=2

if [[ "$action" != start ]]; then
    [[ -x "$meko" ]] || { echo "No Meko installation at $root" >&2; exit 1; }
    exec "$meko" "$action" --data-dir "$MEKO_HOME"
fi

mkdir -p "$HOME" "$MEKO_HOME"
if [[ ! -x "$meko" ]]; then
    case "$(uname -s)-$(uname -m)" in
        Linux-x86_64)
            arch=x64
            digest=fbc0fabc6de2c15aef7924df9595a8d022907346328f4a7d838c8152f9c02a84 ;;
        Linux-aarch64)
            arch=arm64
            digest=c37fc74779bfa3beb68f3af79c68b5bbc8edcef2243c29c85ffa02fa42253368 ;;
        *) echo "Run this script on Linux x64 or arm64, including WSL 2." >&2; exit 1 ;;
    esac
    asset="meko-$version-linux-$arch.tar.gz"
    archive=$(mktemp "$root/download.XXXXXXXX")
    trap 'rm -f -- "$archive"' EXIT
    curl -fsSL --retry 3 -o "$archive" \
        "https://github.com/yugabyte/meko/releases/download/meko-v$version/$asset"
    printf '%s  %s\n' "$digest" "$archive" | sha256sum --check -
    tar -xzf "$archive" -C "$root"
fi

# Meko selects the CLI from the name of the executable.
if [[ ! -e "$root/meko-cli" ]]; then
    ln -s "$meko" "$root/meko-cli"
fi
"$meko" start --data-dir "$MEKO_HOME" --port "$port"
for ((attempt=0; attempt<120; attempt++)); do
    if "$meko" status --data-dir "$MEKO_HOME" --verbose | grep -F 'Context engine: ready' >/dev/null; then
        printf 'Meko client token file: %s/client.token\n' "$MEKO_HOME"
        exit 0
    fi
    sleep 1
done
echo "Meko is still starting. Check $MEKO_HOME/logs/context-engine.log" >&2
exit 1
