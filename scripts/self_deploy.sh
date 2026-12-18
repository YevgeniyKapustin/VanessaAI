#!/usr/bin/env bash
# Vanessa installs her own committed code, then wakes up later to check it.
#   self_deploy.sh             check, install, ask for a restart, plan the check
#   self_deploy.sh --confirm   the new version works: push the commit
#   self_deploy.sh --rollback  it does not: put the previous version back
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
home=${HERMES_HOME:-$HOME/.hermes}
live=$home/plugins/vanessa
# Outside plugins/: Hermes would load every folder there as one more copy of her.
keep=$home/plugin-data/vanessa/deploy
log=$home/logs/self_deploy.log
ruff=${RUFF:-$(command -v ruff || echo "$home/tools/ruff/bin/ruff")}
python=$(ls -d "$home"/tools/python-*/bin/python3 | tail -1)

say() {
    echo "$(date '+%F %T') $*" | tee -a "$log"
}

restart() {
    # Hermes restarts once every turn, this one too, has ended.
    "$python" -I "$repo/scripts/restart_when_idle.py" "$home/hermes-agent" "$home" >/dev/null
}

plan_check() {
    local prompt
    prompt=$(sed -e "s|{version}|$1|g" -e "s|{repo}|$repo|g" -e "s|{home}|$home|g" \
        "$repo/docs/self-deploy-check.md")
    hermes cron create --name "vanessa-deploy-check-$1" --repeat 1 \
        --no-wrap-response --deliver telegram 5m "$prompt" >/dev/null
}

case "${1:-}" in
--confirm)
    git -C "$repo" push --quiet origin HEAD:main
    say "confirmed $(git -C "$repo" rev-parse --short HEAD), pushed"
    exit
    ;;
--rollback)
    rm -rf "$keep/bad" && mv "$live" "$keep/bad" && mv "$keep/prev" "$live"
    restart
    say "rolled back to $(cat "$live/VERSION" 2>/dev/null || echo unknown), restart requested"
    exit
    ;;
esac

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
plan_check "$version"
restart
say "installed $version; restart when idle, check in 5 minutes"
