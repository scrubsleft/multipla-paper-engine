#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${STAGE:?missing stage}"
[[ "$STAGE" == /tmp/006-candidate-source.* && -f "$STAGE/verified-manifest.json" ]] || exit 60
BASE="${GITHUB_WORKSPACE:?missing workspace}/.github/plan006-candidate-consumer"
[[ -f "$BASE/probe.mjs" && -f "$BASE/manifest.json" && ! -L "$BASE/probe.mjs" && ! -L "$BASE/manifest.json" ]] || exit 61
HARNESS="$(mktemp -d /tmp/006-candidate-harness.XXXXXXXX)"
cleanup(){ local rc=$?; trap - EXIT INT TERM; [[ "$HARNESS" == /tmp/006-candidate-harness.* ]] && rm -rf -- "$HARNESS"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -- "$BASE/probe.mjs" "$BASE/manifest.json" "$HARNESS/"
chmod 0444 "$HARNESS"/*
# Allow uid 65534 to traverse the host bind source; files remain read-only.
chmod 0755 "$HARNESS"
[[ -d "$HARNESS" && -x "$HARNESS" && ! -L "$HARNESS" ]] || { echo "HOLD: HARNESS_TRAVERSAL" >&2; exit 61; }
for cmd in bwrap node setpriv timeout sudo unshare ip; do command -v "$cmd" >/dev/null || exit 70; done
[[ -x /usr/bin/bwrap && -x /usr/bin/ip ]] || exit 71
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ "$NODE_BIN" = /* && -x "$NODE_BIN" ]] || exit 72
NODE_VERSION="$("$NODE_BIN" -p "process.versions.node")"
IFS=. read -r NODE_MAJOR NODE_MINOR NODE_PATCH <<< "$NODE_VERSION"
[[ "$NODE_MAJOR" =~ ^[0-9]+$ && "$NODE_MINOR" =~ ^[0-9]+$ ]] || exit 73
(( NODE_MAJOR == 22 && NODE_MINOR >= 16 )) || { echo "HOLD: NODE_22_16_REQUIRED" >&2; exit 73; }
sudo -n env -i PATH=/usr/bin:/bin STAGE="$STAGE" HARNESS="$HARNESS" NODE_BIN="$NODE_BIN" \
 timeout 120s unshare --net -- bash -euo pipefail -c '
 ip link set lo up
 # Fail closed: verify both external routing families are unreachable.
 # Route lookup only; no provider contact.
 if ip -4 route get 198.51.100.1 >/dev/null 2>&1; then echo "HOLD: IPV4_EGRESS_ROUTE" >&2; exit 74; fi
 if ip -6 route get 2001:db8::1 >/dev/null 2>&1; then echo "HOLD: IPV6_EGRESS_ROUTE" >&2; exit 75; fi
 echo "PASS: kernel namespace denies external IPv4 and IPv6 routes"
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