#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
: "${PAPER_DATA_TOKEN:?missing read-only token}"
: "${GITHUB_WORKSPACE:?missing workspace}"
: "${GITHUB_OUTPUT:?missing output}"
stage="$(mktemp -d /tmp/006-candidate-source.XXXXXXXX)"
cleanup(){ local rc=$?; trap - EXIT INT TERM; if [[ "$stage" == /tmp/006-candidate-source.* && -d "$stage" ]]; then chmod -R u+w "$stage" 2>/dev/null || :; rm -rf -- "$stage"; fi; exit "$rc"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export STAGE="$stage"
python3 - "$GITHUB_WORKSPACE/.github/plan006-candidate-consumer/manifest.json" <<'PY'
import base64,hashlib,json,os,pathlib,re,urllib.request,urllib.parse
manifest=json.loads(pathlib.Path(__import__('sys').argv[1]).read_text())
assert manifest['repository']=='scrubsleft/multipla-paper-data'
assert manifest['commit']=='74742d8ff48cd018a4d3fe8425349659c6d3a888'
files=manifest['files'];assert len(files)==8
assert all(re.fullmatch(r'integrations/[a-z0-9._/-]+\.mjs',p) and '..' not in p.split('/') and re.fullmatch('[a-f0-9]{40}',sha) for p,sha in files.items())
root=pathlib.Path(os.environ['STAGE']);token=os.environ['PAPER_DATA_TOKEN']
def fetch(url):
 req=urllib.request.Request(url,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
 with urllib.request.urlopen(req,timeout=25) as response:return json.load(response)
repo=manifest['repository'];commit=manifest['commit']
assert fetch(f'https://api.github.com/repos/{repo}/commits/{commit}')['sha']==commit
for path,sha in files.items():
 payload=fetch(f'https://api.github.com/repos/{repo}/contents/{urllib.parse.quote(path,safe="/")}?ref={commit}')
 assert payload['type']=='file' and payload['sha']==sha and payload['encoding']=='base64'
 b=base64.b64decode(''.join(payload['content'].split()),validate=True)
 assert len(b)<=400000 and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha
 target=root/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b);target.chmod(0o444)
(root/'verified-manifest.json').write_text(json.dumps(manifest));(root/'verified-manifest.json').chmod(0o444)
for d in sorted((p for p in root.rglob('*') if p.is_dir()),key=lambda p:len(p.parts),reverse=True):d.chmod(0o555)
root.chmod(0o555)
print('PASS: candidate commit and eight Git blobs verified; content and token not logged')
PY
echo "stage=$stage" >> "$GITHUB_OUTPUT"
trap - EXIT INT TERM