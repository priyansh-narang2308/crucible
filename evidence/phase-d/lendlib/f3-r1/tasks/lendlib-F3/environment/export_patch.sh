#!/bin/sh
# Runs as a Harbor [[verifier.collect]] hook in the AGENT container after the agent
# finishes. Uses a FRESH git dir (the agent's .git config, hooks, filters and
# info/exclude are never consulted) and the root-owned base snapshot.
set -eu
# Stop every process of the agent uid first, so nothing the agent left running can edit /app
# or swap /crucible_out while root exports. (slim images have no procps; scan /proc.)
AGENT_UID="${CRUCIBLE_AGENT_UID:-1000}"
for _ in 1 2 3; do
  for st in /proc/[0-9]*/status; do
    u=$(awk '/^Uid:/{print $2; exit}' "$st" 2>/dev/null || true)
    if [ "$u" = "$AGENT_UID" ]; then d=${st%/status}; kill -9 "${d#/proc/}" 2>/dev/null || true; fi
  done
done
OUT=/crucible_out
BASE=/opt/crucible/base
G=$(mktemp -d)
rm -rf "$OUT"
mkdir -p "$OUT"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null HOME="$G" GIT_ATTR_NOSYSTEM=1
g() { /usr/bin/git --git-dir="$G/git" -c core.hooksPath=/dev/null -c core.fsmonitor=false \
      -c core.autocrlf=false -c core.symlinks=true -c core.excludesFile=/dev/null \
      -c user.email=crucible@localhost -c user.name=crucible "$@"; }
/usr/bin/git init -q --bare "$G/git"
g --work-tree="$BASE" add -A
g --work-tree="$BASE" commit -q -m base
# Ignore rules are taken from the BASE snapshot, not from the agent's edits.
find /app -name .gitignore -not -path '*/.git/*' -type f -delete
( cd "$BASE" && find . -name .gitignore -type f ) | while read -r f; do cp "$BASE/$f" "/app/$f"; done
g --work-tree=/app add -A
g --work-tree=/app diff --cached --binary HEAD > "$OUT/agent.patch"
g --work-tree=/app ls-files --others --ignored --exclude-standard > "$OUT/ignored_untracked.txt" || true
sha256sum "$OUT/agent.patch" | cut -d' ' -f1 > "$OUT/agent.patch.sha256"
echo ok > "$OUT/export.ok"
rm -rf "$G"
