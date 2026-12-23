const fs=require('fs'),assert=require('assert');
const html=fs.readFileSync(require('path').join(__dirname,'../app/demo.html'),'utf8');
// Extract the actual browser speech logic so the test exercises the source code.
const code=html.slice(html.indexOf('function shortSpeech(j)'),html.indexOf('async function speakReply('));
let spoken=[],cancelled=0;
// Provide both an installed local voice and a remote voice to test selection.
const voice={localService:true,lang:'en-US',name:'Microsoft Zira'};
const remote={localService:false,lang:'en-US',name:'Remote'};
const speechSynthesis={
  getVoices:()=>[remote,voice],addEventListener(){},cancel(){cancelled++},
  speak(u){spoken.push(u);setTimeout(()=>{u.onstart();u.onend()},5)}
};
function SpeechSynthesisUtterance(text){this.text=text}
const window={speechSynthesis,SpeechSynthesisUtterance};
const nodes={},$=id=>nodes[id]??={textContent:''};
let lastStt=1.5,turnStartedAt=performance.now();
(async()=>{
 const fn=eval('(async()=>{'+code+`
 const proposed='I have Emre for a 30-minute consultation at 2026-12-23 10:00 +03. Shall I book it? Say yes to confirm or no to cancel.';
 const result=shortSpeech({status:'awaiting_confirmation',message:proposed});
 assert(result.includes('Emre for a 30-minute consultation at 2026-12-23 10:00 +03'));
 assert(result.endsWith('Say yes or no.'));
 assert(await speakNative('Hello',()=>true,10)===true);
 assert(spoken[0].voice===voice);
 assert(nodes['voice-timing'].textContent.includes('local system'));
 speechSynthesis.getVoices=()=>[remote];
 assert(await speakNative('Hello',()=>true,10)===false);
 console.log('PASS native local voice selected, no cloud voice, timing, booking readback preserved, fallback.');
 })`);
 await fn()
})().catch(e=>{console.error(e);process.exit(1)})
