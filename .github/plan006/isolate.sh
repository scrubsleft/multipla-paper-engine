#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${STAGE:?missing stage}"
[[ "$STAGE" == /tmp/006-source.* && -f "$STAGE/verified-manifest.json" ]] || exit 60
HARNESS="${GITHUB_WORKSPACE:?missing workspace}/.github/plan006"
[[ -f "$HARNESS/probe.mjs" ]] || { echo 'HOLD: PROBE_MISSING' >&2; exit 61; }
for cmd in bwrap node setpriv timeout sudo unshare ip; do command -v "$cmd" >/dev/null || { echo 'HOLD: ISOLATION_DEPENDENCY_UNAVAILABLE' >&2; exit 70; }; done
[[ -x /usr/bin/bwrap && -x /usr/bin/ip ]] || { echo 'HOLD: PINNED_SYSTEM_TOOLS_UNAVAILABLE' >&2; exit 71; }
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ "$NODE_BIN" = /* && -f "$NODE_BIN" && -x "$NODE_BIN" ]] || { echo 'HOLD: NODE_UNRESOLVED' >&2; exit 72; }
exec sudo -n env -i PATH=/usr/bin:/bin STAGE="$STAGE" HARNESS="$HARNESS" NODE_BIN="$NODE_BIN" \
  timeout 120s unshare --net -- bash -euo pipefail -c '
    ip link set lo up
    exec /usr/bin/setpriv --no-new-privs /usr/bin/bwrap \
      --unshare-all --share-net --new-session --die-with-parent --cap-drop ALL \
      --uid 65534 --gid 65534 --clearenv \
      --ro-bind /usr /usr --ro-bind /lib /lib \
      --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin \
      --proc /proc --dev /dev --tmpfs /tmp \
      --ro-bind "$STAGE" /source \
      --ro-bind "$HARNESS" /harness \
      --ro-bind "$NODE_BIN" /preflight-node \
      --setenv PATH /usr/bin:/bin \
      --setenv HOME /tmp --setenv TMPDIR /tmp --setenv STAGE /source \
      --chdir /source \
      /preflight-node /harness/probe.mjs
  '
