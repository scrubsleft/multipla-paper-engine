// PAPER_ONLY candidate consumer TEST_ONLY. Not integrated E2E; risk generation HOLD.
import assert from 'node:assert/strict';
import {readFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
const manifest=JSON.parse(await readFile('/harness/manifest.json','utf8'));
const staged=JSON.parse(await readFile('/source/verified-manifest.json','utf8'));
assert.deepEqual(staged,manifest);
assert.equal(manifest.commit,'74742d8ff48cd018a4d3fe8425349659c6d3a888');
assert.equal(Object.keys(manifest.files).length,8);
const gitBlob=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
assert.notEqual(gitBlob(Buffer.from('tampered')),manifest.files['integrations/live-minimal/v1.0/tests.mjs']);
for(const [p,sha] of Object.entries(manifest.files)){
 assert.match(p,/^integrations\/[a-z0-9._/-]+\.mjs$/);
 assert(!p.split('/').includes('..'));
 const target='/source/'+p,st=await stat(target);
 assert(st.isFile()&&!st.isSymbolicLink()&&!(st.mode&0o222));
 assert.equal(gitBlob(await readFile(target)),sha,'BLOB_MISMATCH:'+p);
}
assert.equal(process.env.PAPER_DATA_TOKEN,undefined);
assert.equal(process.env.GITHUB_TOKEN,undefined);
function denied(fn,label){let error;try{const result=fn();error=result?.error;}catch(e){error=e;}assert.equal(error?.code,'ERR_ACCESS_DENIED',label);}
denied(()=>writeFileSync('/tmp/006-candidate-write','x'),'FS_WRITE');
denied(()=>spawnSync('/bin/true',[]),'CHILD_PROCESS');
const forbidden=name=>()=>{throw Error('IMPORT_SIDE_EFFECT:'+name);};
for(const k of ['fetch','WebSocket','setInterval','setTimeout'])Object.defineProperty(globalThis,k,{value:forbidden(k),configurable:false,writable:false});
const load=async p=>import(pathToFileURL('/source/'+p).href);
const tests=await load('integrations/live-minimal/v1.0/tests.mjs');
const minimal=await load('integrations/live-minimal/v1.0/minimal.mjs');
const {decisionLock}=await load('integrations/live-decision-lock/v1.0/decision-lock.mjs');
const audit=await load('integrations/live-audit-010/controls.mjs');
assert.throws(()=>minimal.openExecutionPass(async()=>null,{command:'FULL TEST LIVE'}),/LIVE006_PIN_REQUIRED/);
assert.throws(()=>minimal.openExecutionPass(async()=>null,{command:'LIVE NOW RAPIDO'}),/LIVE006_PIN_REQUIRED/);
assert.equal(decisionLock(null).decision,'ASSESSMENT_INCOMPLETE');
assert.equal(decisionLock({mode:'PAPER_ONLY',cohort:'A',market_kind:'team_or_match',checks:[]}).decision,'ASSESSMENT_INCOMPLETE');
assert.equal(audit.preflight(null,[]).state,'IDENTITY_REVIEW_REQUIRED');
assert(audit.timingAudit({},[],null).issues.includes('MISSING_CAPTURE_OR_DECISION_TIME'));
const realNow=Date.now;
Date.now=()=>Date.parse('2026-12-31T12:00:00.000Z');
try {
 for(const name of ['testReadinessCommandRequired','testReadinessSetSports','testReadinessPositiveAndNegative']){
  assert.equal(typeof tests[name],'function','MISSING_TEST:'+name);
  const r=await tests[name]();
  assert(Number.isSafeInteger(r.assertions)&&r.assertions>0,name+':ZERO_ASSERTIONS');
  assert.equal(r.passed,r.assertions,name+':FAIL');
  assert.deepEqual(r.failures,[],name+':FAILURES');
  console.log('PASS: '+name+' '+r.passed+'/'+r.assertions+' synthetic assertions');
 }
} finally {Date.now=realNow;}
console.log('PASS: consumer partial checks; risk_5d generation remains HOLD; not five-sport E2E');
