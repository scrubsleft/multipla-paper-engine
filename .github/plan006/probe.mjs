import assert from 'node:assert/strict';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {execFileSync,spawnSync} from 'node:child_process';
import net from 'node:net';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
const stage=process.env.STAGE;
assert.deepEqual(Object.keys(process.env).sort(),["HOME","PATH","STAGE","TMPDIR","PWD"].sort());
assert.equal(stage,'/source');
assert.equal(process.getuid(),65534);
assert.equal(process.getgid(),65534);
for(const key of ['PAPER_DATA_TOKEN','GITHUB_TOKEN','GH_TOKEN','MOVIODDS_API_KEY'])assert.equal(process.env[key],undefined);
const status=readFileSync('/proc/self/status','utf8');
assert.match(status,/^CapEff:\s*0+$/m);
assert.match(status,/^NoNewPrivs:\s*1$/m);
const ip=(...args)=>JSON.parse(execFileSync('ip',['-j',...args],{encoding:'utf8'}));
assert.deepEqual(ip('link','show').map(x=>x.ifname),['lo']);
assert.ok(ip('link','show')[0].flags.includes('UP'));
for(const family of ['-4','-6'])assert.deepEqual(ip(family,'route','show','table','main'),[]);
const connect=host=>new Promise(resolve=>{
 const s=net.createConnection({host,port:443});let done=false;
 const finish=x=>{if(done)return;done=true;s.destroy();resolve(x)};
 s.setTimeout(1500);
 s.once('connect',()=>finish('CONNECTED'));
 s.once('error',e=>finish(e.code??'ERROR'));
 s.once('timeout',()=>finish('TIMEOUT'));
});
for(const host of ['192.0.2.1','2001:db8::1']){
 const result=await connect(host);
 assert.ok(['ENETUNREACH','EHOSTUNREACH'].includes(result),`${host}: ${result}`);
}
const server=net.createServer(s=>s.end('OK'));
await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',ok)});
try{
 const port=server.address().port;
 const data=await new Promise((ok,bad)=>{
  const s=net.createConnection({host:'127.0.0.1',port});let x='';
  s.on('data',b=>x+=b.toString());s.once('end',()=>ok(x));s.once('error',bad);
 });
 assert.equal(data,'OK');
}finally{await new Promise(ok=>server.close(ok))}
const dir=mkdtempSync(join(tmpdir(),'006-unix-'));
try {
 const sock=join(dir,'local.sock');
 const srv=net.createServer(s=>s.end('OK'));
 await new Promise((ok,bad)=>{srv.once('error',bad);srv.listen(sock,ok)});
 try {
  const data=await new Promise((ok,bad)=>{
   const s=net.createConnection(sock);let x='';
   s.on('data',b=>x+=b.toString());s.once('end',()=>ok(x));s.once('error',bad);
  });
  assert.equal(data,'OK');
 } finally {await new Promise(ok=>srv.close(ok))}
} finally {rmSync(dir,{recursive:true,force:true})}
assert.notEqual(spawnSync('ip',['link','set','lo','down']).status,0);
assert.notEqual(spawnSync('unshare',['--net','true']).status,0);
const manifest=JSON.parse(readFileSync(join(stage,'verified-manifest.json'),'utf8'));
assert.equal(manifest.commit,'74742d8ff48cd018a4d3fe8425349659c6d3a888');
assert.equal(Object.keys(manifest.files).length,8);
for(const [path,expected] of Object.entries(manifest.files)){
 const bytes=readFileSync(join(stage,path));
 const sha=createHash('sha1').update(Buffer.from('blob '+bytes.length+'\0')).update(bytes).digest('hex');
 assert.equal(sha,expected,'SOURCE_BLOB_MISMATCH');
}
const mountInfo=readFileSync('/proc/self/mountinfo','utf8');
assert.ok(mountInfo.includes(' /source '),'SOURCE_MOUNT_MISSING');
assert.ok(mountInfo.includes(' /harness/probe.mjs '),'HARNESS_MOUNT_MISSING');
assert.throws(()=>readFileSync('/home/runner/.git-credentials'),'HOST_HOME_VISIBLE');
assert.ok(!readFileSync('/proc/1/environ').includes(Buffer.from('PAPER_DATA_TOKEN=')),'SECRET_LEAK');
console.log('PASS: isolated Node network and byte integrity; no integrated E2E claim');
const run=spawnSync(process.execPath,['--test',join(stage,'integrations/live-minimal/v1.0/optional-context-006.test.mjs')],{
 cwd:stage,env:{PATH:process.env.PATH,HOME:'/tmp',TMPDIR:'/tmp'},encoding:'utf8',timeout:60000
});
if(run.status!==0)throw Error(`TEST_FAILURE status=${run.status}, signal=${run.signal}`);
console.log('PASS: isolated synthetic optional-context tests (NOT integrated five-sport E2E)');
