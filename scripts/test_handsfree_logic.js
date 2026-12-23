/* Exercises the actual UI autoCall state machine using mocked audio endpoints. */
const fs=require('fs'),assert=require('assert');
const html=fs.readFileSync(require('path').join(__dirname,'../app/demo.html'),'utf8');
// Extract the actual hands-free loop and confirmation normalization from the demo.
const code=html.slice(html.indexOf('async function autoCall(){'),html.indexOf("$('auto-voice').onclick=autoCall;"));
const normalize=html.match(/function normalizeVoice\(t\)\{[^\n]+\}/)[0];
async function scenario(inputs, expected, completed=true, mode="local"){
  let autoActive=false,autoEpoch=0,autoCancel=null,busy=false,recording=false,voiceEnabled=true;
  const nodes={},$=id=>nodes[id]??=({textContent:'',checked:false});
  const navigator={mediaDevices:{getUserMedia(){}}},window={MediaRecorder:true,AudioContext:true};
  const texts=[...inputs],sent=[],states=['collecting','awaiting_confirmation','booked'];
  let reason='',current=null,greetings=[];
  const reset=()=>{},lock=()=>{},speakReply=async t=>{greetings.push(t)},waitReply=async()=>true;
  const recordTurn=async()=>{
    if(!texts.length){stopAuto('simulated user stop');return null}
    current=texts.shift();return current==='SILENCE'?null:{size:10}
  }
  const transcribeAudio=async()=>current==='UNCLEAR'?null:{transcript:current};
  const send=async t=>{sent.push(t);return {status:states.shift()}};
  const stopAuto=(r)=>{reason=r;autoActive=false;autoEpoch++};
  const run=eval('(async()=>{'+normalize+'\n'+code+'\nawait autoCall()})');
  await run();
  assert.deepEqual(sent,expected);
  assert(!autoActive);
  assert(completed ? reason.startsWith('Completed') : reason==='simulated user stop');
  console.log('PASS',inputs.join(' | '),reason);
}
(async()=>{
 const details=['I need a consultation','My name is Alex, tomorrow at 10 am'];
 await scenario([...details,'Yes, confirm.'],[...details,'yes']);
 await scenario(['SILENCE',details[0],'UNCLEAR','um',details[1],'UNCLEAR','I am not sure.','Yes, confirm.'],[...details,'yes'],true,'calcom');
 await scenario([...details,'I did not say yes confirm.'],details,false);
 await scenario([...details,'Yes.'],[...details,'yes']);
 await scenario([...details,'Yes.'],[...details,'yes'],true,'calcom');
 await scenario([...details,'Yes?','I did not say yes.'],details,false,'calcom');
})().catch(e=>{console.error(e);process.exit(1)});
