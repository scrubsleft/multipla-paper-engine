import assert from 'node:assert/strict';
import {readFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import * as net from 'node:net';
import * as http from 'node:http';
import * as https from 'node:https';
import * as childProcess from 'node:child_process';
import * as fs from 'node:fs';
import * as timers from 'node:timers';
const root='/source';
const manifest=JSON.parse(await readFile('/harness/manifest.json','utf8'));
const stagedManifest=JSON.parse(await readFile('/source/verified-manifest.json','utf8'));
assert.deepEqual(stagedManifest,manifest,'staging manifest mismatch');
const gitBlob=b=>createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
// Negative controls precede all module loading.
assert.notEqual(gitBlob(Buffer.from('tampered')),manifest.files['integrations/live-minimal/v1.0/minimal.mjs']);
assert.throws(()=>assert.equal(gitBlob(Buffer.from('tampered')),manifest.files['integrations/live-minimal/v1.0/minimal.mjs']),'tamper must fail');
assert.throws(()=>assert.match('../escape',/^integrations\//));
assert.equal(Object.keys(manifest.files).length,12);
for(const [p,sha] of Object.entries(manifest.files)){
 assert.match(p,/^integrations\/[a-z0-9._/-]+\.mjs$/);
 assert(!p.split('/').includes('..'));
 const target=`${root}/${p}`;
 const st=await stat(target);
 assert(st.isFile() && !st.isSymbolicLink() && !(st.mode&0o222));
 assert.equal(gitBlob(await readFile(target)),sha,`blob mismatch ${p}`);
}
console.log('PASS: negative controls, 12 pinned blobs, read-only staging');
// Install fail-closed tripwires BEFORE loading untrusted historical modules.
// These are diagnostic guards, not a proof against captured builtin references.
const violations=[];
function forbidden(name){return function(){violations.push(name);throw Error(`IMPORT_SIDE_EFFECT:${name}`);};}
for(const name of ['fetch','WebSocket','EventSource','setInterval','setTimeout','setImmediate']){
 Object.defineProperty(globalThis,name,{value:forbidden(name),configurable:false,writable:false});
}
// Fail closed: verify native Node permission denials before ESM imports.
function expectDenied(fn,label){
 let err;
 try { const result=fn(); err=result?.error; } catch(e){err=e;}
 assert.equal(err?.code,'ERR_ACCESS_DENIED',`HOLD: ${label} not denied by Node permissions`);
}
expectDenied(()=>fs.writeFileSync('/tmp/006-historical-negative-write','forbidden'),'FS_WRITE');
expectDenied(()=>childProcess.spawnSync('/bin/true',[]),'CHILD_PROCESS');
// Host network namespace + Bubblewrap enforce network isolation.
// These builtin tripwires detect import-time attempts.
import {syncBuiltinESMExports} from 'node:module';
const nativeTargets=[
 [timers,['setTimeout','setInterval','setImmediate']],
 [net,['connect','createConnection','createServer']],
 [http,['request','get','createServer']], [https,['request','get','createServer']],
 [childProcess,['spawn','exec','execFile','fork','spawnSync','execSync','execFileSync']],
 [fs,['writeFile','writeFileSync','appendFile','appendFileSync','createWriteStream','rm','rmSync','unlink','unlinkSync','mkdir','mkdirSync']]
];
for(const [ns,names] of nativeTargets){
 const moduleDefault=ns.default;
 assert(moduleDefault && typeof moduleDefault==='object','HOLD: builtin default missing');
 for(const name of names){
  assert.equal(typeof moduleDefault[name],'function',`HOLD: builtin target ${name} missing`);
  moduleDefault[name]=forbidden(`node_builtin:${name}`);
 }
}
syncBuiltinESMExports();
assert.throws(()=>net.connect(9,'127.0.0.1'),/IMPORT_SIDE_EFFECT/,'NET_CONNECT guard');
assert.throws(()=>http.request('http://127.0.0.1/'),/IMPORT_SIDE_EFFECT/,'HTTP guard');
assert.throws(()=>childProcess.spawnSync('/bin/true',[]),/IMPORT_SIDE_EFFECT/,'CHILD guard');
assert.throws(()=>fs.writeFileSync('/tmp/006-negative','x'),/IMPORT_SIDE_EFFECT/,'FS guard');
assert.throws(()=>setInterval(()=>{},1000),/IMPORT_SIDE_EFFECT/,'TIMER guard');
assert.throws(()=>timers.setInterval(()=>{},1000),/IMPORT_SIDE_EFFECT/,'NATIVE_TIMER guard');
assert.throws(()=>fetch('https://example.invalid'),/IMPORT_SIDE_EFFECT/,'FETCH guard');
violations.length=0; // expected negative tests only
console.log('PASS: native negative controls and import tripwires');
assert.equal(process.env.PAPER_DATA_TOKEN,undefined,'token leaked to sandbox');
assert.equal(process.env.GITHUB_TOKEN,undefined,'GitHub token leaked to sandbox');
// Importing is deliberately last. A worker import must never invoke its handler.
for(const p of ['integrations/live-minimal/v1.0/minimal.mjs','integrations/live-minimal/v1.0/market-routing.mjs','integrations/live-minimal/v1.0/foreground-io.mjs']){
 const mod=await import(pathToFileURL(`${root}/${p}`).href);
 assert(mod && typeof mod==='object');
 assert.deepEqual(violations,[],'import side effect detected');
}
console.log('PASS: historical ESM load only; no candidate 006 or integrated E2E claim');