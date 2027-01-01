#!/usr/bin/env bash
# Vanessa installs her own committed code, then wakes up later to check it.
#   self_deploy.sh             check, install, ask for a restart, plan the check;
#                              only her texts changed: install and push, no restart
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

only_texts() {
    # The plugin reads these two again by itself, see brain/prefrontal/identity.py. The other
    # prompts go with the code that reads their answers. An installed version nobody
    # has confirmed yet still needs its own restart and check.
    local old changed
    old=$(awk '{print $NF}' "$live/VERSION" 2>/dev/null) || return 1
    git merge-base --is-ancestor "$old" origin/main 2>/dev/null || return 1
    changed=$(git diff --name-only "$old" HEAD -- hermes_plugin) || return 1
    [ -n "$changed" ] || return 1
    ! grep -qvxE 'hermes_plugin/brain/prefrontal/(chat|persona)\.md' <<<"$changed"
}

install_texts() {
    # File by file: a turn may be reading them right now. Not plugin.yaml, Hermes
    # may load the plugin again when it changes.
    local file
    rm -rf "$keep/prev" && cp -a "$live" "$keep/prev"
    for file in brain/prefrontal/chat.md brain/prefrontal/persona.md VERSION; do
        mv -f "$keep/new/$file" "$live/$file"
    done
    rm -rf "$keep/new"
}

plan_check() {
    local prompt
    prompt=$(sed -e "s|{version}|$1|g" -e "s|{repo}|$repo|g" -e "s|{home}|$home|g" \
        "$repo/docs/self-deploy-check.md")
    hermes cron create --name "vanessa-deploy-check-$commit" --repeat 1 \
        --no-wrap-response --deliver local 5m "$prompt" >/dev/null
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

# 5.<commits>: the 5 is in plugin.yaml, the rest counts itself.
commit=$(git rev-parse --short HEAD)
major=$(sed -n 's/^version: "\([0-9]*\)\..*/\1/p' hermes_plugin/plugin.yaml)
version="$major.$(git rev-list --count HEAD) $commit"
rm -rf "$keep/new" && mkdir -p "$keep/new"
git archive --format=tar HEAD:hermes_plugin | tar -x -C "$keep/new"
echo "$version" > "$keep/new/VERSION"
sed -i "s/^version: .*/version: \"${version% *}\"/" "$keep/new/plugin.yaml"
if only_texts; then
    install_texts
    git push --quiet origin HEAD:main
    say "installed $version, pushed; only texts, no restart"
    exit
fi
rm -rf "$keep/prev" && mv "$live" "$keep/prev" && mv "$keep/new" "$live"
plan_check "$version"
restart
say "installed $version; restart when idle, check in 5 minutes"
