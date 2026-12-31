#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${PAPER_DATA_TOKEN:?missing protected read-only token}"
: "${GITHUB_WORKSPACE:?missing workspace}"
stage="$(mktemp -d /tmp/006-source.XXXXXXXX)"
chmod 700 "$stage"
cleanup_stage() {
  local rc=$?
  trap - EXIT ERR INT TERM
  if [[ -n "${stage:-}" && "$stage" == /tmp/006-source.* && -d "$stage" ]]; then
    chmod -R u+w -- "$stage" 2>/dev/null || true
    rm -rf -- "$stage" || true
  fi
  exit "$rc"
}
trap cleanup_stage EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
[[ -n "${GITHUB_OUTPUT:-}" ]] || { echo "MISSING_OUTPUT" >&2; exit 64; }
export STAGE="$stage"
python3 - "$GITHUB_WORKSPACE/.github/plan006/manifest.json" "$stage" <<'PY'
import base64,hashlib,json,os,sys,urllib.request,urllib.parse
from pathlib import Path
manifest=json.loads(Path(sys.argv[1]).read_text())
assert manifest["repository"]=="scrubsleft/multipla-paper-data"
commit=manifest["commit"]
assert len(commit)==40 and all(c in '0123456789abcdef' for c in commit)
root=Path(sys.argv[2])
token=os.environ["PAPER_DATA_TOKEN"]
def request(url):
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.urlopen(req,timeout=25) as response:
        return response.read()
meta=json.loads(request(f"https://api.github.com/repos/{manifest['repository']}/commits/{commit}"))
assert meta["sha"]==commit, "COMMIT_MISMATCH"
assert len(manifest["files"])==8, "MANIFEST_SCOPE_MISMATCH"
assert set(manifest['files'])==set(json.loads(Path(sys.argv[1]).read_text())['files'])
for path,expected in manifest["files"].items():
    assert len(expected)==40 and all(c in "0123456789abcdef" for c in expected)
    assert path.startswith("integrations/") and path.endswith(".mjs") and ".." not in path.split("/")
    url=f"https://api.github.com/repos/{manifest['repository']}/contents/{urllib.parse.quote(path,safe='/')}?ref={commit}"
    payload=json.loads(request(url))
    assert payload.get('type')=='file' and payload.get('sha')==expected and payload.get('encoding')=='base64', 'SOURCE_METADATA_MISMATCH'
    data=base64.b64decode(''.join(payload['content'].split()),validate=True)
    actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    assert actual==expected, "BLOB_MISMATCH"
    assert len(data)<250000, "SOURCE_SIZE_LIMIT"
    target=root/path
    target.parent.mkdir(parents=True,exist_ok=True)
    target.parent.chmod(0o755)
    target.write_bytes(data)
    target.chmod(0o444)
(root/"verified-manifest.json").write_text(json.dumps({"commit":commit,"files":manifest["files"]}))
(root/"verified-manifest.json").chmod(0o444)
for d in sorted((x for x in root.rglob("*") if x.is_dir()),key=lambda x:len(x.parts),reverse=True): d.chmod(0o555)
root.chmod(0o555)
for item in root.rglob('*'):
    assert (item.stat().st_mode & 0o222)==0, 'STAGING_WRITABLE'
print("PASS: pinned commit and eight Git blobs verified; source content not logged")
PY
echo "stage=$stage" >> "$GITHUB_OUTPUT"
trap - EXIT INT TERM
