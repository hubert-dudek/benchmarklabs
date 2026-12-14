'use strict';
const {app} = require('@azure/functions');
const mysql = require('mysql2/promise');
const {plan,write} = require('./workload');
app.timer('hourlyOrders', {
  schedule: '0 0 * * * *', useMonitor:true, runOnStartup:false,
  retry:{strategy:'fixedDelay',maxRetryCount:3,delayInterval:{seconds:30}},
  handler:async (timer,ctx)=>{
    const env=process.env;
    const p=plan(env.START_UTC,Date.now(),Number(env.ROWS_PER_HOUR||10000));
    if(!p) return;
    const db=await mysql.createConnection({host:env.MYSQL_HOST,user:env.MYSQL_USER,
      password:env.MYSQL_PASSWORD,database:env.MYSQL_DATABASE,timezone:'Z',
      ssl:{rejectUnauthorized:true,verifyIdentity:true},connectTimeout:15000});
    try {ctx.log({batch:p.batch,inserted:await write(db,p),late:timer.isPastDue});}
    finally {await db.end();}
  }
});
