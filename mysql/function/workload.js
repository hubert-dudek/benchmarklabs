'use strict';
const hour = 3600000;
function plan(start, now, rows = 10000) {
  const t = Date.parse(start);
  if (!Number.isFinite(t) || !start.endsWith('Z') || t % hour)
    throw Error('START_UTC must be a whole UTC hour ending in Z');
  if (!Number.isInteger(rows) || rows < 1 || rows > 100000) throw Error('Invalid ROWS_PER_HOUR');
  const batch = Math.floor((now - t) / hour);
  if (batch < 0 || batch >= 72) return null;
  return {batch, first: batch * rows + 1, rows, scheduled: new Date(t + batch * hour)};
}
async function write(db, p) {
  await db.beginTransaction();
  try {
    const [claim] = await db.execute(
      'INSERT IGNORE INTO load_log(batch_id,scheduled_utc,row_count) VALUES (?,?,?)',
      [p.batch,p.scheduled,p.rows]);
    if (!claim.affectedRows) { await db.rollback(); return false; }
    for (let i=0; i<p.rows; i+=500) {
      const ids = Array.from({length:Math.min(500,p.rows-i)},(_,j)=>p.first+i+j);
      const sql = ids.map(()=>'(?,?,UTC_TIMESTAMP(6),MOD(? * 7919,100000),HEX(RANDOM_BYTES(480)))').join(',');
      await db.execute('INSERT INTO orders (id,batch_id,written_utc,amount_cents,payload) VALUES '+sql,
        ids.flatMap(id=>[id,p.batch,id]));
    }
    await db.execute('UPDATE load_log SET finished_utc=UTC_TIMESTAMP(6) WHERE batch_id=?',[p.batch]);
    await db.commit();
    return true;
  } catch(e) { await db.rollback(); throw e; }
}
module.exports = {plan,write};
