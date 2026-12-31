// PAPER_ONLY test transport: no operational tokens, no external network.
// This module is a harness component, not a substitute for launcher/runner.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';

const oid = s => /^[a-f0-9]{40}$/.test(s);
const digest = x => createHash('sha1').update('blob '+Buffer.byteLength(x)+'\0'+x).digest('hex');
const json = (res,status,value) => {res.writeHead(status,{'content-type':'application/json'});res.end(JSON.stringify(value));};
export function createTestNamespace(){
 const namespace='test-006-'+randomBytes(12).toString('hex');
 const records=new Map(),refs=new Map([['engine-006','a'.repeat(40)],['main','b'.repeat(40)]]);
 const leases=new Map(),history=[];
 const server=createServer(async(req,res)=>{
  let body='';for await(const b of req){body+=b;if(body.length>1024*1024)return json(res,413,{error:'LIMIT'});}
  const url=new URL(req.url,'http://127.0.0.1');
  const path=url.pathname;
  if(req.headers['x-test-namespace']!==namespace)return json(res,403,{error:'NAMESPACE'});
  history.push({method:req.method,path});
  if(req.method==='GET'&&path==='/health')return json(res,200,{namespace,mode:'PAPER_ONLY'});
  if(req.method==='GET'&&path.startsWith('/records/')){
    const key=path.slice('/records/'.length);
    return records.has(key)?json(res,200,records.get(key)):json(res,404,{error:'NOT_FOUND'});
  }
  if(req.method==='PUT'&&/^\/records\/(claims|receipts)\/[a-f0-9]{32}$/.test(path)){
    if(records.has(path))return json(res,409,{error:'CREATE_ONLY'});
    let value;try{value=JSON.parse(body)}catch{return json(res,400,{error:'JSON'})}
    if(value.mode!=='PAPER_ONLY'||value.stake_real!==0||!['LIVE NOW RAPIDO','FULL TEST LIVE'].includes(value.command))return json(res,422,{error:'GUARD'});
    const bytes=JSON.stringify(value);const sha=digest(bytes);records.set(path,{...value,sha});
    return json(res,201,{sha});
  }
  if(req.method==='GET'&&path.startsWith('/refs/')){
    const key=path.slice('/refs/'.length);
    return refs.has(key)?json(res,200,{sha:refs.get(key)}):json(res,404,{error:'REF'});
  }
  if(req.method==='PATCH'&&path.startsWith('/refs/')){
    const key=path.slice('/refs/'.length);let value;try{value=JSON.parse(body)}catch{return json(res,400,{error:'JSON'})}
    if(!oid(value.expected_sha)||!oid(value.sha)||value.force!==false)return json(res,422,{error:'LEASE_FORMAT'});
    if(leases.get(key))return json(res,423,{error:'LOCKED'});
    leases.set(key,true);
    try{
      if(refs.get(key)!==value.expected_sha)return json(res,409,{error:'LEASE_CONFLICT'});
      refs.set(key,value.sha);return json(res,200,{sha:value.sha});
    }finally{leases.delete(key)}
  }
  return json(res,403,{error:'FAIL_CLOSED'});
 });
 return {namespace,server,records,refs,history};
}
export async function testTransport(){
 const t=createTestNamespace();
 await new Promise(resolve=>t.server.listen(0,'127.0.0.1',resolve));
 const address=t.server.address(),origin='http://127.0.0.1:'+address.port;
 const realFetch=globalThis.fetch;
 const guardedFetch=async(input,init={})=>{
  const u=new URL(String(input));
  if(u.origin!==origin)throw Error('NETWORK_FAIL_CLOSED');
  return realFetch(input,{...init,headers:{...init.headers,'x-test-namespace':t.namespace},redirect:'error'});
 };
 try{
  await assert.rejects(guardedFetch('https://api.github.com/'),/NETWORK_FAIL_CLOSED/);
  await assert.rejects(guardedFetch('https://www.wtatennis.com/'),/NETWORK_FAIL_CLOSED/);
  const h=await guardedFetch(origin+'/health');assert.equal(h.status,200);
  for(const [command,id] of [['FULL TEST LIVE','1'.repeat(32)],['LIVE NOW RAPIDO','2'.repeat(32)]]){
    const base={id,mode:'PAPER_ONLY',stake_real:0,command};
    for(const kind of ['claims','receipts']){
      const p='/records/'+kind+'/'+id;
      const r=await guardedFetch(origin+p,{method:'PUT',body:JSON.stringify({...base,stage:kind==='receipts'?'FINISH':'CLAIM'})});
      assert.equal(r.status,201);
      assert.equal((await guardedFetch(origin+p,{method:'PUT',body:JSON.stringify(base)})).status,409);
      const read=await guardedFetch(origin+p);assert.equal((await read.json()).command,command);
    }
  }
  const ref='/refs/engine-006';
  const original=(await (await guardedFetch(origin+ref)).json()).sha;
  const [a,b]=await Promise.all([
    guardedFetch(origin+ref,{method:'PATCH',body:JSON.stringify({expected_sha:original,sha:'c'.repeat(40),force:false})}),
    guardedFetch(origin+ref,{method:'PATCH',body:JSON.stringify({expected_sha:original,sha:'d'.repeat(40),force:false})})
  ]);
  assert.deepEqual([a.status,b.status].sort(),[200,409]);
  assert.equal((await guardedFetch(origin+'/unknown',{method:'POST'})).status,403);
  console.log('PASS isolated local transport, deny external fetch, both commands, claim/receipt create-only, concurrent lease CAS, unknown path denied; NOT CANDIDATE E2E');
 }finally{await new Promise(resolve=>t.server.close(resolve))}
}
if(process.argv[1]&&import.meta.url.endsWith(process.argv[1]))await testTransport();
