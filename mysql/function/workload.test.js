const test=require('node:test');
const assert=require('node:assert/strict');
const {plan,write}=require('./workload');
const start='2026-01-01T00:00:00Z', t=Date.parse(start);
test('72 disjoint batches and bounded run',()=>{
  assert.equal(plan(start,t-1),null);
  for(let i=0;i<72;i++){
    const p=plan(start,t+i*3600000+10);
    assert.equal(p.batch,i);
    assert.equal(p.first,1+i*10000);
  }
  assert.equal(plan(start,t+72*3600000),null);
  assert.throws(()=>plan(start,t,0));
  assert.throws(()=>plan('invalid',t));
});
test('chunking, retry and rollback',async()=>{
  let ids=[],claims=0,commits=0,rollbacks=0;
  const db={beginTransaction:async()=>{},commit:async()=>commits++,rollback:async()=>rollbacks++,
    execute:async(sql,args)=>{
      if(sql.startsWith('INSERT IGNORE'))return [{affectedRows:claims++===0?1:0}];
      if(sql.startsWith('INSERT INTO orders'))ids.push(...args.filter((v,i)=>i%3===0));
    }};
  const p=plan(start,t,1001);
  assert.equal(await write(db,p),true);
  assert.equal(await write(db,p),false);
  assert.deepEqual(ids,Array.from({length:1001},(_,i)=>i+1));
  assert.equal(commits,1);
  db.execute=async()=>{throw Error('offline')};
  await assert.rejects(write(db,p),/offline/);
  assert.equal(rollbacks,2);
});
