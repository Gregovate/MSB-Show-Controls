// GAL 2026-12-18 | Offline regression checks. No camera or HA connection.
const assert = require('node:assert/strict');
const flow = require('./camera-clock-audit.json');
function execute(name, msg, now=0) {
    const f = flow.find(n => n.name === name);
    return new Function('msg','node','Date',f.func)(msg,
        {status(){},error(e){throw Error(e)}},class extends Date {static now(){return now}});
}
const input = {
 devices:[{id:'x',name:'Lobby',configuration_url:'http://10.0.0.5:8888', identifiers:[['onvif','example']]}],
 entities:[{entity_id:'camera.primary',device_id:'x'},{entity_id:'camera.sub',device_id:'x'},
 {entity_id:'camera.unresolved'},{entity_id:'camera.off',disabled_by:'user'},{entity_id:'light.lobby'}]
};
function inventory(){return execute('Group camera streams',input)}
const first=inventory();
assert.equal(first.audit.rows.length,2);
assert.equal(first.audit.rows[0].entities.length,2);
assert.equal(first.audit.rows[0].ports[0],8888);
input.entities.push({entity_id:'camera.new'});
assert.equal(inventory().audit.rows.length,3);
input.devices[0].configuration_url='http://example.org';
assert.equal(inventory().audit.rows[0].ports.length,0);
for (const [offset,expected] of [[11,'FAST'],[-3,'SLOW'],[0,'WITHIN 1s']]) {
 let state=structuredClone(first);
 for(let n=0;n<5;n++){
  const t=Date.UTC(2026,11,18,12,0,10)+265*n;
  const [q]=execute('Next HA device',state,t);
  assert.equal(q.followRedirects,false);
  const second=Math.floor(t/1000)%60+offset;
  state=execute('Measure UTC vs HA',{...q,statusCode:200,payload:
  '<tt:UTCDateTime><Year>2026</Year><Month>12</Month><Day>18</Day><Hour>12</Hour><Minute>0</Minute><Second>'+second+'</Second></tt:UTCDateTime>'},t+5);
 }
 const [,output]=execute('Next HA device',state);
 assert.equal(output.payload[0][3],expected);
 assert.equal(output.payload[1][3],'NO ONVIF ADDRESS');
 assert.match(execute('Build report',output)[0].payload,/MinSecondsVsHA/);
}
// Two distinct HA records at one IP must retain all streams and identities.
const rows=execute('Group camera streams',{
 devices:[{id:'a',name:'North',configuration_url:'https://10.1.2.3:443'},
 {id:'b',name:'North ONVIF',configuration_url:'http://10.1.2.3:8000'},
 {id:'c',name:'Recorder',model:'NVR304-16X',configuration_url:'http://10.1.2.4'},
 {id:'d',name:'No URL'}],
 entities:[{entity_id:'camera.a',device_id:'a',platform:'reolink'},
 {entity_id:'camera.b',device_id:'b',platform:'onvif'},
 {entity_id:'camera.d',device_id:'d',platform:'reolink'}]}).audit.rows;
assert.equal(rows.length,3);
assert.deepEqual(rows[0].entities,['camera.a','camera.b']);
assert.equal(rows[0].id,'a b');
assert.deepEqual(rows[0].ports,[8000,80]);
assert.equal(rows[1].reason,'NO HA CONFIG URL');
assert.equal(rows[2].host,'10.1.2.4');
console.log('Camera clock tests passed');
// GAL | An incomplete clock must not appear healthy even with a full inventory.
const checks=Array.from({length:16},(_,i)=>["Cam "+i,"a"+i+" b"+i+(i<4?" c"+i:""),"host"+i,"WITHIN 1s",-0.7,0.1,5,"",""]);
// GAL | Run the exact GET loop against simulated truncated Central time.
function probe(offsets, start=Date.UTC(2026,11,18,19,0,0), fail=false) {
    const fn=new Function("msg","node","Date","setTimeout",flow.find(n=>n.name==="Measure counter clocks").func);
    let time=start,msg={started:new Date(time).toISOString(),payload:checks};
    for(let i=0;i<26;i++) {
        let sent;
        const out=fn(msg,{send:o=>sent=o,done(){}},class extends Date {static now(){return time}},
            (f,ms)=>{time+=ms;f()})||sent;
        if(out[1]) return out[1];
        const q=out[0], index=q.url.includes(".31/")?0:1;
        const system=new Date(time+offsets[index]-6*3600000).toISOString().slice(0,19).replace('T',' ');
        time+=5;
        msg={...q,statusCode:fail&&index===1?503:200,payload:JSON.stringify({system,rtc:system,rtcAgeSec:0})};
    }
    throw Error("Probe did not finish");
}
const result=probe([0,0]);
const summary=m=>execute('Build report',m)[2].payload.data;
assert.ok(summary(result).attributes.system.maxGap<200);
assert.equal(summary(result).attributes.system.pair,"Within 1 s");
assert.equal(summary(probe([800,-800])).attributes.system.pair,"Over 1 s apart");
assert.equal(summary(probe([0,0],undefined,true)).state,"Incomplete");
assert.equal(summary(probe([0,0],Date.UTC(2026,10,1,7,20))).attributes.system.pair,"Not measured");
assert.equal(execute('Build report',result)[0].payload.trim().split('\n').length,21);
const publish=()=>execute('Build report',{started:"2026-12-18T16:19:59.901Z",payload:checks,counters:result.counters,recordings:result.recordings})[2].payload.data;
assert.equal(summary(result).attributes.recording.pair,"Uncertain");
assert.equal(publish().state,"Uncertain");
const shifted=structuredClone(result);
shifted.recordings[0][4]=4;
shifted.recordings[0][5]=5;
assert.equal(summary(shifted).attributes.recording.pair,"Over 1 s apart");
assert.equal(summary(shifted).attributes.system.pair,"Within 1 s");
assert.equal(summary(shifted).state,"Over 1 s apart");
result.recordings.forEach(r=>{r[4]=-0.1;r[5]=0.1;r[3]="WITHIN 1s"});
assert.equal(publish().state,"All within 1 s");
checks[1][3]="BORDERLINE";
checks[1][4]=-1.05;
assert.equal(publish().state,"Uncertain");
checks[1].splice(3,4,"NO HA CONFIG URL","","",0);
assert.equal(publish().state,"Incomplete");
assert.equal(publish().attributes.measured,15);

// GAL | Simulate button presses, result feedback and the watchdog without HA.
{
    const src=flow.find(n=>n.name==="One camera check at a time");
    const run=new Function("msg","context","node","Date","setTimeout",src.func);
    const memory=new Map(), timers=[],sent=[];
    let now=Date.now();
    const tick=payload=>run({payload},memory,{send:m=>sent.push(m)},class extends Date {
        static now(){return now}
    },fn=>timers.push(fn));
    const press=()=>tick(new Date(now).toISOString());
    assert.equal(tick(new Date(now-60000).toISOString()),null);
    assert.equal(press()[1].payload.data.state,"Checking");
    now+=1000;
    assert.equal(press(),null);
    tick({data:{attributes:{started:new Date(now).toISOString()}}});
    assert.ok(press()[0]);
    timers.shift()();
    assert.equal(sent.length,0);
    now+=180000;
    timers.shift()();
    assert.equal(sent[0][1].payload.data.state,"Timed out");
    assert.ok(press()[0]);
}
const missing=structuredClone(result);
missing.recordings[1].splice(3,4,"UNVERIFIED","","",0);
assert.equal(summary(missing).attributes.recording.pair,"Not measured");
assert.equal(summary(missing).state,"Incomplete");
