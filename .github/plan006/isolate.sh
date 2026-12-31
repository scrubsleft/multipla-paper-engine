#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${STAGE:?missing stage}"
[[ "$STAGE" == /tmp/006-source.* && -f "$STAGE/verified-manifest.json" ]] || exit 60
PROBE="${GITHUB_WORKSPACE:?missing workspace}/.github/plan006/probe.mjs"
[[ -f "$PROBE" && ! -L "$PROBE" ]] || { echo 'HOLD: PROBE_MISSING_OR_SYMLINK' >&2; exit 61; }
HARNESS="$(mktemp -d /tmp/006-harness.XXXXXXXX)"
cleanup_harness() {
  local rc=$?
  trap - EXIT INT TERM
  if [[ -n "${HARNESS:-}" && "$HARNESS" == /tmp/006-harness.* && -d "$HARNESS" ]]; then
    rm -rf -- "$HARNESS" || true
  fi
  exit "$rc"
}
trap cleanup_harness EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -- "$PROBE" "$HARNESS/probe.mjs"
cmp -s -- "$PROBE" "$HARNESS/probe.mjs" || { echo 'HOLD: HARNESS_BYTES_MISMATCH' >&2; exit 61; }
chmod 0444 "$HARNESS/probe.mjs"
chmod 0755 "$HARNESS"
[[ -r "$HARNESS/probe.mjs" && ! -L "$HARNESS/probe.mjs" ]] || exit 61

for cmd in bwrap node setpriv timeout sudo unshare ip; do command -v "$cmd" >/dev/null || { echo 'HOLD: ISOLATION_DEPENDENCY_UNAVAILABLE' >&2; exit 70; }; done
[[ -x /usr/bin/bwrap && -x /usr/bin/ip ]] || { echo 'HOLD: PINNED_SYSTEM_TOOLS_UNAVAILABLE' >&2; exit 71; }
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ "$NODE_BIN" = /* && -f "$NODE_BIN" && -x "$NODE_BIN" ]] || { echo 'HOLD: NODE_UNRESOLVED' >&2; exit 72; }
sudo -n env -i PATH=/usr/bin:/bin STAGE="$STAGE" HARNESS="$HARNESS" NODE_BIN="$NODE_BIN" \
  timeout 120s unshare --net -- bash -euo pipefail -c '
    ip link set lo up
    exec /usr/bin/setpriv --no-new-privs /usr/bin/bwrap \
      --unshare-all --share-net --new-session --die-with-parent --cap-drop ALL \
      --uid 65534 --gid 65534 --clearenv \
      --ro-bind /usr /usr --ro-bind /lib /lib \
      --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin \
      --proc /proc --dev /dev --tmpfs /tmp \
      --ro-bind "$STAGE" /source \
      --ro-bind "$HARNESS/probe.mjs" /harness/probe.mjs \
      --ro-bind "$NODE_BIN" /preflight-node \
      --setenv PATH /usr/bin:/bin \
      --setenv HOME /tmp --setenv TMPDIR /tmp --setenv STAGE /source \
      --chdir /source \
      /preflight-node /harness/probe.mjs
  '
