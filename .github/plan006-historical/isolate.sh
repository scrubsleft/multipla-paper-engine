#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${STAGE:?missing stage}"
[[ "$STAGE" == /tmp/006-historical-source.* && -f "$STAGE/verified-manifest.json" ]] || exit 60
BASE="${GITHUB_WORKSPACE:?missing workspace}/.github/plan006-historical"
[[ -f "$BASE/probe.mjs" && -f "$BASE/manifest.json" && ! -L "$BASE/probe.mjs" && ! -L "$BASE/manifest.json" ]] || exit 61
HARNESS="$(mktemp -d /tmp/006-historical-harness.XXXXXXXX)"
cleanup(){ local rc=$?; trap - EXIT INT TERM; [[ "$HARNESS" == /tmp/006-historical-harness.* ]] && rm -rf -- "$HARNESS"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -- "$BASE/probe.mjs" "$BASE/manifest.json" "$HARNESS/"
chmod 0444 "$HARNESS"/*
for cmd in bwrap node setpriv timeout sudo unshare ip; do command -v "$cmd" >/dev/null || exit 70; done
[[ -x /usr/bin/bwrap && -x /usr/bin/ip ]] || exit 71
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ "$NODE_BIN" = /* && -x "$NODE_BIN" ]] || exit 72
sudo -n env -i PATH=/usr/bin:/bin STAGE="$STAGE" HARNESS="$HARNESS" NODE_BIN="$NODE_BIN" \
 timeout 120s unshare --net -- bash -euo pipefail -c '
 ip link set lo up
 exec /usr/bin/setpriv --no-new-privs /usr/bin/bwrap \
  --unshare-all --share-net --new-session --die-with-parent --cap-drop ALL \
  --uid 65534 --gid 65534 --clearenv \
  --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin \
  --proc /proc --dev /dev --tmpfs /tmp \
  --ro-bind "$STAGE" /source \
  --ro-bind "$HARNESS/probe.mjs" /harness/probe.mjs \
  --ro-bind "$HARNESS/manifest.json" /harness/manifest.json \
  --ro-bind "$NODE_BIN" /preflight-node \
  --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv TMPDIR /tmp \
  --chdir /source /preflight-node --permission --allow-fs-read=/source --allow-fs-read=/harness /harness/probe.mjs
 '