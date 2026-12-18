#!/usr/bin/env bash
# Install this checkout's HEAD as the machine's `omni`, keeping live sessions
# when it can.
#
# Each release gets its own venv under $OMNI_RELEASES_DIR/<sha>, and
# ~/.local/bin/omni{,gent} are switched to it. Running processes keep the venv
# they started from, so an install never rewrites files under a live host
# daemon or runner.
#
# Restart mode, from the files changed since the installed commit:
#   none    only tests/docs changed: switch the links, restart nothing.
#   reload  only server code (omnigent/server, web) changed:
#           `omni server reload`; the host daemon and runners stay up.
#   full    anything else: wait until no session is mid-turn, then
#           `omni stop` + `omni start`. Live sessions end.
#
# Usage: dev/omni_local_deploy.sh [--dry-run] [--mode reload|full]
# Env:   OMNI_RELEASES_DIR  (default ~/.local/share/omnigent-releases)
#        OMNI_DEPLOY_WAIT_S max seconds to wait for idle sessions (default 1800)
set -euo pipefail

DRY_RUN=0
FORCE_MODE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --mode) FORCE_MODE="$2"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

REPO=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
ROOT=${OMNI_RELEASES_DIR:-$HOME/.local/share/omnigent-releases}
WAIT_MAX=${OMNI_DEPLOY_WAIT_S:-1800}
BIN=$HOME/.local/bin
uvr() { uvx --from 'uv>=0.13.4' uv "$@"; }
log() { echo "[deploy $(date +%T)] $*"; }

cd "$REPO"
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "working tree has uncommitted changes; commit first" >&2; exit 1
fi
SHA=$(git rev-parse --short=10 HEAD)
REL=$ROOT/$SHA

# Installed commit, from `omni --version`: "omnigent X (abcdef12, built ...)".
OLD_SHA=$(omni --version 2>/dev/null | sed -n 's/.*(\([0-9a-f]\{7,\}\),.*/\1/p' || true)
log "installed=${OLD_SHA:-unknown} target=$SHA"
if [ -n "$OLD_SHA" ] && [ "${SHA#"$OLD_SHA"}" != "$SHA" ]; then
  log "already installed"; exit 0
fi

# Restart mode. Unknown history is always a full restart.
MODE=full
if [ -n "$OLD_SHA" ] && git cat-file -e "$OLD_SHA^{commit}" 2>/dev/null; then
  MODE=none
  while IFS= read -r f; do
    case "$f" in
      tests/*|docs/*|design/*|designs/*|specs/*|feature-map/*|dev/*|*.md) ;;
      omnigent/server/*|web/*) [ "$MODE" = none ] && MODE=reload ;;
      *) MODE=full; break ;;
    esac
  done < <(git diff --name-only "$OLD_SHA" "$SHA")
fi
[ -n "$FORCE_MODE" ] && MODE=$FORCE_MODE
log "mode=$MODE"
if [ "$DRY_RUN" = 1 ]; then exit 0; fi

# Build and install into a fresh per-release venv.
if [ ! -x "$REL/venv/bin/omni" ]; then
  rm -rf "$REL"; mkdir -p "$REL/wheels"
  # The web UI build needs Node 22.13+; prefer an nvm Node 22 when present.
  for node_bin in "$HOME"/.nvm/versions/node/v22.*/bin; do
    [ -x "$node_bin/node" ] && export PATH="$node_bin:$PATH"
  done
  log "building wheels into $REL/wheels"
  for pkg in . sdks/python-client sdks/ui; do
    uvr build -q --wheel -o "$REL/wheels" "$pkg" >>"$REL/build.log" 2>&1 \
      || { echo "build of $pkg failed; see $REL/build.log" >&2; exit 1; }
  done
  uvr venv -q --python 3.12 "$REL/venv"
  uvr pip install -q --python "$REL/venv/bin/python" --find-links "$REL/wheels" \
    "$REL"/wheels/omnigent-[0-9]*.whl
fi
"$REL/venv/bin/omni" --version | grep -q "${SHA:0:8}" \
  || { echo "installed version does not match $SHA" >&2; exit 1; }

PREV_TARGET=$(readlink "$BIN/omni" || true)
switch_links() {  # $1 = directory holding omni and omnigent
  for name in omni omnigent; do
    ln -sfn "$1/$name" "$BIN/.$name.new" && mv -T "$BIN/.$name.new" "$BIN/$name"
  done
}
running_sessions() {  # prints a count, or "unknown"; asks the new build,
  # since an older `omni` does not report running_sessions.
  "$REL/venv/bin/omni" server status --json 2>/dev/null | python3 -c '
import json, sys
s = json.load(sys.stdin)
v = 0 if not s.get("running") else s.get("running_sessions")
print("unknown" if v is None else v)' 2>/dev/null || echo unknown
}

case "$MODE" in
  none)
    switch_links "$REL/venv/bin"
    ;;
  reload)
    switch_links "$REL/venv/bin"
    omni server reload
    ;;
  full)
    waited=0
    while :; do
      n=$(running_sessions)
      [ "$n" = 0 ] && break
      if [ "$waited" -ge "$WAIT_MAX" ]; then
        echo "sessions still running after ${WAIT_MAX}s ($n); nothing changed" >&2; exit 1
      fi
      log "waiting: running sessions=$n"; sleep 10; waited=$((waited + 10))
    done
    switch_links "$REL/venv/bin"
    omni stop || true
    if ! omni start; then
      log "start failed; restoring $PREV_TARGET"
      [ -n "$PREV_TARGET" ] && switch_links "$(dirname "$PREV_TARGET")"
      omni start || true
      exit 1
    fi
    ;;
  *) echo "unknown mode: $MODE" >&2; exit 2 ;;
esac

omni --version
omni server status || true

# Keep the current release, the one before it, and any release a live process
# still runs from; remove the rest.
PREV_REL=$(dirname "$(dirname "$(dirname "${PREV_TARGET:-/x/x/x}")")")
for d in "$ROOT"/*/; do
  d=${d%/}
  [ "$d" = "$REL" ] || [ "$d" = "$PREV_REL" ] && continue
  pgrep -f "$d/venv/" >/dev/null && continue
  log "removing old release $d"; rm -rf "$d"
done
log "done: $SHA"
