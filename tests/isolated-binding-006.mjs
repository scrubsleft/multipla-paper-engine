// Isolated 006 transport prototype. No operational credentials, no network calls.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {EventEmitter} from 'node:events';
import net from 'node:net';
import tls from 'node:tls';
import http from 'node:http';
import https from 'node:https';
import dns from 'node:dns';
const oid=s=>typeof s==='string'&&/^[a-f0-9]{40}$/.test(s);
const hash=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const no=()=>{throw Error('E2E_NETWORK_DENIED')};
export function denyExternalNetwork(){
 const saved={fetch:globalThis.fetch,WebSocket:globalThis.WebSocket,connect:net.connect,createConnection:net.createConnection,
 tlsConnect:tls.connect,httpRequest:http.request,httpGet:http.get,httpsRequest:https.request,httpsGet:https.get,
 lookup:dns.lookup,resolve:dns.resolve};
 globalThis.fetch=no;globalThis.WebSocket=class{constructor(){no()}};
 net.connect=no;net.createConnection=no;tls.connect=no;
 http.request=no;http.get=no;https.request=no;https.get=no;
 dns.lookup=no;dns.resolve=no;
 return ()=>{globalThis.fetch=saved.fetch;globalThis.WebSocket=saved.WebSocket;
 net.connect=saved.connect;net.createConnection=saved.createConnection;tls.connect=saved.tlsConnect;
 http.request=saved.httpRequest;http.get=saved.httpGet;https.request=saved.httpsRequest;https.get=saved.httpsGet;
 dns.lookup=saved.lookup;dns.resolve=saved.resolve};
}
export function isolatedGit({head='a'.repeat(40)}={}){
 assert.ok(oid(head));
 const blobs=new Map(),files=new Map(),commits=new Map(),refs=new Map([['engine-006',head],['main',head]]);
 const writes=[];
 const bytes=x=>Buffer.from(JSON.stringify(x,null,2)+'\n');
 const receipt=(kind,id,record,{branch='engine-006',expectedHead}={})=>{
   assert.ok(['claims','receipts'].includes(kind)&&/^[a-f0-9]{32}$/.test(id));
   const path='ops/engine-006/'+kind+'/'+id+'.json';
   if(expectedHead!==refs.get(branch))return {status:409,error:'STALE_HEAD'};
   if(files.has(path))return {status:422,error:'IMMUTABLE_RECORD'};
   assert.equal(record.id,id);assert.equal(record.mode,'PAPER_ONLY');assert.equal(record.stake_real,0);
   const b=bytes(record),sha=hash(b);
   files.set(path,{sha,bytes:b});blobs.set(sha,b);
   const parent=refs.get(branch),commit=createHash('sha1').update(parent+sha+path).digest('hex');
   commits.set(commit,{parent,path,sha});refs.set(branch,commit);
   writes.push({kind,id,path,sha,commit,parent});
   return {status:201,commit,sha};
 };
 const move=({branch='main',expected,sha,force=false})=>{
   if(force||!oid(expected)||!oid(sha)||refs.get(branch)!==expected)return {status:409};
   if(!commits.has(sha)||commits.get(sha).parent!==expected)return {status:422};
   refs.set(branch,sha);return {status:200};
 };
 const read=(kind,id)=>files.get('ops/engine-006/'+kind+'/'+id+'.json');
 return {receipt,move,read,writes,refs,blobs,commits};
}
export function replayTransport({fixtures=[]}={}){
 const byKey=new Map(fixtures.map(x=>[x.key,x]));
 const calls=[];
 return async function replay(url,options={}){
   const key=String(url);calls.push(key);
   if(!byKey.has(key))throw Error('E2E_REPLAY_MISSING');
   const item=byKey.get(key);
   if(item.cutoff&&Date.parse(item.published_utc)>Date.parse(item.cutoff))throw Error('E2E_LOOKAHEAD');
   return structuredClone(item.response);
 };
}
export function selfTest(){
 const restore=denyExternalNetwork();
 try{
   assert.throws(()=>globalThis.fetch('https://api.github.com'),/E2E_NETWORK_DENIED/);
   assert.throws(()=>net.connect(443,'example.org'),/E2E_NETWORK_DENIED/);
   assert.throws(()=>https.request('https://example.org'),/E2E_NETWORK_DENIED/);
   assert.throws(()=>new globalThis.WebSocket('wss://example.org'),/E2E_NETWORK_DENIED/);
   const db=isolatedGit(),id='1'.repeat(32);
   const claim={id,mode:'PAPER_ONLY',stake_real:0,command:'FULL TEST LIVE'};
   const head=db.refs.get('engine-006'),a=db.receipt('claims',id,claim,{expectedHead:head});
   assert.equal(a.status,201);assert.equal(db.receipt('claims',id,claim,{expectedHead:a.commit}).status,422);
   const terminal={...claim,stage:'FINISH',technical:true,dimensions:{fixture:{signals:Object.fromEntries(Array.from({length:18},(_,i)=>['s'+i,{state:'MISSING'}]))}}};
   assert.equal(db.receipt('receipts',id,terminal,{expectedHead:head}).status,409);
   const b=db.receipt('receipts',id,terminal,{expectedHead:a.commit});
   assert.equal(b.status,201);
   assert.deepEqual(JSON.parse(db.read('receipts',id).bytes.toString()),terminal);
   assert.equal(db.receipt('receipts',id,terminal,{expectedHead:b.commit}).status,422);
   assert.equal(db.move({expected:head,sha:b.commit}).status,422);\n   assert.equal(db.move({branch:'engine-006',expected:head,sha:b.commit}).status,409);
   const replay=replayTransport({fixtures:[{key:'source://fixture',published_utc:'2026-12-31T12:00:00Z',cutoff:'2026-12-31T12:01:00Z',response:{status:200}}]});
   return replay('source://fixture').then(x=>{assert.equal(x.status,200);return 'PASS isolated deny-network, create-only, stale lease, readback, replay'});
 }finally{restore()}
}
