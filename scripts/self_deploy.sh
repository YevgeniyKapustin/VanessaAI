#!/usr/bin/env bash
# Vanessa installs her own committed code: check, swap, restart, confirm or roll back.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
home=${HERMES_HOME:-$HOME/.hermes}
live=$home/plugins/vanessa
# Outside plugins/: Hermes would load every folder there as one more copy of her.
keep=$home/plugin-data/vanessa/deploy
log=$home/logs/self_deploy.log
ruff=${RUFF:-$(command -v ruff || echo "$home/tools/ruff/bin/ruff")}

finish() {
    sleep 5
    started=$(date '+%Y-%m-%d %H:%M:%S')
    export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
    hermes gateway restart
    for _ in $(seq 36); do
        sleep 5
        if awk -v t="$started" '$1" "$2 >= t' "$home/logs/agent.log" \
            | grep -q "hermes_plugins.vanessa.heart: loaded $1"; then
            echo "loaded $1, pushing"
            git -C "$repo" push origin HEAD:main
            return
        fi
    done
    echo "version $1 did not load, rolling back"
    rm -rf "$keep/bad" && mv "$live" "$keep/bad" && mv "$keep/prev" "$live"
    hermes gateway restart
}

if [ "${1:-}" = --finish ]; then
    finish "$2"
    exit
fi

cd "$repo"
if [ -n "$(git status --porcelain)" ]; then
    echo "commit or drop your changes first" >&2
    exit 1
fi
git pull --rebase --quiet origin main
bash scripts/check_python_file_length.sh
"$ruff" check .
python3 -m compileall -q hermes_plugin

version=$(git rev-parse --short HEAD)
rm -rf "$keep/new" && mkdir -p "$keep/new"
git archive --format=tar HEAD:hermes_plugin | tar -x -C "$keep/new"
echo "$version" > "$keep/new/VERSION"
rm -rf "$keep/prev" && mv "$live" "$keep/prev" && mv "$keep/new" "$live"
echo "$(date '+%F %T') installed $version, restarting" | tee -a "$log"
setsid nohup bash "$0" --finish "$version" >>"$log" 2>&1 < /dev/null &
