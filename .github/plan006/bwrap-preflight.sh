#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ulimit -c 0
for cmd in sudo unshare bwrap ip node timeout setpriv; do command -v "$cmd" >/dev/null || { echo "HOLD: prerequisite missing: $cmd"; exit 70; }; done
# No checkout, no repository secrets, no private source, no remote access.
# Parent establishes net namespace and loopback; bwrap creates user/mount/pid namespace.
# Runtime assertions are required: static review does NOT certify runner isolation.
# On GitHub hosted runners, /usr/bin/node can be a symlink into /opt/hostedtoolcache.
# Resolve its executable before entering the mount namespace; bind only that file.
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ -f "$NODE_BIN" && -x "$NODE_BIN" && "$NODE_BIN" = /* ]] || { echo "HOLD: unresolved Node executable"; exit 70; }
exec sudo -n env -i PATH=/usr/bin:/bin NODE_BIN="$NODE_BIN" timeout 90s unshare --net -- bash -euo pipefail -c '
 ip link set lo up
 # NoNewPrivs must be inherited by Node; fail closed if setpriv is unavailable.
 exec /usr/bin/setpriv --no-new-privs /usr/bin/bwrap --unshare-all --share-net --new-session --die-with-parent --cap-drop ALL \
   --uid 65534 --gid 65534 --clearenv \
   --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin \
   --proc /proc --dev /dev --tmpfs /tmp \\
   --ro-bind "$NODE_BIN" /preflight-node \\
   --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv TMPDIR /tmp \
   --chdir /tmp /preflight-node --input-type=module -e '\''
import assert from "node:assert/strict";
import {readFileSync, mkdtempSync, rmSync} from "node:fs";
import {execFileSync,spawnSync} from "node:child_process";
import {tmpdir} from "node:os";
import {join} from "node:path";
import net from "node:net";
assert.equal(process.getuid(),65534); assert.equal(process.getgid(),65534);
const status=readFileSync("/proc/self/status","utf8");
assert.match(status,/^CapEff:\s*0+$/m); assert.match(status,/^NoNewPrivs:\s*1$/m);
for(const k of Object.keys(process.env))assert.ok(["PATH","HOME","TMPDIR","PWD"].includes(k),"Unexpected env key: "+k);
for(const family of ["-4","-6"])assert.deepEqual(JSON.parse(execFileSync("ip",["-j",family,"route","show","table","main"],{encoding:"utf8"})),[]);
const links=JSON.parse(execFileSync("ip",["-j","link","show"],{encoding:"utf8"}));
assert.deepEqual(links.map(x=>x.ifname),["lo"]); assert.ok(links[0].flags.includes("UP"));
async function local(path){const srv=net.createServer(s=>s.end("OK"));await new Promise((ok,bad)=>{srv.once("error",bad);path?srv.listen(path,ok):srv.listen(0,"127.0.0.1",ok)});try{const addr=srv.address();const data=await new Promise((ok,bad)=>{const s=typeof addr==="string"?net.createConnection(addr):net.createConnection({host:"127.0.0.1",port:addr.port});let data="";s.setTimeout(1500);s.on("data",b=>data+=b);s.once("end",()=>ok(data));s.once("error",bad);s.once("timeout",()=>bad(Error("LOCAL_TIMEOUT")))});assert.equal(data,"OK")}finally{await new Promise(ok=>srv.close(ok))}}
await local(null);const d=mkdtempSync(join(tmpdir(),"006-ipc-"));try{await local(join(d,"local.sock"))}finally{rmSync(d,{recursive:true,force:true})}
for(const host of ["192.0.2.1","2001:db8::1"]){const result=await new Promise(ok=>{const s=net.createConnection({host,port:443});s.setTimeout(1500);s.once("connect",()=>ok("CONNECTED"));s.once("error",e=>ok(e.code));s.once("timeout",()=>ok("TIMEOUT"))});assert.ok(["ENETUNREACH","EHOSTUNREACH"].includes(result),host+":"+result)}
assert.notEqual(spawnSync("ip",["link","set","lo","down"],{timeout:2000}).status,0);
assert.notEqual(spawnSync("unshare",["--net","true"],{timeout:2000}).status,0);
assert.throws(()=>readFileSync("/home/runner/.config/gh/hosts.yml"));
assert.throws(()=>readFileSync("/home/runner/work/_temp/_github_workflow/event.json"));
console.log("PASS: bwrap sandbox preflight without secrets or private data");
'\''
'
