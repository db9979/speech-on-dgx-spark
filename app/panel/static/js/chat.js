// The voice assistant: listening, asking, streaming answers and audio.
// ---------------------------------------------------------------- voice chat
// Record -> /api/test/asr -> /api/chat (LLM text and streamed TTS audio as one SSE stream) -> play.
// Conversation settings (see renderSet). Profiles keep them on the Spark, guests in this browser. Defaults, allowed
// values and bounds come only from the Spark (profiles.SETTINGS, CHOICES, RANGES over /api/profile/settings, me.js
// loadSettings): SETP is that load (a promise), SETC its choices and ranges.
let S={},SDEF={},SETC={choices:{},ranges:{}},SETP=null;
const BARGE={low:[0.05,6,0.8,3.5],mid:[0.03,4,0.5,2.5],high:[0.02,3,0.35,2]};   // min level, x noise floor, x own output, x room level
// The room level (TV, radio, other people) is learned while the answer plays, in the moments the Spark itself is
// quiet. A voice must stand out from it to interrupt, and the follow-up window and hands-free use it as well:
// a TV across the room is quieter than someone talking to the device (Dominik 2026-10-13, Anfrage d80a75).
const roomLevel=()=>chat.amb&&performance.now()-chat.amb.t<10000?chat.amb.v:0;
const chat={live:{busy:false,want:false,last:null},msgs:[],rec:null,stream:null,ctrl:null,ctx:null,sources:[],playEnd:0,vad:null,cancelRec:false,busy:false,turn:0};
const chatSay=x=>{$('chatstate').textContent=x;$('fabstate').textContent=x};
function chatLog(role,text){const d=document.createElement('div');d.className='msg '+(role==='user'?'user':'bot');
  d.innerHTML=role==='user'?'<div class="bubble"></div>':'<div class="av"><i></i></div><div class="bubble"></div>';
  const b=d.lastChild;if(text){if(role==='user')b.textContent=text;else md.render(b,text)}else b.classList.add('typing');$('chatlog').appendChild(d);$('chatlog').scrollTop=1e9;return b}
function audioCtx(){if(!chat.ctx)chat.ctx=new (window.AudioContext||window.webkitAudioContext)();
  if(chat.ctx.state!=='running')chat.ctx.resume().catch(()=>{});playCtx();return chat.ctx}
// Speech plays in its own context running at the TTS rate (24 kHz). In a 44.1/48 kHz context every
// streamed piece would be resampled on its own, and the seams between the pieces click.
function playCtx(){const AC=window.AudioContext||window.webkitAudioContext;
  if(!chat.pctx){try{chat.pctx=new AC({sampleRate:24000,latencyHint:'interactive'})}catch{chat.pctx=new AC()}
    chat.out=chat.pctx.createAnalyser();chat.out.fftSize=512;chat.out.connect(chat.pctx.destination);   /* the face's mouth follows this level */
    chat.gain=chat.pctx.createGain();chat.gain.connect(chat.out)}   // Stop fades out through this instead of cutting off
  if(chat.pctx.state!=='running'&&!chat.held)chat.pctx.resume().catch(()=>{});return chat.pctx}
const TAIL=120;   // 5 ms at 24 kHz
function pcmNode(ctx,f,at){const ab=ctx.createBuffer(1,f.length,24000);ab.copyToChannel(f,0);const src=ctx.createBufferSource();src.buffer=ab;src.connect(chat.gain);
  src.start(at);chat.sources.push(src);src.onended=()=>{chat.sources=chat.sources.filter(x=>x!==src)};return src}
// Audio the browser does not play (it holds back sound until the page was touched, or iOS paused
// it for a call or another app): say so instead of only showing the text, and play on the next tap.
function audioBlocked(ctx){if(ctx.state==='running'||chat.blockedHint||chat.held)return;chat.blockedHint=setTimeout(()=>{chat.blockedHint=null;
  if(ctx.state==='running'||chat.held)return;chatSay(t('Der Browser spielt gerade keinen Ton ab. Einmal tippen, dann spricht der Assistent.','The browser is not playing sound right now. Tap once and the assistant speaks.'));
  document.addEventListener('pointerdown',()=>{ctx.resume().catch(()=>{})},{once:true})},600)}
function playPcm(b64){const ctx=playCtx(),bin=atob(b64),n=bin.length>>1;if(!n)return;audioBlocked(ctx);let f=new Float32Array(n);
  for(let i=0;i<n;i++){let v=bin.charCodeAt(2*i)|(bin.charCodeAt(2*i+1)<<8);if(v>=32768)v-=65536;f[i]=v/32768}
  // The last 5 ms of every piece play as a separate, faded-out copy. If the next piece arrives before
  // that copy starts, it is cancelled and the real samples go in front of the next piece, so the
  // seam stays seamless. If the stream falls behind or ends (also when the speech engine stops in
  // the middle of a sound), the voice fades out instead of stopping on a loud sample, which clicks.
  const now=ctx.currentTime,tl=chat.tail;chat.tail=null;let faded0=!!tl;   // the piece before ended in a fade-out
  if(tl&&tl.at>now+0.02){faded0=false;try{tl.src.stop()}catch{}chat.sources=chat.sources.filter(x=>x!==tl.src);
    const j=new Float32Array(tl.data.length+n);j.set(tl.data);j.set(f,tl.data.length);f=j;chat.playEnd=tl.at}
  // after a gap (first piece, or the stream fell behind) start a little ahead and fade in, so the
  // next pieces join seamlessly and the restart does not click
  // 0.25 s head start: a reserve for when the GPU is busy with the LLM at the same time. A stall inside a
  // piece (the speech engine slower than real time, e.g. while the LLM still writes) waits longer before it
  // goes on, more after each further stall, so it stutters once instead of every second.
  const gap=chat.playEnd<=now,inside=gap&&!chat.pieceStart&&chat.firstPlay!=null;
  if(inside)chat.stalls=(chat.stalls||0)+1;chat.pieceStart=false;
  const at=gap?now+(inside?Math.min(1.5,0.4+0.4*chat.stalls):0.25):chat.playEnd;
  if(gap||faded0)for(let i=0,m=Math.min(f.length,96);i<m;i++)f[i]*=i/m;   // also right after a fade-out that already began
  if(gap&&chat.ctrl){if(chat.firstPlay==null)chat.firstPlay=at;else chat.gaps.push(at-chat.firstPlay)}   // stalls, shown under the answer
  if(chat.ctrl&&chat.blocks){chat.t0b=chat.t0b??now;chat.blocks.push(`${(n/24000).toFixed(2)}@${(now-chat.t0b).toFixed(2)}${gap&&chat.firstPlay!==at?'!':''}`)}
  const k=Math.min(TAIL,f.length),body=f.subarray(0,f.length-k),data=f.slice(f.length-k),faded=data.slice();
  for(let i=0;i<k;i++)faded[i]*=0.5+0.5*Math.cos(Math.PI*(i+1)/k);
  if(body.length)pcmNode(ctx,body,at);const tAt=at+body.length/24000;
  chat.tail={src:pcmNode(ctx,faded,tAt),at:tAt,data};chat.playEnd=tAt+k/24000}
function stopAnswer(){stopBarge();if(chat.ctrl){chat.ctrl.abort();chat.ctrl=null}
  const h=chat.held;if(h){clearTimeout(h.t);chat.held=null;chat.afterHeld=null}
  // a short fade instead of cutting the voice off mid-sound (that clicks); then full volume again
  if(chat.pctx&&chat.sources.length){const t0=chat.pctx.currentTime,g=chat.gain.gain;g.cancelScheduledValues(t0);g.setValueAtTime(g.value,t0);
    g.linearRampToValueAtTime(0,t0+0.015);g.setValueAtTime(1,t0+0.03);chat.sources.forEach(x=>{try{x.stop(t0+0.02)}catch{}})}
  chat.sources=[];chat.tail=null;chat.playEnd=0;$('chatstop').disabled=!chat.rec;if(h&&chat.pctx)chat.pctx.resume().catch(()=>{})}
// Ins Wort fallen: erst anhalten (zwischenruf.py, admin chat.barge_hold): a barge-in only pauses the answer. The speech
// context stops (the stream goes on filling it behind), the recording goes to the panel with "hold", and the panel's
// fixed words decide: "weiter" plays on where it stopped, "stopp" ends it, anything else ends it and is the question.
// Without a decision HOLD_MS after the recording ended (zwischenruf.HOLD_MAX) the answer plays on.
const HOLD_MS=4000;
function holdAnswer(){const c=chat.pctx;if(!c||c.state!=='running'||chat.held)return false;
  const h=chat.held={asked:/\?[\s"'»«“”)\]]*$/.test(chat.said||'')};   // the answer so far ends on a question: "ja" answers it
  const t0=c.currentTime,g=chat.gain.gain;g.cancelScheduledValues(t0);g.setValueAtTime(g.value,t0);g.linearRampToValueAtTime(0,t0+0.015);
  setTimeout(()=>{if(chat.held===h)c.suspend().catch(()=>{})},25);return true}
function resumeAnswer(h){if(!chat.held||(h&&chat.held!==h))return;clearTimeout(chat.held.t);chat.held=null;const c=chat.pctx;
  if(c){c.resume().catch(()=>{});const t0=c.currentTime,g=chat.gain.gain;g.cancelScheduledValues(t0);g.setValueAtTime(0,t0);g.linearRampToValueAtTime(1,t0+0.015)}
  setTalk();chatSay(t('Weiter …','Going on …'));startBarge();const f=chat.afterHeld;chat.afterHeld=null;if(f)f()}
// Still speaking until the last sample has left the speaker: currentTime is where the browser
// computes audio, the device plays it later (output latency, much more over Bluetooth). Without
// this, hands-free listening and "Bereit" started while the last syllable was still playing.
// Nothing scheduled (playEnd 0) is never "speaking": a context that is stalled near 0 s (iOS interrupted it,
// or no audio output) would otherwise count as speaking forever and hands-free would never listen again.
const playing=()=>{const c=chat.pctx;return !!c&&chat.playEnd>0&&chat.playEnd+(c.outputLatency||0)+(c.baseLatency||0)+0.08>c.currentTime};
function setTalk(){$('talklbl').textContent=chat.rec?t('Fertig','Done'):t('Sprechen','Speak');$('talk').classList.toggle('rec',!!chat.rec);$('talk').classList.toggle('ans',!chat.rec&&!!(chat.ctrl||playing()));$('chatstop').disabled=!(chat.rec||chat.ctrl||playing()||chat.asrBusy)}
function showSecure(){const port=CFG&&CFG.panel&&CFG.panel.https_port;const u=`https://${location.hostname}:${port}/`;
  $('chatsecure').style.display='block';$('chathttps').href=u;$('chathttps').textContent=port?u:t('https (im Panel unter Konfiguration einschalten)','https (enable it under Configuration)')}
async function chatTab(){if(!CFG)try{CFG=await (await api('/api/config')).json()}catch{}
  if(!window.isSecureContext)showSecure();setTalk()}
$('chatlog').dataset.empty=t('Sag etwas oder tippe unten eine Frage.','Say something or type a question below.');

// iOS Safari ends the microphone track when the page goes to the background, the screen locks, a
// call or Siri takes the audio, or another app records. A stream without a live track only records
// silence, so it is dropped and asked for again; a hands-free conversation the system cut off opens
// the microphone again as soon as the page is visible, and says so instead of going quiet.
const micLive=()=>!!chat.stream&&chat.stream.getAudioTracks().some(x=>x.readyState==='live');
const micMuted=()=>!!chat.stream&&chat.stream.getAudioTracks().some(x=>x.muted);
async function getMic(){if(micLive())return chat.stream;
  if(chat.stream){chat.stream.getTracks().forEach(x=>{try{x.stop()}catch{}});chat.stream=null}
  const s=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
  s.getAudioTracks().forEach(x=>{x.onended=()=>micLost(s)});chat.stream=s;return s}
function micLost(s){if(chat.stream!==s)return;chat.stream=null;stopBarge();
  const was=!!chat.rec||wake.on||chat.micPaused;if(chat.rec){chat.stopWhy='lost';stopListening(true)}
  if(wake.on)stopWake();
  if(was||S.hands){chat.resumeMic=!!S.hands;chatSay(t('Das System hat das Mikrofon beendet (Bildschirm gesperrt, Anruf oder andere App). ','The system ended the microphone (screen locked, a call or another app). ')+
    (S.hands||$('chatwake').checked?t('Es geht wieder an, sobald die Seite offen ist.','It comes back once the page is open again.'):t('Tippe „Sprechen“.','Tap "Speak".')))}}
function micBack(){if(document.hidden)return;
  [chat.ctx,chat.held?null:chat.pctx].forEach(c=>{if(c&&c.state!=='running'&&c.state!=='closed')c.resume().catch(()=>{})});
  let guest=true;try{guest=isGuest()}catch{}
  if(($('chatwake').checked||(window.room&&room.on))&&!wake.on&&!guest)startWake();
  if(chat.resumeMic&&S.hands&&!chat.rec&&!chat.ctrl&&!playing()&&!chat.asrBusy){chat.resumeMic=false;startListening({opened:'hands'})}}
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(chat.rec&&S.hands)chat.resumeMic=true}else setTimeout(micBack,300)});
addEventListener('pageshow',()=>setTimeout(micBack,300));
// Abbrechen heißt aus (P2): the microphone track is released as soon as nothing listens any more (no recording, no
// Ins-Wort-Fallen, no wake word, no room mode), so the browser no longer shows "microphone in use"
function releaseMic(){if(chat.rec||chat.barge||wake.on||(window.room&&room.on)||!chat.stream)return;
  const s=chat.stream;chat.stream=null;s.getTracks().forEach(x=>{x.onended=null;try{x.stop()}catch{}})}
// Stopp, a new or another conversation and a stop word end the turn for good (chat.turn): nothing still waiting (the
// end of the voice, a running recognition, the way back after the tab was hidden) opens the microphone again
function endTurn(){chat.turn++;chat.resumeMic=false;stopListening(true);stopAnswer();releaseMic();setTalk()}
const ENDE_TEXT={stopp:t('Gestoppt.','Stopped.'),tschuess:t('Tschüss!','Bye!'),notaus:t('Notaus: alles still.','Emergency stop: all quiet.')};

// Simple voice activity detection: stop after ~0.8 s of silence once speech was heard.
function startVad(o={}){const ctx=audioCtx(),src=ctx.createMediaStreamSource(chat.stream),an=ctx.createAnalyser();
  an.fftSize=1024;src.connect(an);const buf=new Float32Array(an.fftSize);let floor=o.floor||0.01,heard=o.speaking?300:0,quiet=0,last=performance.now(),paused=false,lastSnap=last;
  let t0=o.floor?last-300:last,held=0;   // after a barge-in the room noise is already known and the user is talking
  const amb=o.follow||o.opened==='hands'?roomLevel()*2:0;   // opened by itself: a voice above the TV, not the TV
  const iv=setInterval(()=>{an.getFloatTimeDomainData(buf);let e=0;for(const v of buf)e+=v*v;const rms=Math.sqrt(e/buf.length);
    const now=performance.now(),dt=now-last;last=now;
    if(ctx.state!=='running'||micMuted()){t0+=dt;held+=dt;chat.micPaused=true;if(ctx.state!=='running')ctx.resume().catch(()=>{});
      if(held>1000&&held-dt<=1000)chatSay(t('Das System hält das Mikrofon gerade an …','The system is holding the microphone …'));
      if(held>30000){chat.stopWhy='lost';chat.resumeMic=!!S.hands;stopListening(true);
        chatSay(t('Das System gibt das Mikrofon nicht frei. Tippe „Sprechen“.','The system does not release the microphone. Tap "Speak".'))}return}
    if(held){held=0;chat.micPaused=false;chatSay(t('Ich höre zu …','Listening …'))}
    if(now-t0<300){floor=Math.max(floor*0.8,rms);chat.floor=floor;return}   // learn the room noise first
    chat.micLevel=Math.min(1,Math.max(0,rms-floor)*12);if(!S.auto)return;
    if(rms>Math.max(0.015,floor*2.5,amb)){heard+=dt;quiet=0;chat.lastVoice=now}else quiet+=dt;
    if(heard>200&&(S.live||S.turn)){   // transcript every ~1.2 s (live view), and once at each pause
      if(quiet>=250){if(!paused){paused=true;liveSnap(true)}}
      else{paused=false;chat.turnWait=null;if(S.live&&now-lastSnap>1200){lastSnap=now;liveSnap()}}}
    if(heard>200&&quiet>(chat.turnWait||800))stopListening(false);
    else if(!heard&&now-t0>(o.follow?o.follow*1000:8000)){chat.stopWhy='quiet';stopListening(true)}                 // nobody spoke
    else if(now-t0>60000)stopListening(false)},50);
  chat.vad={iv,src}}
function stopVad(){chat.micLevel=0;chat.micPaused=false;if(chat.vad){clearInterval(chat.vad.iv);try{chat.vad.src.disconnect()}catch{}chat.vad=null}}

// priority for people (stufe.py): a profile with Vorrang says "recording starts" before it is sent
let VOR_ON=false;
function vorSpricht(){if(PROFILE&&VOR_ON)api('/api/vorrang/spricht',{method:'POST'}).catch(()=>{})}
async function startListening(o={}){stopBarge();if(!o.held){stopAnswer();chat.turn++}chat.turnWait=null;chat.stopWhy=null;chat.resumeMic=false;
  if(!window.isSecureContext||!navigator.mediaDevices){showSecure();chatSay(t('Mikrofon braucht https, siehe Hinweis oben.','The microphone needs https, see the note above.'));return}
  try{await getMic()}
  catch(e){chatSay(micError(e));return}
  const mime=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg'].find(m=>window.MediaRecorder&&MediaRecorder.isTypeSupported(m))||'';
  const rec=o.rec||new MediaRecorder(chat.stream,mime?{mimeType:mime}:{}),parts=o.parts||[];
  // how the microphone opened (fremdstimme.py): by itself after an answer it takes only a known voice, never the TV
  rec.opened=o.opened||(o.speaking?'barge':o.follow?'follow':'');
  rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};chat.parts=parts;chat.live.last=null;chat.lastVoice=o.speaking?performance.now():null;
  rec.onstop=()=>{stopVad();chat.rec=null;setTalk();const cancel=chat.cancelRec;chat.cancelRec=false;rec.endVoice=chat.lastVoice||0;turnDone(rec);
    const why=chat.stopWhy;chat.stopWhy=null;
    if(cancel&&chat.held){clearLive();resumeAnswer(chat.held);return}   // nothing to decide: the answer plays on
    if(chat.held){const h=chat.held;h.t=setTimeout(()=>resumeAnswer(h),HOLD_MS)}
    if(cancel){clearLive();if(why==='quiet')releaseMic();if(why!=='lost')chatSay(why==='quiet'&&S.hands?t('Nichts gehört, Mikrofon aus. Tippe „Sprechen“ oder sag „Hey Spark“.','Heard nothing, microphone off. Tap "Speak" or say "Hey Spark".'):t('Bereit.','Ready.'));return}
    transcribe(new Blob(parts,{type:rec.mimeType||'audio/webm'}),performance.now(),rec,rec.opened)};
  if(rec.state==='inactive')rec.start();chat.rec=rec;setTalk();vorSpricht();chatSay(o.held?t('Angehalten, ich höre zu …','Paused, listening …'):o.speaking?t('Unterbrochen, ich höre zu …','Interrupted, listening …'):o.follow?t('Noch eine Frage? Ich höre kurz zu …','Anything else? Listening briefly …'):t('Ich höre zu …','Listening …'));startVad(o)}
// Barge-in: while the answer plays, the microphone keeps listening (the browser's echo
// cancellation removes most of the assistant's own voice). A recorder starts at the first sign of
// speech so the beginning is not lost; if the speech holds for 250 ms the answer stops and that
// recording becomes the next question, otherwise it is thrown away.
function startBarge(){if(chat.barge||!micLive()||!S.barge||(window.room&&room.speaking))return;   // room mode listens for "Stopp" itself
  const ctx=audioCtx(),src=ctx.createMediaStreamSource(chat.stream),an=ctx.createAnalyser();an.fftSize=1024;src.connect(an);
  const buf=new Float32Array(an.fftSize),ob=new Float32Array(chat.out.fftSize),floor=Math.max(chat.floor||0.01,0.005);
  const mime=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg'].find(m=>window.MediaRecorder&&MediaRecorder.isTypeSupported(m))||'';
  let voiced=0,pre=null,parts=[],last=performance.now(),outHold=0,amb=roomLevel();
  const rms=(a,b)=>{a.getFloatTimeDomainData(b);let e=0;for(const v of b)e+=v*v;return Math.sqrt(e/b.length)};
  const iv=setInterval(()=>{const now=performance.now(),dt=now-last;last=now;
    if(!playing()&&!chat.ctrl){stopBarge();return}
    // the speaker and the room still carry the voice a moment after the output level drops (end of a
    // word or sentence): a slowly falling peak keeps that echo from counting as an interruption
    const m=rms(an,buf),out=outHold=Math.max(rms(chat.out,ob),outHold*0.85),b=BARGE[S.barge_level]||BARGE.mid,thr=Math.max(b[0],floor*b[1],out*b[2]);
    chat.micLevel=Math.min(1,Math.max(0,m-floor)*12);
    const gate=Math.max(thr*0.7,amb*b[3]);
    if(out<0.004&&m<=gate){amb=amb?amb*0.97+m*0.03:m;chat.amb={v:amb,t:now}}   // the room while the Spark is quiet
    if(m>gate){voiced+=dt;
      if(!pre){parts=[];pre=new MediaRecorder(chat.stream,mime?{mimeType:mime}:{});pre.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};pre.start()}}
    else{voiced=Math.max(0,voiced-dt*0.5);if(pre&&voiced===0){pre.onstop=null;try{pre.stop()}catch{}pre=null}}
    if(voiced>=250&&m>Math.max(thr*0.5,amb*b[3]*0.8)){const rec=pre;pre=null;stopBarge();
      startListening({rec,parts,floor,speaking:true,held:!!(ALLOW.barge_hold&&holdAnswer())})}},40);
  chat.barge={iv,src,stopPre:()=>{if(pre){pre.onstop=null;try{pre.stop()}catch{}pre=null}}}}
function stopBarge(){if(chat.barge){clearInterval(chat.barge.iv);try{chat.barge.src.disconnect()}catch{}chat.barge.stopPre();chat.barge=null;if(!chat.rec)chat.micLevel=0}}
function stopListening(cancel){if(chat.rec&&chat.rec.state!=='inactive'){chat.cancelRec=!!cancel;chat.rec.stop()}}

// The recording is sent as 16 kHz mono WAV: every ASR backend reads it, whatever the browser recorded.
async function toWav(blob,rate=16000){const raw=await audioCtx().decodeAudioData(await blob.arrayBuffer());
  const n=Math.max(1,Math.ceil(raw.duration*rate)),off=new OfflineAudioContext(1,n,rate),src=off.createBufferSource();
  src.buffer=raw;src.connect(off.destination);src.start();const pcm=(await off.startRendering()).getChannelData(0);
  const buf=new ArrayBuffer(44+pcm.length*2),v=new DataView(buf),w=(o,x)=>{for(let i=0;i<x.length;i++)v.setUint8(o+i,x.charCodeAt(i))};
  w(0,'RIFF');v.setUint32(4,36+pcm.length*2,true);w(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);
  v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);w(36,'data');v.setUint32(40,pcm.length*2,true);
  for(let i=0;i<pcm.length;i++)v.setInt16(44+2*i,Math.max(-1,Math.min(1,pcm[i]))*32767,true);
  return new Blob([buf],{type:'audio/wav'})}
async function transcribe(blob,tEnd,rec,opened){chat.asrBusy=true;setTalk();try{await transcribe2(blob,tEnd,rec,opened)}finally{chat.asrBusy=false;setTalk()}}
async function asrText(blob,opened,held,turn,pause){
  let file=blob,name='frage.'+(blob.type.includes('mp4')?'m4a':blob.type.includes('ogg')?'ogg':'webm');
  try{file=await toWav(blob);name='frage.wav'}catch{}            // fall back to the original recording
  const fd=new FormData();fd.append('file',file,name);fd.append('language',(CFG&&CFG.asr.default_language)||'auto');if(opened)fd.append('opened',opened);
  if(held){fd.append('hold','1');if(held.asked)fd.append('asked','1')}
  if(turn)fd.append('turn','1');if(pause)fd.append('pause','1');if(chat.turnOut&&chat.turnOut.length)fd.append('turns',chat.turnOut.splice(0,8).join(','));
  const d=await (await api('/api/test/asr',{method:'POST',body:fd})).json();
  // recognized voice: a signed one-time token the chat request sends back, kept with its own text
  return {text:(d.text||'').trim(),speaker:d.speaker||null,ignored:d.ignored||'',turn:d.turn||''}}
// Satzende am Tonfall (satzende.py, only measuring): each measured pause is reported with the next recording, as
// what the word list said there and whether the voice went on after it; numbers only, never the words
function turnNote(rec,id,x,at){(rec.turns=rec.turns||[]).push({id,st:turnState(x),at});if(rec.endVoice!=null)turnDone(rec)}
function turnDone(rec){for(const p of rec.turns||[])(chat.turnOut=chat.turnOut||[]).push(p.id+':'+({done:'fertig',open:'offen'}[p.st]||'neutral')+':'+(rec.endVoice>p.at?1:0));
  rec.turns=[];if(chat.turnOut&&chat.turnOut.length>8)chat.turnOut.splice(0,chat.turnOut.length-8)}
async function transcribe2(blob,tEnd,rec,opened){const h=opened==='barge'?chat.held:null,g=chat.turn;chatSay(t('Erkenne Sprache …','Transcribing …'));
  // a live snapshot taken after the last voiced moment already holds the whole question
  const last=chat.live.last;chat.live.last=null;let r=null;
  if(!h&&last&&last.rec===rec&&chat.lastVoice!=null&&last.at>chat.lastVoice+150)r=await last.p;
  clearLive();
  if(!r)try{r=await asrText(blob,opened,h)}catch(e){if(g!==chat.turn)return;if(h){resumeAnswer(h);return}chatSay(errText(e instanceof TypeError?'net':/asr_down|unreachable/.test(errRaw(e))?'asr_down':/loading/.test(errRaw(e))?'asr_loading':'asr_error',e.message));return}
  if(g!==chat.turn){releaseMic();return}   // Stopp (or a new recording) while it was recognized: this question is never asked
  // the Spark's own voice (another device answering, echo.py) counts as silence
  // silence, a click or the chime that came back as "Ja"/"Okay" (stille.py) is no question either
  if(h){if(chat.held!==h)return;   // decided meanwhile: played on after HOLD_MS, or "Stopp" was tapped
    const b=r.barge||(r.text?'frage':'weiter');   // without the panel's word (switched off meanwhile): as before
    if(b==='weiter'){resumeAnswer(h);return}
    stopAnswer();if(b==='stopp'){setTalk();chatSay(t('Gestoppt.','Stopped.'));return}}
  if(!r.text){chatSay(/foreign/.test(r.ignored)?t('Fremde Stimme überhört, zum Beispiel vom Fernseher.','Ignored a voice that is not yours, for example from the TV.'):/own|pause/.test(r.ignored)?t('Eigene Stimme überhört.','Ignored my own voice.'):r.ignored?t('Nichts gehört.','Heard nothing.'):t('Nichts verstanden.','Did not catch that.'));return}
  chat.asrBusy=false;chat.nextSpoken=true;ask(r.text,(performance.now()-tEnd)/1000,r.speaker)}
// Live transcript: the recording so far is transcribed about every second and shown as a pale
// bubble. requestData() flushes the recorder first so the snapshot holds the last moments too.
function liveSnap(pause){const rec=chat.rec,parts=chat.parts;if(!rec||rec.state!=='recording')return;
  if(chat.live.busy){chat.live.want=true;chat.live.pause=chat.live.pause||pause;return}
  chat.live.busy=true;chat.live.want=false;pause=pause||chat.live.pause;chat.live.pause=false;let started=false;
  const go=()=>{if(started)return;started=true;const at=performance.now(),n=parts.length,tt=pause&&ALLOW.turn_tone;
    const p=asrText(new Blob(parts.slice(0,n),{type:rec.mimeType||'audio/webm'}),rec.opened,null,tt,pause)
      .then(r=>{const x=r.text;if(tt&&r.turn)turnNote(rec,r.turn,x,at);if(chat.rec===rec&&x){if(S.live)showLive(x);if(pause&&S.turn)turnCheck(x,at,rec,r.ton)}return r}).catch(()=>null)
      .finally(()=>{chat.live.busy=false;if(chat.live.want&&chat.rec===rec)liveSnap()});
    chat.live.last={at,p,rec}};
  rec.addEventListener('dataavailable',go,{once:true});try{rec.requestData()}catch{go()}setTimeout(go,400)}
// Natural turn-taking: the pause transcript tells whether the sentence is finished. A finished
// one ends the turn right away (its transcript becomes the question, no second recognition);
// one that stops on "und", "weil", "ähm", a comma ... gets up to 2 s to go on.
const OPEN_WORDS=new Set(('und oder aber denn weil dass ob wenn falls obwohl sondern sowie bzw beziehungsweise entweder weder sowohl '+
  'ein eine einen einem einer eines mein meine meinen meinem meiner dein deine deinen deinem deiner sein seine seinen seinem '+
  'unser unsere unseren dem den des im ins zum zur für von vom bei beim über unter zwischen gegen ohne bis wegen während '+
  'äh ähm ehm öhm hm mhm also halt sozusagen quasi '+
  'and or but because that if when whether although unless than the a my your our their to of for with from at about into '+
  'um uh uhm er erm like which who whose').split(' '));
function turnState(x){const s=String(x).trim().replace(/["'»«“”„)\]]+$/u,'');if(!s)return '';
  const w=(s.match(/[\p{L}\p{N}]+(?=[^\p{L}\p{N}]*$)/u)||[''])[0].toLowerCase();
  if(OPEN_WORDS.has(w)||/(,|;|:|-|–|\.\.\.|…)$/.test(s))return 'open';
  return /[.?!]$/.test(s)?'done':''}
// Satzende am Tonfall nutzen (satzende.py B2, ton from the panel only with chat.turn_tone_use): a turn without a sign in
// its words ends at once when it sounds finished; one that ends on a full stop but sounds unfinished gets OPEN_MS more
const OPEN_MS=1500;
function turnCheck(x,at,rec,ton){if(chat.rec!==rec||(chat.lastVoice||0)>at)return;   // talking again meanwhile
  const st=turnState(x);
  if(st==='done'&&ton==='offen'){chat.turnWait=OPEN_MS;return}
  if(st==='done'||(st===''&&ton==='fertig'))stopListening(false);else if(st==='open')chat.turnWait=2000}
function showLive(x){if(!chat.liveEl){chat.liveEl=chatLog('user',x);chat.liveEl.classList.add('live')}else chat.liveEl.textContent=x;$('chatlog').scrollTop=1e9}
function clearLive(){if(chat.liveEl){chat.liveEl.parentNode.remove();chat.liveEl=null}}

// Errors in plain words; the admin also sees the technical detail.
const ERRS={llm_auth:t('Das Sprachmodell lehnt den Schlüssel ab. Unter Einstellungen → Sprachmodell den Schlüssel prüfen (beim eigenen Sprachmodell bleibt er leer).','The language model rejects the key. Check the key under Settings → Language model (with the own language model it stays empty).'),
  llm_down:t('Das Sprachmodell läuft gerade nicht oder startet noch. Bitte gleich noch einmal versuchen.','The language model is not running or still starting. Please try again in a moment.'),
  llm_slow:t('Das Sprachmodell antwortet gerade nicht rechtzeitig, es ist wohl stark beschäftigt.','The language model does not answer in time; it is probably very busy.'),
  llm_model:t('Das eingestellte Sprachmodell gibt es nicht. Einstellungen → Sprachmodell prüfen.','The configured language model does not exist. Check Settings → Language model.'),
  llm_error:t('Das Sprachmodell hat einen Fehler gemeldet.','The language model reported an error.'),
  tts_down:t('Die Sprachausgabe läuft gerade nicht, deshalb nur als Text.','Speech output is not running, so text only.'),
  tts_loading:t('Die Sprachausgabe lädt noch, deshalb nur als Text.','Speech output is still loading, so text only.'),
  tts_error:t('Die Sprachausgabe hatte einen Fehler, deshalb nur als Text.','Speech output had an error, so text only.'),
  asr_down:t('Die Spracherkennung läuft gerade nicht. Du kannst die Frage auch tippen.','Speech recognition is not running. You can also type the question.'),
  asr_loading:t('Die Spracherkennung lädt noch. Bitte gleich noch einmal oder tippen.','Speech recognition is still loading. Try again in a moment or type.'),
  asr_error:t('Die Spracherkennung hatte einen Fehler.','Speech recognition had an error.'),
  net:t('Keine Verbindung zum Spark. Ist das Netz weg?','No connection to the Spark. Is the network down?')};
function errText(code,msg){const plain=ERRS[code];if(!plain)return msg||t('Unbekannter Fehler.','Unknown error.');
  return plain+(typeof ADMIN!=='undefined'&&ADMIN&&msg&&code!=='net'?' ('+String(msg).slice(0,160)+')':'')}
async function ask(text,asrS,spk){const spoken=!!chat.nextSpoken;chat.nextSpoken=false;const recheck=!!chat.nextRecheck;chat.nextRecheck=false;
  if(S.daily&&chat.cid&&!chat.picked){const c=convos.load().find(x=>x.id===chat.cid);if(c&&c.updated<today0())openConvo(null)}   // past midnight
const pids=typeof picIds==='function'?picIds():[],thumbs=pids.length?picThumbs():[];   // attached pictures (pics.js)
const ub=chatLog('user',text);const um={role:'user',content:text};
  if(thumbs.length){const w=document.createElement('div');w.className='picrow';w.innerHTML=thumbs.map(u=>`<img alt="" src="${esc(u)}">`).join('');ub.appendChild(w)}chat.msgs.push(um);deletable(ub,um);let foreign=false,ttsErr=false,mailUsed=false,outsideUsed=false,screenUsed=false,why=null;
  // the conversation is named from its first question on, so the panel's own question (klaeren.py) is answered in the same one
  if(!chat.cid)chat.cid=Date.now().toString(36);
  // this turn and its conversation: Stopp or another conversation opened meanwhile never reopens the microphone, and
  // the answer goes into the conversation it was asked in (A-H1), never into the one open now
  const g=chat.turn;let msgs=chat.msgs,cid=chat.cid,ended='';
  const el=chatLog('assistant','');$('fabtext').textContent='';
  // shown formatted while it streams (md.js), at most once per frame; the small answer line gets the plain text
  let drawn=null,frame=0;const draw=()=>{frame=0;md.render(el,drawn);$('fabtext').textContent=md.plain(drawn);$('chatlog').scrollTop=1e9};
  const show=(x,now)=>{drawn=x;if(now){if(frame)cancelAnimationFrame(frame);draw()}else if(!frame)frame=requestAnimationFrame(draw)};let full='',llmS=null,audioS=null,ackS=null,err='';const searches=[],sources=[],mems=[],gms=[],docs=[],drefs=[],hcards=[],mkcards=[],chcards=[],blcards=[],steps=[],confirms=[],gotos=[];let rateId='',rpaId='',prId='',wbId='',more=null,herk=null;const moreTool=typeof moreTake==='function'?moreTake(text):undefined;if(typeof moreStartGone==='function')moreStartGone();
  const ctrl=new AbortController();chat.ctrl=ctrl;chat.said='';chat.firstPlay=null;chat.gaps=[];chat.blocks=[];chat.t0b=null;chat.stalls=0;chat.pieceStart=true;setTalk();chatSay(t('Antwort kommt …','Answer coming …'));
  try{const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},signal:ctrl.signal,
      body:JSON.stringify({speak:voiceOn()?undefined:false,messages:chat.msgs.slice(-20).map(m=>({role:m.role,content:m.content,...(m.mail?{mail:true}:{}),...(m.outside?{outside:true}:{}),...(m.screen?{screen:true}:{})})),tab:TAB,tz:(()=>{try{return Intl.DateTimeFormat().resolvedOptions().timeZone}catch{return ''}})(),voice:PROFILE&&S.voice||undefined,speed:S.speed,length:S.length,convo:chat.cid||undefined,spoken:spoken||undefined,speaker:spk&&spk.token||undefined,images:pids.length?pids:undefined,page:typeof hilfeNow==='function'?hilfeNow():undefined,focus:typeof hilfeFocusTake==='function'?hilfeFocusTake():undefined,view:document.body.classList.contains('appview')?'app':undefined,more:moreTool,mappe:window.MP_CHAT&&MP_CHAT.id||undefined,recheck:recheck||undefined})});
    const rd=r.body.getReader(),dec=new TextDecoder();let buf='';
    for(;;){const{value,done}=await rd.read();if(done)break;buf+=dec.decode(value,{stream:true});let i;
      while((i=buf.indexOf('\n\n'))>=0){const line=buf.slice(0,i).split('\n').find(l=>l.startsWith('data:'));buf=buf.slice(i+2);if(!line)continue;
        const ev=JSON.parse(line.slice(5));faceEvent(ev);
        if(ev.type==='text'){full+=ev.delta;chat.said=full;el.classList.remove('typing');show(full)}
        else if(ev.type==='tts_request'){chat.pieceStart=true;chat.blocks.push('| '+ev.chars+t(' Zeichen:',' chars:'))}
        else if(ev.type==='audio'){playPcm(ev.audio);if(chat.pctx.state==='running')chatSay(t('Spricht …','Speaking …'));startBarge()}
        else if(ev.type==='retract'){full=full.slice(0,full.length-ev.drop);show(full)}
        else if(ev.type==='truncated'){full=full.slice(0,full.length-ev.drop).trimEnd();show(full+' … '+t('(Längenlimit erreicht: Konfiguration → Assistent → Max. Tokens)','(length limit reached: Configuration → Assistant → Max. tokens)'),true)}
        else if(ev.type==='search'){chatSay(t('Suche im Netz: ','Searching the web: ')+ev.query);searches.push(ev.query)}
        else if(ev.type==='sources'){sources.push(...ev.items)}
        else if(ev.type==='proposal'){mems.push(t('Vorschlag: ','Proposal: ')+ev.text)}
        else if(ev.type==='mail'){mailUsed=true;chatSay(t('Lese deine E-Mails …','Reading your e-mail …'))}
        else if(ev.type==='outside'){outsideUsed=true}
        else if(ev.type==='screen'){screenUsed=true;outsideUsed=true}  // described screen: shown here, never stored (profiles.SCREEN_NOTE)
        else if(ev.type==='calendar'){chatSay(t('Schaue in deinen Kalender …','Checking your calendar …'))}
        else if(ev.type==='briefing'){chatSay(t('Stelle dein Tagesbriefing zusammen …','Putting your daily briefing together …'))}
        else if(ev.type==='home'){chatSay(t('Smart Home: ','Smart home: ')+ev.command)}
        else if(ev.type==='home_done'){mems.push(t('Smart Home: ','Smart home: ')+(ev.ok?'':t('nicht geklappt · ','failed · '))+(ev.targets&&ev.targets.length?ev.targets.join(', ')+': ':'')+ev.text)}
        else if(ev.type==='historysearch'){chatSay(t('Schaue in früheren Gesprächen nach …','Looking through earlier conversations …'))}
        else if(ev.type==='docsearch'){chatSay(t('Suche in deinen Dokumenten: ','Searching your documents: ')+ev.query)}
        else if(ev.type==='docsources'){for(const n of ev.items)if(!docs.includes(n))docs.push(n);for(const r of (ev.refs||[]))if(!drefs.some(x=>x.id===r.id&&x.page===r.page))drefs.push(r)}
        else if(ev.type==='speaker'){const w=document.createElement('div');w.className='who';foreign=!!ev.foreign;
          w.append(icNode('mic'),' '+ev.name+(foreign?t(' · nicht in diesem Verlauf gespeichert',' · not kept in this history'):''));ub.parentNode.appendChild(w)}
        else if(ev.type==='why'){why=ev}
        else if(ev.type==='hilfe'){hcards.push(ev.card)}
        else if(ev.type==='docmake'){mkcards.push(ev.card)}
        else if(ev.type==='bild'||ev.type==='musik'){blcards.push(ev)}   // a picture or a song made for this answer (bilder.js, musik.js)
        else if(ev.type==='choice'){chcards.push(ev)}   // the panel asks which one (klaeren.py)
        else if(ev.type==='thema'){const n=topicTurn(ev,msgs,um,ub);if(n){msgs=n.msgs;cid=n.cid}}   // Gespräche nach Thema (gespraechsthema.py)
        else if(ev.type==='step'){steps.push(ev)}   // Ablauf zeigen (ablauf.py): tool name, ok and time, never what it found
        else if(ev.type==='confirm'){confirms.push(ev)}   // Freigabe-Karte: a proposal of this answer waits for "Ja"
        else if(ev.type==='goto'){if(!gotos.some(x=>x.to===ev.to&&x.day===ev.day&&x.id===ev.id)&&gotos.length<3)gotos.push(ev)}   // Kalender or E-Mail page of what the answer read
        else if(ev.type==='anruf'){if(window.anFromAssistant)setTimeout(()=>anFromAssistant(ev),1500)}   // Anrufe per Assistent (rufen.py): after the yes
        else if(ev.type==='waehlen'){const n=String(ev.number||'');   // „übers Telefon“: only inside the Android app, the phone app dials after a tap
          if(/SparkAndroid\//.test(navigator.userAgent)&&/^\+?[0-9][0-9 \/()\-]{2,28}$/.test(n))location.href='tel:'+n.replace(/[^0-9+]/g,'')}
        else if(ev.type==='herkunft'){herk=ev}   // Herkunft (lokal.herkunft): kinds and numbers only, and maybe the chip „Auch im Internet suchen“
        else if(ev.type==='rate'){rateId=ev.id}
        else if(ev.type==='melden'){rpaId=ev.id}   // „Melden“ under this answer (meldung.py, melden.js)
        else if(ev.type==='pruef'){prId=ev.id}   // „Nicht belegt“: the background check's result, asked once (systemone.py)
        else if(ev.type==='wbuch'){wbId=ev.id}
        else if(ev.type==='more'){more=ev}   // the panel's sentences under the answer (saetze.js)   // thumbs for this answer (faelle.py, bewerten.js)
        else if(ev.type==='reminder'){rem.event(ev);mems.push(ev.action==='set'?t('Erinnerung: ','Reminder: ')+rem.when(ev.item.due)+' '+ev.item.text:t('Erinnerung gelöscht','Reminder cancelled'))}
        else if(ev.type==='memory'){if(ev.action==='saved'&&ev.id&&window.gmChips&&gms.length<3)gms.push(ev);else mems.push((ev.action==='saved'?t('Gemerkt: ','Remembered: '):t('Vergessen: ','Forgotten: '))+ev.text)}   // Gemerkt-Hinweis (gemerkt.js): a chip with Rückgängig
        else if(ev.type==='search_error'){chatSay(t('Websuche fehlgeschlagen: ','Web search failed: ')+ev.message)}
        else if(ev.type==='timing'){if(ev.llm_first_token!=null)llmS=ev.llm_first_token;if(ev.first_audio!=null)audioS=ev.first_audio;if(ev.first_ack!=null)ackS=ev.first_ack}
        else if(ev.type==='ende'){ended=ENDE_TEXT[ev.art]?ev.art:'stopp'}   // a stop word or Notaus (stoppwort.py, laufend.py): over
        else if(ev.type==='error'){if(!err)err=errText(ev.code,ev.message);if(/^tts/.test(ev.code||''))ttsErr=true}}}}
  catch(e){if(e.name!=='AbortError')err=e instanceof TypeError&&!pids.length&&offlineQueue(text,cid)?t('Keine Verbindung zum Spark. Die Frage geht raus, sobald er wieder antwortet.','No connection to the Spark. The question goes out once it answers again.'):errText(e instanceof TypeError?'net':'',e.message);if(pids.length&&/picture is gone/.test(errRaw(e)))picsGone()}
  const aborted=ctrl.signal.aborted;if(chat.ctrl===ctrl)chat.ctrl=null;if(frame)show(drawn,true);
  const moved=chat.msgs!==msgs,drop=()=>{const i=msgs.lastIndexOf(um);if(i>=0)msgs.splice(i,1)};
  if(ended){drop();el.classList.remove('typing');if(chat.queue.length){chat.qHeld=true;chatQueueDraw()}el.textContent=ENDE_TEXT[ended];   // nothing kept, nothing asked again
    if(!moved)chatSay(ENDE_TEXT[ended]);if(g===chat.turn)endTurn();return}
  const att=attOf(searches,sources,docs,drefs,mkcards,blcards);   // what stands under the answer, kept with it
  // another person's voice: the exchange is theirs, so it stays out of this browser's history and context
  if(foreign)drop();
  else if(full.trim()){msgs.push({role:'assistant',content:full.trim(),...(mailUsed?{mail:true}:outsideUsed?{outside:true}:{}),...(screenUsed?{screen:true}:{}),...(att.length?{att}:{}),...(gms.length?{mem:gms.map(x=>({id:x.id,rev:x.rev}))}:{})});if(!moved)deletable(el,msgs.at(-1))}else drop();
  if(moved){saveOther(cid,msgs,!foreign&&full.trim()?[um,msgs.at(-1)]:[]);return}   // the page shows another conversation now
  saveConvo();
  el.classList.remove('typing');if(!full.trim())el.textContent=aborted?t('(abgebrochen)','(cancelled)'):'–';
  attRender(el,att,true);
  // Ruhige Antworten (Dominik 2026-11-14): what the answer used stands in one grey line (tools, origin), the actions
  // (thumbs, read again …) in one row that shows on pointing at the answer (on a phone after a tap), rare ones behind „⋯“
  const ml=document.createElement('div');ml.className='mline';if(steps.length)ml.appendChild(stepsFold(steps));
  const acts=document.createElement('div'),extra=[];acts.className='macts';
  const actBtn=(label,go)=>{const b=document.createElement('button');b.type='button';b.className='b picsave';b.textContent=label;b.onclick=()=>go(b);extra.push(b)};   // only on a click
  if(mems.length){const d=document.createElement('div');d.className='mem';d.textContent=mems.join(' · ');el.appendChild(d)}
  if(gms.length&&!foreign)el.appendChild(gmChips(gms));
  if(why)el.appendChild(whyNote(why));
  if(typeof hilfeCard==='function')for(const c of hcards)el.appendChild(hilfeCard(c));
  if(typeof mkCard==='function')for(const c of mkcards)el.appendChild(mkCard(c));
  for(const c of blcards){if(c.type==='musik'){if(typeof musikCard==='function')el.appendChild(musikCard(c))}else if(typeof bildCard==='function')el.appendChild(bildCard(c))}
  if(!err)for(const c of chcards)el.appendChild(choiceCard(c));
  if(!err&&!foreign)for(const c of confirms)el.appendChild(c.vg&&window.vgAttach?vgAttach(c.vg,confirmCard(c)):confirmCard(c));   // Alles Offene: the proposal's card
  if(!err&&!foreign&&full.trim()){const g=gotoCard(gotos);if(g)el.appendChild(g)}
  if(more&&full.trim()&&!err&&!foreign&&typeof moreRow==='function')el.appendChild(moreRow(more));
  let hw=null;if(herk&&!err&&!foreign&&full.trim()){hw=herkunftRow(herk);const p=hw.querySelector('.mem');if(p)ml.appendChild(p)}
  if(ml.children.length)el.appendChild(ml);if(hw&&hw.children.length)el.appendChild(hw);   // „Auch im Internet suchen“ stays a chip
  if(rateId&&full.trim()&&!err&&typeof rateBar==='function')acts.appendChild(rateBar(rateId));
  if(rpaId&&full.trim()&&!err&&typeof rpAnswerBar==='function')extra.push(rpAnswerBar(rpaId));
  if(prId&&full.trim()&&!err)pruefWatch(el,prId,text);
  if(typeof hilfeFabCards==='function')hilfeFabCards(hcards);
  if(pids.length&&full.trim()&&PROFILE&&!err)actBtn(t('In „Meine Dokumente“ speichern','Store under "My documents"'),b=>picSave(full.trim(),b));
  if(pids.length&&full.trim()&&PROFILE&&!err&&ALLOW.docpics){const ids=pids.slice();actBtn(t('Bild in „Meine Dokumente“','Picture to "My documents"'),b=>picKeep(ids,b))}   // the picture itself, read by the model later
  if(wbId&&full.trim()&&!err&&typeof wbFile==='function')actBtn(t('Ins Wissensbuch','To the knowledge book'),b=>wbFile(wbId,b));   // Wissensbuch: only the click files it
  if(full.trim()&&PROFILE&&!err&&RMSEND_ON&&typeof rmSend==='function')actBtn(t('Aufs reMarkable','To the reMarkable'),b=>rmSend(full.trim(),b));
  actsRow(el,acts,extra);
  const f=v=>v==null?'–':v.toFixed(2)+' s';
  const chip=(k,v,hi)=>`<span class="chip${hi?' hi':''}">${k} <b>${f(v)}</b></span>`;
  $('chattiming').innerHTML=(asrS!=null?chip(t('Spracherkennung','Recognition'),asrS):'')+chip(t('LLM erstes Wort','LLM first word'),llmS)+(ackS!=null?chip(t('erste Rückmeldung','first acknowledgement'),ackS):'')+chip(t('erster Ton','first audio'),audioS)+
    (asrS!=null&&audioS!=null?chip(t('hörbar nach','audible after'),asrS+audioS,true):'')+
    (chat.gaps.length?`<span class="chip" title="${t('Die Sprachausgabe kam nicht schnell genug nach','Speech output fell behind')}">${t('Aussetzer bei','stalls at')} <b>${chat.gaps.map(x=>x.toFixed(1)+' s').join(', ')}</b></span>`+
      `<div class="blocks">${t('Tonblöcke (Länge@Ankunft, ! = Aussetzer)','Audio blocks (length@arrival, ! = stall)')}: ${esc(chat.blocks.join(' '))}</div>`:'');
  if(err){const d=document.createElement('div');d.className='err';d.textContent=err;el.appendChild(d);$('chatlog').scrollTop=1e9}
  if(err&&!(ttsErr&&full.trim())){chat.errAt=performance.now();chatSay(err);setTalk();releaseMic();return}
  if(aborted){setTalk();return}
  const done=async()=>{while(playing()&&!chat.ctrl&&!chat.rec&&!chat.held&&g===chat.turn)await new Promise(res=>setTimeout(res,100));   // wait until it has finished speaking
    if(g!==chat.turn)return;   // Stopp while the voice still played (the stream was done): never listens again
    setTalk();if(chat.held&&!chat.ctrl){chat.afterHeld=done;return}   // paused: once it plays on, the end comes after it
    if(chat.ctrl||chat.rec||chat.held)return;
    chatSay(t('Bereit.','Ready.'));if(S.hands)startListening({opened:'hands'});else if(spoken&&followSecs())startListening({follow:followSecs()});else releaseMic()};
  await done()}
// the row of actions under an answer: the thumbs in front, the rare ones (Melden, reMarkable, Wissensbuch, Dokumente)
// behind „⋯“ in the same row; nothing below moves when it opens (the row only grows to the side, then wraps)
function actsRow(el,acts,extra){if(extra.length){const x=document.createElement('span');x.className='mx';x.append(...extra);
    const b=document.createElement('button');b.type='button';b.className='b rb mmore';b.title=t('Mehr','More');b.setAttribute('aria-label',t('Mehr','More'));
    b.setAttribute('aria-expanded','false');b.innerHTML=ic('more');b.onclick=()=>b.setAttribute('aria-expanded',String(acts.classList.toggle('open')));acts.append(b,x)}
  if(acts.children.length)el.appendChild(acts)}
// Ablauf zeigen (ablauf.py): the tools of this answer, folded: „3 Werkzeuge benutzt · 2,1 s“, open: ✓ or the warning symbol, name and time
function stepsFold(steps){const d=document.createElement('details');d.className='steps';const s=document.createElement('summary');
  const sec=x=>(x/1000).toLocaleString(L==='en'?'en':'de',{maximumFractionDigits:1})+' s',all=steps.reduce((a,x)=>a+(x.ms||0),0);
  s.textContent=(steps.length===1?t('1 Werkzeug benutzt','1 tool used'):t(steps.length+' Werkzeuge benutzt',steps.length+' tools used'))+' · '+sec(all);d.appendChild(s);
  const ul=document.createElement('ul');for(const x of steps){const li=document.createElement('li');li.className=x.ok?'ok':'bad';
    li.append(x.ok?'✓ ':icNode('warn'),(x.ok?'':' ')+(L==='en'?x.en:x.de)+' · '+sec(x.ms||0));ul.appendChild(li)}
  d.appendChild(ul);return d}
// Freigabe-Karte (ablauf.py): Ja and Nein send the words like a typed answer; the module that proposed decides by its rules
// „Im Kalender ansehen“ / „Mail öffnen“ / „In Finden ansehen“ (fund.py) under an answer that read appointments or a mail (chat_tools.py, event "goto"):
// only a way to the own page, which shows what the server allows; nothing happens without the click
function gotoCard(list){const row=document.createElement('div');row.className='choice gotoc';
  const btn=(label,go)=>{const b=document.createElement('button');b.type='button';b.className='b chb';b.textContent=label;b.onclick=go;row.appendChild(b)};
  for(const c of list){
    if(c.to==='cal'&&typeof KAL!=='undefined'&&PROFILE&&CAL_ON&&/^\d{4}-\d{2}-\d{2}$/.test(c.day||'')){const [y,m,d]=c.day.split('-').map(Number);
      btn(t('Im Kalender ansehen','Show in calendar'),()=>{KAL.day=new Date(y,m-1,d);icTabSet('cal','show');goSec('cal')})}
    else if(c.to==='post'&&typeof postRead==='function'&&PROFILE&&MAIL_ON&&/^m[0-9a-f]{8}:\d{1,10}$/.test(c.id||''))
      btn(t('Mail öffnen','Open mail'),()=>{icTabSet('post','show');goSec('post');postRead(c.id)})
    else if(c.to==='fund'&&typeof fundSuche==='function'&&PROFILE&&window.FUND_ON&&typeof c.q==='string'&&!row.querySelector('[data-fund]')){
      // the Sofort-Karte (fund.py, one hit clearly ahead): first its original, then the whole list
      if(/^\d{1,12}$/.test(String(c.id||''))&&typeof fundTreffer==='function'){btn(t('Original öffnen','Open the original'),()=>fundTreffer(c.id));row.lastChild.classList.add('on')}
      btn(t('In Finden ansehen','Show in Find'),()=>fundSuche(c.q.slice(0,200)));row.lastChild.dataset.fund='1'}}
  return row.children.length?row:null}
// Herkunft under an answer of the own data (lokal.herkunft, plan such-index step 5): „Aus: 2 Mails, 1 Termin“, kinds and
// numbers the panel counted, never a title; the chip sends its fixed words like a typed answer, the panel then searches
// the web with the question's own words it kept (lokal.web_offer), never after mail, for guests or another voice
function herkunftRow(h){const d=document.createElement('div');const line=L==='en'?h.en:h.de;
  if(line){const p=document.createElement('div');p.className='mem';p.textContent=line;d.appendChild(p)}
  const w=Array.isArray(h.web)?String(h.web[L==='en'?1:0]||''):'';
  if(w){const row=document.createElement('div');row.className='choice';const b=document.createElement('button');b.type='button';b.className='b chb';
    b.textContent=w;b.onclick=()=>{if(chat.ctrl)return;b.disabled=true;b.classList.add('on');ask(w)};row.appendChild(b);d.appendChild(row)}
  return d}
function confirmCard(c){const d=document.createElement('div');d.className='confirmc';const h=document.createElement('b');
  h.textContent=t('Wartet auf dein Ja: ','Waiting for your yes: ')+(L==='en'?c.en:c.de);d.appendChild(h);const row=document.createElement('div');row.className='choice';
  const btn=(label,word,cls)=>{const b=document.createElement('button');b.type='button';b.className='b chb'+cls;b.textContent=label;
    b.onclick=()=>{if(chat.ctrl)return;row.querySelectorAll('button').forEach(x=>x.disabled=true);b.classList.add('on');ask(word)};row.appendChild(b)};
  btn(t('Ja','Yes'),'Ja',' on');btn(t('Nein','No'),'Nein','');d.appendChild(row);return d}
// Rückfrage statt Raten (klaeren.py): the panel's own question as buttons, or the whole list with a search field.
// A tap sends the name like a typed answer; the panel takes it by fixed rules, the model never picks.
// Rückfrage-Karte (ablauf.asks, "from":"frage"): Ja/Nein or the parts of „A oder B?“ under an answer that asks.
function choiceCard(c){const d=document.createElement('div');d.className='choice';const opts=c.options||[];
  const send=(x,btn)=>{if(chat.ctrl)return;d.querySelectorAll('button').forEach(b=>b.disabled=true);if(btn)btn.classList.add('on');ask(x)};
  if(!c.list){for(const o of opts){const b=document.createElement('button');b.type='button';b.className='b chb';b.textContent=o.label;
      if(o.room){const r=document.createElement('span');r.className='mut';r.textContent=' '+o.room;b.appendChild(r)}
      b.onclick=()=>send(o.send||o.label,b);d.appendChild(b)}
    if(c.none){const b=document.createElement('button');b.type='button';b.className='b chb chnone';b.textContent=c.none;b.onclick=()=>send(c.none,b);d.appendChild(b)}
    if(c.free){const b=document.createElement('button');b.type='button';b.className='b chb chnone';b.textContent=c.free;b.onclick=()=>$('chattext').focus();d.appendChild(b)}   // „Anders …“: only the cursor
    return d}
  d.classList.add('chlist');const f=document.createElement('input');f.type='search';f.maxLength=60;f.placeholder=t('Suchen …','Search …');
  f.setAttribute('aria-label',t('In der Liste suchen','Search the list'));d.appendChild(f);const box=document.createElement('div');box.className='chrows';d.appendChild(box);
  const draw=()=>{const q=f.value.trim().toLowerCase();box.textContent='';let room=null;
    for(const o of opts){if(q&&!(o.label+' '+(o.room||'')).toLowerCase().includes(q))continue;
      if(o.room!==room){room=o.room;const g=document.createElement('div');g.className='chgrp';g.textContent=room||t('Ohne Raum','No room');box.appendChild(g)}
      const b=document.createElement('button');b.type='button';b.className='chrow';const n=document.createElement('b');n.textContent=o.label;b.appendChild(n);
      if(o.info){const s=document.createElement('span');s.className='mut';s.textContent=' '+o.info;b.appendChild(s)}
      b.onclick=()=>send(o.label,b);box.appendChild(b)}};
  f.oninput=draw;draw();
  if(c.none){const b=document.createElement('button');b.type='button';b.className='b chb chnone';b.textContent=c.none;b.onclick=()=>send(c.none,b);d.appendChild(b)}
  return d}
// "Erklären statt Schweigen" (plan „Bedienung gesamt“ B4, V01.0.286): asked for a function this answer could not
// use, the reason under it comes from the panel's rules (intent.explain), never from the model; with a way to change it.
function whyNote(w){const d=document.createElement('div');d.className='mem whynote';const n='„'+(w.name||[])[L==='en'?1:0]+'“';
  const txt={spark:t(n+' ist auf dem Spark ausgeschaltet.',n+' is switched off on the Spark.'),profile:t(n+' hast du ausgeschaltet.','You switched '+n+' off.'),
    blocked:t(n+' hat der Admin für dich gesperrt.',n+' is blocked for you by the admin.'),
    guest:t(n+' gibt es nur mit Profil.',n+' needs a profile.'),mfa:t(n+' braucht zuerst den zweiten Anmeldeschritt.',n+' needs the second login step first.'),
    voice:t('Am geteilten Lautsprecher gibt es Funktionen nur, wenn er deine Stimme erkennt.','At a shared speaker functions need your recognized voice.')}[w.why];
  if(!txt)return d;d.textContent='ℹ '+txt;const go=(l,f)=>{const b=document.createElement('button');b.type='button';b.className='mlink';b.textContent=l;b.onclick=f;d.append(' ',b)};
  if(w.why==='spark'&&document.body.classList.contains('adm')&&!document.body.classList.contains('prof')&&typeof goSec==='function')go(t('Unter Funktionen','Under Features'),async()=>{   // the function's own switch (Gesperrte Funktionen only lists blocks)
    const m=typeof needsLoad==='function'?await needsLoad():null,f=m&&m.features.find(x=>x.key===w.key);if(f&&typeof whoOpen==='function')whoOpen(f);else goSec('feat')});
  else if(w.why==='profile'&&w.me&&typeof openMe==='function')go(t('Unter Ich ändern','Change under Me'),()=>openMe(w.me));   // a preference the person switched off (blocked: no button, only the admin lifts it)
  else if(w.why==='guest'&&typeof openMe==='function')go(t('Anmelden','Sign in'),()=>openMe('loginbox'));
  else if(w.why==='mfa'&&typeof openMe==='function')go(t('Einrichten','Set up'),()=>openMe('secbox'));
  // the admin's own chat: the question to the Weiche page (Funktionen → Weiche, „Falsch zugeordnet“)
  if(document.body.classList.contains('adm')&&!document.body.classList.contains('prof')&&!document.body.classList.contains('mgr')&&typeof whOpenFix==='function')
    go(t('Weiche prüfen','Check the switch'),()=>{let m=d.closest('.msg'),p=m&&m.previousElementSibling;while(p&&!p.classList.contains('user'))p=p.previousElementSibling;whOpenFix(p?p.textContent.trim().slice(0,200):'','')});
  if(w.tip&&typeof tipNote==='function')tipNote(d,w.tip);
  return d}
// Follow-up without the wake word (admin chat.follow_up, per profile "follow", off by default): after
// the answer to a spoken question the microphone stays open a few seconds, so "Und morgen?" needs no
// "Hey Spark". Unlike hands-free it ends after those seconds of silence and only follows a spoken
// question; typed questions, guests and room mode never open it.
function followSecs(){let guest=true;try{guest=isGuest()}catch{}
  const s=Number(S.follow)||0;return ALLOW.follow&&!guest&&!document.hidden&&!(window.room&&room.on)&&s>0&&(SETC.choices.follow||[]).includes(String(s))?s:0}


// Wake word "Hey Spark": while the assistant is idle the microphone keeps a short ring buffer of
// raw audio. Each burst of speech (up to 5 s) goes to the speech recognition on the Spark, told to
// expect the phrase; if the burst starts with it, the assistant listens, or answers right away
// when the question followed in the same breath. Nothing leaves the local network.
const wake={on:false,node:null,src:null,ring:[],seg:null,quiet:0,voiced:0,floor:0.01,busy:false,lock:null};
const wakeIdle=()=>!chat.rec&&!chat.ctrl&&!playing()&&!chat.asrBusy&&!wake.busy;
function matchWake(text){const tok=[...String(text).matchAll(/[\p{L}\p{N}]+/gu)].slice(0,6);
  const lev=(a,b)=>{const d=Array.from({length:b.length+1},(_,i)=>i);for(let i=1;i<=a.length;i++){let p=d[0];d[0]=i;
    for(let j=1;j<=b.length;j++){const q=d[j];d[j]=Math.min(d[j]+1,d[j-1]+1,p+(a[i-1]===b[j-1]?0:1));p=q}}return d[b.length]};
  const spark=w=>{w=w.toLowerCase();return lev(w,'spark')<=1||lev(w,'sparks')<=1||/^spar[ck]/.test(w)};
  const hey=w=>/^(hey|hei|hej|he|hi|ey|hallo|hello|ok|okay|oh)$/i.test(w);
  for(let i=0;i<tok.length;i++){const w=tok[i][0];let end=-1;
    if(/^he[yij]?spar[ck]/i.test(w))end=tok[i].index+w.length;
    else if(hey(w)&&tok[i+1]&&spark(tok[i+1][0]))end=tok[i+1].index+tok[i+1][0].length;
    if(end>=0){const r=String(text).slice(end).replace(/^[\s,.!?:;-]+/,'').trim();return {rest:r.charAt(0).toUpperCase()+r.slice(1)}}}
  return null}
function pcmWav(chunks,rate){let n=0;for(const c of chunks)n+=c.length;const f=new Float32Array(n);let o=0;for(const c of chunks){f.set(c,o);o+=c.length}
  const r=16000,m=Math.floor(n*r/rate),buf=new ArrayBuffer(44+m*2),v=new DataView(buf);
  const w=(p,s)=>{for(let i=0;i<s.length;i++)v.setUint8(p+i,s.charCodeAt(i))};
  w(0,'RIFF');v.setUint32(4,36+m*2,true);w(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);
  v.setUint32(24,r,true);v.setUint32(28,r*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);w(36,'data');v.setUint32(40,m*2,true);
  for(let i=0;i<m;i++){const s=Math.max(-1,Math.min(1,f[Math.floor(i*rate/r)]));v.setInt16(44+i*2,s*32767,true)}
  return new Blob([buf],{type:'audio/wav'})}
function chime(){try{const ctx=audioCtx(),o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=880;o.connect(g);g.connect(ctx.destination);
  g.gain.setValueAtTime(0.0001,ctx.currentTime);g.gain.exponentialRampToValueAtTime(0.2,ctx.currentTime+0.02);g.gain.exponentialRampToValueAtTime(0.0001,ctx.currentTime+0.18);
  o.start();o.stop(ctx.currentTime+0.2)}catch{}}
async function checkWake(chunks,rate){wake.busy=true;try{
  const fd=new FormData();fd.append('file',pcmWav(chunks,rate),'wake.wav');fd.append('language',(CFG&&CFG.asr.default_language)||'auto');fd.append('wake','Hey Spark');if(window.room&&room.on)fd.append('room',room.id);
  const d=await (await api('/api/test/asr',{method:'POST',body:fd})).json(),text=(d.text||'').trim();
  const m=text&&matchWake(text);if(!m){if(window.room&&room.on&&text)room.heard(text,d.ende);return}if(!wake.on)return;
  if(d.ende){wake.busy=false;endTurn();chatSay(ENDE_TEXT[d.ende]||ENDE_TEXT.stopp);return}   // „Hey Spark, stopp“ (stoppwort.py): no tone, no microphone
  if(m.rest.split(/\s+/).filter(Boolean).length>=2){wake.busy=false;chat.nextSpoken=true;ask(m.rest,null)}
  else{chime();wake.busy=false;startListening()}}
  catch{}finally{wake.busy=false}}
async function startWake(){if(wake.on)return;
  if(!window.isSecureContext||!navigator.mediaDevices){showSecure();$('chatwake').checked=false;return}
  try{await getMic()}
  catch(e){chatSay(micError(e));$('chatwake').checked=false;return}
  const ctx=audioCtx();wake.on=true;wake.src=ctx.createMediaStreamSource(chat.stream);wake.node=ctx.createScriptProcessor(4096,1,1);
  wake.src.connect(wake.node);wake.node.connect(ctx.destination);
  wake.node.onaudioprocess=e=>{const x=new Float32Array(e.inputBuffer.getChannelData(0)),dt=x.length/ctx.sampleRate;
    let s=0;for(const v of x)s+=v*v;const rms=Math.sqrt(s/x.length);
    const inRoom=window.room&&room.on;if(inRoom&&rms>Math.max(0.02,wake.floor*3))room.lastSpeech=Date.now();
    // in room mode it also listens while it speaks itself, for a short "Stopp" or "Nicht jetzt"
    const over=inRoom&&room.speaking&&!chat.rec;
    if(!(inRoom?room.idle()||over:wakeIdle())){wake.seg=null;wake.ring=[];wake.voiced=0;return}
    const thr=over?Math.max(0.06,wake.floor*6):Math.max(0.02,wake.floor*3);
    if(!wake.seg){wake.ring.push(x);if(wake.ring.length>4)wake.ring.shift();     // ~0.35 s before the speech
      if(rms>thr){wake.voiced+=dt;if(wake.voiced>=0.08){wake.seg=wake.ring.slice();wake.quiet=0;wake.len=0}}
      else{wake.voiced=0;wake.floor=wake.floor*0.95+rms*0.05}}
    else{wake.seg.push(x);wake.len+=dt;wake.quiet=rms>thr?0:wake.quiet+dt;
      if(wake.quiet>0.7||wake.len>(over?3:inRoom?12:5)){const seg=wake.seg,len=wake.len;wake.seg=null;wake.voiced=0;if(len>0.4&&!(over&&len>=3))(inRoom?room.enqueue(seg,ctx.sampleRate):checkWake(seg,ctx.sampleRate))}}};
  if(ctx.state==='suspended'){chatSay(t('Einmal tippen, dann lauscht der Assistent.','Tap once, then the assistant listens.'));document.addEventListener('pointerdown',()=>ctx.resume(),{once:true})}
  keepAwake();$('wakeind').hidden=false}
function stopWake(){wake.on=false;if(wake.node){wake.node.onaudioprocess=null;try{wake.src.disconnect();wake.node.disconnect()}catch{}}wake.node=wake.src=wake.seg=null;
  if(wake.lock){wake.lock.release().catch(()=>{});wake.lock=null}$('wakeind').hidden=true;releaseMic()}
async function keepAwake(){if(wake.on&&'wakeLock' in navigator&&!document.hidden)try{wake.lock=await navigator.wakeLock.request('screen')}catch{}}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)keepAwake()});
setInterval(()=>{if(wake.on&&!document.hidden)$('wakeind').classList.toggle('paused',!wakeIdle())},300);
// "Vorlesen": answers aloud on this device (switch below the face, kept in this browser) and for the profile
// (Gespräch einstellen → Antworten vorlesen, S.speak, also checked by the Spark itself). Off = text only:
// the Spark makes no sound for the answer, notes, messages and reminders only chime.
function voiceHere(){try{return localStorage.getItem('voice')!=='0'}catch{return true}}
function voiceOn(){return S.speak!==false&&voiceHere()}
function voiceShow(){const c=$('chatvoice'),off=S.speak===false;c.checked=voiceOn();c.disabled=off;
  c.closest('label').title=off?t('Für dein Profil aus: Gespräch einstellen → Antworten vorlesen','Off for your profile: Conversation settings → Read answers aloud'):t('Antworten auf diesem Gerät vorlesen','Read answers aloud on this device');
  if(typeof apRender==='function')apRender()}
$('chatvoice').onchange=()=>{try{localStorage.setItem('voice',$('chatvoice').checked?'1':'0')}catch{}
  if(!voiceOn()&&!chat.ctrl&&playing())stopAnswer();voiceShow()};
voiceShow();
try{$('chatwake').checked=localStorage.getItem('wake')==='1'}catch{}
$('chatwake').onchange=()=>{try{localStorage.setItem('wake',$('chatwake').checked?'1':'0')}catch{}if($('chatwake').checked)startWake();else if(!(window.room&&room.on))stopWake()};
// started once it is known who uses this page (see guestLock)
$('talk').onclick=()=>{audioCtx();if($('talk').closest('.composer')&&$('talk').classList.contains('ans')){$('chatstop').click();return}if(chat.rec)stopListening(false);else startListening()};
$('chatstop').onclick=()=>{endTurn();chatSay(t('Gestoppt.','Stopped.'));if(chat.queue.length){chat.qHeld=true;chatQueueDraw()}};
// Nachschieben (Idee aus OpenFuse, Dominik 2026-11-15): a question typed while the Spark still answers waits in a
// visible line above the field and goes out on its own, in order, once the answer and its voice are over. Stopp
// holds the line: each waiting question then has „Jetzt senden“ and ✕. At most Q_MAX wait; never with pictures.
const Q_MAX=5;chat.queue=[];chat.qHeld=false;chat.qTimer=null;
function chatQueueAdd(x){if(chat.queue.length>=Q_MAX)return false;chat.queue.push(x);chatQueueDraw();chatQueueWatch();return true}
function chatQueueDraw(){const box=$('chatq');if(!box)return;box.hidden=!chat.queue.length;if(!chat.queue.length){chat.qHeld=false;box.textContent='';return}
  box.innerHTML=`<div class="fh">${esc(chat.qHeld?t('Angehalten. Wartende Fragen gehen nur noch von Hand raus:','Held. Waiting questions now only go out by hand:'):t('Wartet, bis die Antwort fertig ist:','Waiting until the answer is done:'))}</div>`+
    chat.queue.map((x,i)=>`<div class="chatq-i"><span>${esc(x)}</span><button class="b" type="button" data-qsend="${i}">${esc(t('Jetzt senden','Send now'))}</button><button class="ib" type="button" data-qdel="${i}" aria-label="${esc(t('Nicht senden','Do not send'))}" title="${esc(t('Nicht senden','Do not send'))}">${ic('x')}</button></div>`).join('');
  box.querySelectorAll('[data-qdel]').forEach(b=>b.onclick=()=>{chat.queue.splice(+b.dataset.qdel,1);chatQueueDraw()});
  box.querySelectorAll('[data-qsend]').forEach(b=>b.onclick=()=>{const x=chat.queue.splice(+b.dataset.qsend,1)[0];chat.qHeld=false;chatQueueDraw();stopAnswer();chat.nextSpoken=false;ask(x,null);chatQueueWatch()})}
function chatQueueWatch(){if(chat.qTimer)return;chat.qTimer=setInterval(()=>{if(!chat.queue.length){clearInterval(chat.qTimer);chat.qTimer=null;return}
  if(chat.qHeld||chat.ctrl||playing()||chat.asrBusy||chat.rec)return;const x=chat.queue.shift();chatQueueDraw();chat.nextSpoken=false;ask(x,null)},300)}
$('searchtest').onclick=async()=>{$('searchmsg').textContent=t('Teste …','Testing …');
  try{const r=await (await api('/api/search-test?url='+encodeURIComponent($('chat.search_url').value.trim()))).json();$('searchmsg').textContent=`${r.results} ${t('Treffer in','results in')} ${r.seconds} s: ${r.first.map(x=>x.title).join(' · ').slice(0,120)}`}
  catch(e){$('searchmsg').innerHTML=`<span class="err">${esc(e.message)}</span>`}};
$('chatnew').onclick=()=>{endTurn();openConvo(null);chat.fresh=true;setTalk();chatSay(t('Bereit.','Ready.'))};
// Conversations are kept in this browser (localStorage), at most 30, newest first.
// Conversations stay in this browser, kept apart per profile (guests: "convos").
let PROFILE=null;
let PROFILE_GEN=0;   // counts profile changes (setProfile): an answer asked for the profile before is dropped (P1)
const TAB=Math.random().toString(36).slice(2,12);   // this page among the profile's open pages (verlauf.js: not "answering elsewhere" for itself)
// Logged in, conversations live in the profile on the Spark (same list on every device); this
// page keeps a copy in convos.cache. Guests keep theirs in this browser only.
// the Spark's own fields of a conversation (Gespräche nach Thema): a device never sends them, the copy here keeps them
const CV_META=['area','name','own','pin'];
const cvMeta=c=>{const o=convos.cache.find(x=>x.id===c.id);if(o)for(const k of CV_META)if(o[k]!==undefined&&c[k]===undefined)c[k]=o[k];return c};
const convos={cache:[],arch:[],archMore:null,
  load(){if(PROFILE)return this.cache;try{return JSON.parse(localStorage.getItem('convos')||'[]')}catch{return []}},
  local(l){try{localStorage.setItem('convos',JSON.stringify(l.slice(0,30)))}catch{}},
  put(c){if(PROFILE){cvMeta(c);this.cache=[c,...this.cache.filter(x=>x.id!==c.id)];
      api('/api/profile/convos',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(c)}).catch(()=>{})}
    else this.local([c,...this.load().filter(x=>x.id!==c.id)])},
  // only the new messages: the Spark adds them to its copy, so what another device (phone, iPhone app) added
  // to the same conversation meanwhile stays; the answer is the conversation as the Spark has it now
  async add(c,news){cvMeta(c);this.cache=[c,...this.cache.filter(x=>x.id!==c.id)];this.arch=this.arch.filter(x=>x.id!==c.id);const gen=PROFILE_GEN;
    try{const d=await (await api('/api/profile/convos',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:c.id,title:c.title,add:news,...(c.area?{area:c.area}:{})})})).json();
      if(gen!==PROFILE_GEN)return null;   // another profile signed in meanwhile: never into its list
      if(d&&d.item){this.cache=[d.item,...this.cache.filter(x=>x.id!==d.item.id)];return d.item}}catch{}return null},
  del(id){if(PROFILE){this.cache=this.cache.filter(x=>x.id!==id);api('/api/profile/convos/'+encodeURIComponent(id),{method:'DELETE'}).catch(()=>{})}
    else this.local(this.load().filter(x=>x.id!==id))},
  // every answer is taken only while the profile it was asked for is still signed in here (PROFILE_GEN, P1 Sicherheit):
  // after a quick change of profile the list of the one before never lands with the next
  async sync(){if(!PROFILE){this.cache=[];return}const gen=PROFILE_GEN,pid=PROFILE.id;
    // conversations this browser kept for the profile before they moved to the Spark
    let old=[];try{old=JSON.parse(localStorage.getItem('convos:'+pid)||'[]')}catch{}
    for(const c of old){if(gen!==PROFILE_GEN)return;await api('/api/profile/convos',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(c)}).catch(()=>{})}
    if(gen!==PROFILE_GEN)return;
    try{localStorage.removeItem('convos:'+pid)}catch{}
    // inside the Android app the kept conversations at once (merken.js), until the Spark answers
    const k=!this.cache.length?merkGet('verlauf'):null,t0=performance.now();let seen=null;
    if(k&&Array.isArray(k.d)){this.cache=k.d;merkNote(k.at);fillConvos();if(!chat.msgs.length)openConvo(latestConvo());seen=chat.cid}
    try{const got=await (await api('/api/profile/convos')).json();if(gen!==PROFILE_GEN)return;this.cache=got;this.at=Date.now();merkConvos(this.cache);merkTime('verlauf',t0);
      if(k){merkNote(null);if(seen&&chat.cid===seen&&chat.saved===chat.msgs.length){const top=latestConvo();if(top!==seen)openConvo(top);else convoAdopt(this.cache.find(x=>x.id===seen))}}}
    catch{if(gen!==PROFILE_GEN)return;if(k){merkFailed();return}const o=OFFLINE_HERE!==false?offlineCopy():null;this.cache=o?o.c:[];if(o)offlineShow(o)}},   // offline: a trusted browser's copy
  // what changed on other devices since the last look (deleted ones disappear); false when nothing came back
  async fresh(){if(!PROFILE)return false;const since=Math.max(0,...this.cache.map(x=>x.updated||0)),gen=PROFILE_GEN;
    try{const d=await (await api('/api/profile/convos?since='+since)).json();if(gen!==PROFILE_GEN||!d||!Array.isArray(d.items))return false;
      const ids=new Set(d.ids||[]),got=new Set(d.items.map(x=>x.id));
      this.cache=[...d.items,...this.cache.filter(x=>ids.has(x.id)&&!got.has(x.id))].sort((a,b)=>b.updated-a.updated);this.at=Date.now();if(d.items.length)merkConvos(this.cache);return true}
    catch{return false}}};
// "whole": the conversation as it is here replaces the Spark's copy (after deleting messages); otherwise only
// the messages not yet saved (chat.saved counts them) are added there
// an answer whose conversation is no longer open here (A-H1): its question and answer go into that conversation
function saveOther(cid,msgs,news){if(!cid||!news.length)return;const first=msgs.find(m=>m.role==='user');
  const c={id:cid,title:(first?first.content:'').slice(0,60),updated:Date.now(),msgs:msgs.slice(-60),...(msgs.area?{area:msgs.area}:{})};
  if(PROFILE)convos.add(c,news).then(()=>fillConvos());else{convos.put(c);fillConvos()}}
// another conversation opened from elsewhere (Finden, Offen, Ich): the running answer and recording end first
function showConvo(id){endTurn();openConvo(id,true)}
function saveConvo(whole){if(!chat.msgs.length)return;
  if(!chat.cid)chat.cid=Date.now().toString(36);const first=chat.msgs.find(m=>m.role==='user');
  const c={id:chat.cid,title:(first?first.content:'').slice(0,60),updated:Date.now(),msgs:chat.msgs.slice(-60),...(chat.msgs.area?{area:chat.msgs.area}:{})};
  const news=chat.msgs.slice(Math.min(chat.saved||0,chat.msgs.length));chat.saved=chat.msgs.length;
  if(!PROFILE||whole===true){convos.put(c);fillConvos();return}
  if(!news.length){fillConvos();return}
  const cid=chat.cid;convos.add(c,news).then(item=>{fillConvos();if(item&&chat.cid===cid){chat.known=cid;convoAdopt(item)}})}
// The Spark's copy of the open conversation has messages this page does not show (another device asked in
// it): shown, unless an answer or a recording is running right now (then at the next look).
function convoAdopt(c){if(chat.ctrl||chat.rec||!c||!Array.isArray(c.msgs))return;const loc=chat.msgs.slice(-60),a=c.msgs.at(-1),b=loc.at(-1);
  if(c.msgs.length===loc.length&&(!a||!b||(a.role===b.role&&(a.content===b.content||b.screen))))return;  // a described screen stays on this page, stored only as a note
  const top=$('chatlog').scrollTop;openConvo(c.id,chat.picked);if(c.msgs.length<loc.length)$('chatlog').scrollTop=top}
// Coming back to this page (and every 30 s while it is in front): conversations from other devices appear
// without reloading; the open conversation shows what was added elsewhere.
async function convoLook(force){if(!PROFILE||document.hidden||(!force&&Date.now()-(convos.at||0)<25000))return;
  if(!await convos.fresh())return;fillConvos();offlineFlush();if(chat.ctrl||chat.rec)return;
  const c=chat.cid&&convos.load().find(x=>x.id===chat.cid);
  if(c)convoAdopt(c);
  else if(chat.cid&&chat.known===chat.cid){openConvo(null);chatSay(t('Dieses Gespräch wurde auf einem anderen Gerät gelöscht.','This conversation was deleted on another device.'))}   // gone everywhere, not back with the next question
  else if(chat.cid&&!chat.msgs.length)openConvo(null);
  else if(!chat.cid&&!chat.msgs.length&&!chat.fresh){const id=latestConvo();if(id)openConvo(id)}}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)convoLook(true)});
setInterval(()=>convoLook(false),30000);
// Gespräche als Liste (Dominik 2026-11-14, Plan gespraeche-ablegen): left in the card the conversations grouped by
// Heute, Gestern, Letzte 7 Tage and Älter (ldDayGroup), the open one in the accent, rows from the list building blocks (ld-row) and drawn
// in parts with a fixed key (keyFill: an unchanged row stays the same node). Since Vorschlag 3 „Sprechen zuerst“
// (2026-11-16) the list opens over the conversation with the list button at every width; the start view shows the
// three newest as „Zuletzt“. Titles and texts go in as text only (esc).
const convoTs=x=>new Date(x).toLocaleTimeString(L==='en'?'en-GB':'de-DE',{hour:'2-digit',minute:'2-digit'});
function convoWhen(ts){const d=new Date(ts),n=ldDay(ts);if(n<1)return convoTs(ts);
  if(n<7)return d.toLocaleDateString(L==='en'?'en-GB':'de-DE',{weekday:'short'});
  return d.toLocaleDateString(L==='en'?'en-GB':'de-DE',{day:'2-digit',month:'2-digit'})}
// the line below the title: the last answer, as plain text in one line
function convoLine(c){const m=(c.msgs||[]).slice().reverse().find(x=>x.role==='assistant')||(c.msgs||[]).at(-1);
  return m?md.plain(String(m.content||'')).replace(/\s+/g,' ').slice(0,120):''}
const convoRow=(c,topics)=>`<div class="ld-row${c.id===chat.cid?' on':''}" role="button" tabindex="0" data-cid="${esc(c.id)}"${c.id===chat.cid?' aria-current="true"':''}>`+
  `<span class="ld-ico" aria-hidden="true">${ic(topics&&CV_IC[c.area]||'chat')}</span><span class="ld-mid"><b>${esc(convoName(c))}</b><small>${esc(convoLine(c))}</small></span>`+
  `<span class="ld-right">${c.pin&&topics?`<span class="cvpin" title="${esc(t('Angeheftet','Pinned'))}">${ic('pin')}</span>`:''}<span class="ld-when">${esc(convoWhen(c.updated))}</span></span></div>`;
// „Zuletzt“ in the start view (Assistent-Seite entschlacken, Vorschlag 3): the three newest own conversations besides
// the open one, the same rows as the list; a pick opens it like a pick in the list
const ZULETZT=3;
function fillZuletzt(own,topics){const z=$('dzul');if(!z)return;const l=own.filter(c=>c.id!==chat.cid).slice(0,ZULETZT);
  const parts=l.length?[['h',`<div class="ld-grp"><span>${esc(t('Zuletzt','Recent'))}</span></div>`]].concat(l.map(c=>['c:'+c.id,convoRow(c,topics)])):[];
  keyFill(z,parts);z.hidden=!l.length}
function fillConvos(){const topics=!!window.TOPICS_ON&&!!PROFILE,own=convos.load().slice().sort((a,b)=>b.updated-a.updated);
  const arch=topics?convos.arch.filter(a=>!own.some(c=>c.id===a.id)):[],l=own.concat(arch),parts=[];let g=null;
  const pinned=topics?l.filter(c=>c.pin):[],rest=l.filter(c=>!pinned.includes(c));
  const row=c=>['c:'+c.id,convoRow(c,topics)];
  if(pinned.length){parts.push(['g:pin',`<div class="ld-grp"><span>${esc(t('Angeheftet','Pinned'))}</span></div>`]);pinned.forEach(c=>parts.push(row(c)))}
  for(const c of rest){const h=ldDayGroup(c.updated);if(h!==g){g=h;parts.push(['g:'+h,`<div class="ld-grp"><span>${esc(h)}</span></div>`])}parts.push(row(c))}
  if(!l.length)parts.push(['leer',`<div class="ld-empty">${ic('chat')}<span>${esc(t('Noch keine früheren Gespräche.','No earlier conversations yet.'))}</span></div>`]);
  // the archive (Gespräche nach Thema): older ones on request, a page at a time
  if(topics&&convos.archMore!==false&&own.length)parts.push(['arch',`<button type="button" class="b cvarch" data-arch="1">${esc(t('Ältere Gespräche laden','Load older conversations'))}</button>`]);
  keyFill($('cvlrows'),parts);fillZuletzt(own,topics);
  const c=chat.cid&&l.find(x=>x.id===chat.cid);if(!$('convotitle').isContentEditable)$('convotitle').textContent=c?convoName(c):t('Neues Gespräch','New conversation');
  $('convodel').disabled=!chat.cid;$('cvpinbtn').hidden=$('cvnamebtn').hidden=!(topics&&c&&own.includes(c));
  if(c)$('cvpinbtn').setAttribute('aria-pressed',String(!!c.pin));if(typeof offlineKeep==='function')offlineKeep()}   // verlauf.js loads after this file
// Gespräche nach Thema (gespraechsthema.py): the turn says the Weiche's group of the question and whether it begins a
// new conversation (fixed rules on the Spark). New: this question and its answer go into a new conversation, a line
// marks where it begins, everything above stays where it is. The group becomes the conversation's area (its symbol).
function topicTurn(ev,msgs,um,ub){const g=typeof ev.g==='string'&&CV_IC[ev.g]?ev.g:'';
  if(!ev.neu){if(g&&!msgs.area)msgs.area=g;return null}
  const i=msgs.lastIndexOf(um);if(i>=0)msgs.splice(i,1);
  const n=[um];n.area=g||undefined;const cid=Date.now().toString(36);
  if(chat.msgs===msgs){chat.msgs=n;chat.cid=cid;chat.saved=0;chat.known=null;chat.picked=false;
    const d=document.createElement('div');d.className='cvsep';d.setAttribute('role','separator');d.textContent=t('Neues Gespräch','New conversation');
    const row=ub.closest('.msg')||ub;row.parentNode.insertBefore(d,row)}
  return {msgs:n,cid}}
// the symbol of each area (icons.js); a conversation without one shows the speech bubble
const CV_IC={plaudern:'chat',smarthome:'home',kalender:'cal',mail:'mail',websuche:'globe',erinnerung:'alarm',liste:'listen',
  wetter:'globe',paket:'box',kontakt:'kontakte',gedaechtnis:'mem',dokument:'doc',nachricht:'sms',agent:'bolt',iphone:'mobile',
  spark:'help',wikipedia:'book',erstellen:'pen',bild:'image',musik:'music',zustand:'pulse',codeauftrag:'wrench',finden:'finden',
  mappe:'folder',hoerstueck:'speaker',doklink:'link',archiv:'arch'};
const convoName=c=>(window.TOPICS_ON&&c.name)||c.title||'…';   // off: the names stay stored, hidden
// a click on a row (or Enter) opens that conversation; narrow the list closes again
function convoPick(id){endTurn();openConvo(id||null,true);setTalk();chatSay(t('Bereit.','Ready.'));convoList(false)}
$('cvlrows').addEventListener('click',e=>{if(e.target.closest('[data-arch]')){convoArch();return}const r=e.target.closest('[data-cid]');if(r)convoPick(r.dataset.cid)});
// Gespräche nach Thema: the archive a page at a time, pin and a name of one's own for the open conversation
async function convoArch(){const last=convos.arch.at(-1)||convos.load().slice().sort((a,b)=>a.updated-b.updated)[0];
  try{const d=await (await api('/api/profile/convos/archiv?vor='+(last?last.updated:0))).json();
    convos.arch=convos.arch.concat((d.items||[]).filter(x=>x&&typeof x.id==='string'&&Array.isArray(x.msgs)));convos.archMore=!!d.mehr}catch{convos.archMore=null}
  fillConvos()}
async function convoMeta(body){try{const d=await (await api('/api/profile/convos/meta',xjson('POST',Object.assign({id:chat.cid},body)))).json();
    if(d&&d.item){convos.cache=convos.cache.map(x=>x.id===d.item.id?Object.assign(x,{name:d.item.name,own:d.item.own,pin:d.item.pin}):x);if(!d.item.name)convos.cache.forEach(x=>{if(x.id===d.item.id)delete x.name})}}
  catch{sayToast(t('Ging gerade nicht.','Did not work right now.'))}fillConvos()}
$('cvpinbtn').onclick=()=>{const c=convos.load().find(x=>x.id===chat.cid);if(c)convoMeta({pin:!c.pin})};
// the name in place: the title becomes a field, Enter keeps it, Escape goes back; empty gives the automatic name back
$('cvnamebtn').onclick=()=>{const h=$('convotitle');if(!chat.cid||h.isContentEditable)return;const was=h.textContent;
  h.contentEditable='plaintext-only';h.classList.add('cvedit');h.focus();document.getSelection().selectAllChildren(h);
  const done=keep=>{h.onkeydown=h.onblur=null;h.contentEditable='false';h.classList.remove('cvedit');const v=h.textContent.replace(/\s+/g,' ').trim().slice(0,60);
    if(keep&&v!==was)convoMeta({name:v});else h.textContent=was};
  h.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();done(true)}else if(e.key==='Escape'){e.preventDefault();done(false)}};h.onblur=()=>done(true)};
for(const id of ['cvlrows','dzul'])$(id).addEventListener('keydown',e=>{const r=e.target.closest('[data-cid]');if(r&&(e.key==='Enter'||e.key===' ')){e.preventDefault();convoPick(r.dataset.cid)}});
$('dzul').addEventListener('click',e=>{const r=e.target.closest('[data-cid]');if(r)convoPick(r.dataset.cid)});
// the list over the conversation (narrow card, phone): open with the list button, closes with a pick, Escape or the button
function convoList(open){const c=$('convocard');if(!c)return;if(open&&typeof setView==='function'&&MOBILE.matches)setView('log');
  c.classList.toggle('lsopen',!!open);$('cvlbtn').setAttribute('aria-expanded',String(!!open));if(open)fillConvos()}
$('cvlbtn').onclick=()=>{if(typeof closeSheet==='function')closeSheet();convoList(!$('convocard').classList.contains('lsopen'))};
$('cvlnew').onclick=()=>{convoList(false);$('chatnew').click()};
$('convolist').addEventListener('keydown',e=>{if(e.key==='Escape'&&$('convocard').classList.contains('lsopen')){convoList(false);$('cvlbtn').focus()}});
// a click beside the open list closes it (on a computer it is a drawer over the conversation)
document.addEventListener('click',e=>{if($('convocard').classList.contains('lsopen')&&!e.target.closest('#convolist,#cvlbtn,.modal,#apsheet'))convoList(false)});
function openConvo(id,picked){const c=id&&(convos.load().find(x=>x.id===id)||convos.arch.find(x=>x.id===id));chat.cid=c?c.id:null;chat.picked=!!(c&&picked);chat.msgs=c?c.msgs.slice():[];if(c&&c.area)chat.msgs.area=c.area;chat.saved=chat.msgs.length;chat.known=PROFILE&&c?c.id:null;chat.fresh=false;
  $('chatlog').innerHTML='';$('chattiming').textContent='';chat.msgs.forEach(m=>{const b=chatLog(m.role,m.content);deletable(b,m);if(m.att||m.via)attRender(b,m.att,false,m.via);if(m.vg&&window.vgMount)vgMount(b,m);if(m.mem&&window.gmChips)b.appendChild(gmChips(m.mem))});fillConvos();if(!chat.msgs.length&&typeof moreStart==='function')moreStart()}
// What stood under an answer (sources, own documents, a document made), kept with the message so every device and a
// reload show it again (profiles._att checks it on the Spark). live: right after the answer, where the card itself shows.
function attOf(searches,sources,docs,drefs,mkcards,blcards){const a=[];
  if(sources.length)a.push({k:'src',q:searches.join(' · ').slice(0,200),l:sources.slice(0,5).map(x=>({t:String(x.title||'').slice(0,100),u:String(x.url||'').slice(0,500)}))});
  if(docs.length)a.push({k:'doc',l:(drefs.length?drefs.slice(0,6):docs.slice(0,6).map(n=>({name:n}))).map(r=>({n:String(r.name||'').slice(0,120),id:r.id?String(r.id).slice(0,40):'',p:r.page||0,...(Number.isInteger(r.n)?{c:r.n}:{}),...(r.karte?{w:1}:{})}))});
  for(const c of mkcards.slice(0,3))a.push({k:'mk',t:String(c.title||'').slice(0,120),n:String(c.kind_name||'').slice(0,40)});
  for(const c of (blcards||[]).slice(0,3))a.push({k:c.type==='musik'?'musik':'bild',p:String(c.type==='musik'?c.caption||'':c.prompt||'').slice(0,300),j:String(c.job||'').slice(0,12)});
  return a}
const VIA={telegram:'Telegram',siri:'Siri',desk:t('Begleiter','Companion'),watch:t('Uhr','Watch'),speaker:t('Lautsprecher','Speaker')};
function attRender(el,att,live,via){
  if(via&&VIA[via]){const v=document.createElement('span');v.className='via';v.textContent=VIA[via];el.prepend(v)}
  for(const a of att||[]){
    if(a.k==='src'&&a.l&&a.l.length){const d=document.createElement('div');d.className='src';
      d.innerHTML=`<span>${t('Gesucht','Searched')}: ${esc(a.q||'')}</span>`+a.l.filter(x=>/^https?:\/\//.test(x.u||'')).map((x,i)=>`<a href="${esc(x.u)}" target="_blank" rel="noopener noreferrer">${i+1}. ${esc(String(x.t||'').slice(0,70))}</a>`).join('');el.appendChild(d)}
    // the sources: a kept original opens as a download, otherwise Ich → Dokumente
    else if(a.k==='doc'&&a.l&&a.l.length){const d=document.createElement('div');d.className='mem';
      d.innerHTML=esc(t('Aus deinen Dokumenten: ','From your documents: '))+a.l.map(r=>`<button type="button" class="mlink" data-docopen="${esc(r.id||'')}" data-docp="${esc(String(r.p||0))}" data-docc="${esc(String(r.c??''))}">${esc(r.n+(r.p?' · '+t('S. ','p. ')+r.p:'')+(r.w?' · '+t('über die Wissenskarte','via the knowledge map'):''))}</button>`).join(' · ');
      // Suchprüfung (suchpruefung.js): wrong passage? the question and the first document go into a test question
      if(typeof sprCan==='function'&&sprCan()){const ask=el.closest('.msg')?.previousElementSibling;
        d.insertAdjacentHTML('beforeend',` · <button type="button" class="mlink" data-sprfix>${esc(t('Richtige Stelle angeben','Name the right place'))}</button>`);
        d.querySelector('[data-sprfix]').onclick=()=>sprFromAnswer(ask&&ask.classList.contains('user')?ask.textContent:'',a.l[0].id)}
      d.addEventListener('click',async e=>{const b=e.target.closest('[data-docopen]');if(!b)return;if(b.dataset.docopen)docView(b.dataset.docopen,{page:+b.dataset.docp||0,n:b.dataset.docc===''?null:+b.dataset.docc});else openMe('docbox')});el.appendChild(d)}
    else if(a.k==='mk'&&!live){const d=document.createElement('div');d.className='mem';
      d.innerHTML=`${ic('doc')} ${esc((a.n||t('Dokument','Document'))+' „'+a.t+'“')} <button type="button" class="mlink">${esc(t('Ansehen','View'))}</button>`;
      d.querySelector('button').onclick=()=>openMe('docbox');el.appendChild(d)}
    else if(a.k==='bild'&&!live&&typeof bildAtt==='function')el.appendChild(bildAtt(a))
    else if(a.k==='musik'&&!live&&typeof musikAtt==='function')el.appendChild(musikAtt(a))}}
// Speaks a text with this profile's voice (reminders, "read again"); Stop and barge-in end it.
async function sayText(text){stopAnswer();const ctrl=new AbortController();chat.ctrl=ctrl;chat.said=String(text||'');chat.firstPlay=null;chat.gaps=[];chat.blocks=null;chat.stalls=0;setTalk();chatSay(t('Spricht …','Speaking …'));
  try{const r=await api('/api/assistant/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text}),signal:ctrl.signal});
    const rd=r.body.getReader(),dec=new TextDecoder();let buf='';
    for(;;){const{value,done}=await rd.read();if(done)break;buf+=dec.decode(value,{stream:true});let i;
      while((i=buf.indexOf('\n\n'))>=0){const l=buf.slice(0,i);buf=buf.slice(i+2);if(!l.startsWith('data:'))continue;
        const ev=JSON.parse(l.slice(5));if(ev.type==='audio'){playPcm(ev.audio);startBarge()}}}}catch{}
  if(chat.ctrl!==ctrl)return;chat.ctrl=null;setTalk();
  while(playing()&&!chat.ctrl&&!chat.rec)await new Promise(r=>setTimeout(r,100));
  setTalk();if(!chat.ctrl&&!chat.rec)chatSay(t('Bereit.','Ready.'))}
// Deleting messages: a small button on each saved message (on hover, or after a tap on phones).
// A question goes together with its answer; the conversation is saved again without them.
function deletable(bubble,m){const d=bubble.parentNode;d._m=m;if(d.querySelector('.mdel'))return;
  const b=document.createElement('button');b.className='mdel';b.type='button';b.title=t('Löschen','Delete');
  b.innerHTML=ic('trash');
  b.onclick=e=>{e.stopPropagation();deleteMsg(d)};
  if(m.role==='assistant'){const r=document.createElement('button');r.className='mdel mplay';r.type='button';r.title=t('Nochmal vorlesen','Read again');
    r.innerHTML=ic('vol');
    r.onclick=e=>{e.stopPropagation();audioCtx();stopListening(true);sayText(d._m.content)};d.appendChild(r)}
  d.appendChild(b);
  bubble.addEventListener('click',()=>{if(window.getSelection&&String(window.getSelection()))return;
    document.querySelectorAll('#chatlog .msg.sel').forEach(x=>{if(x!==d)x.classList.remove('sel')});d.classList.toggle('sel')})}
function deleteMsg(d){if(chat.ctrl||chat.rec)return;   // not while an answer is running
  const i=chat.msgs.indexOf(d._m),gone=new Set([d._m]);
  if(i>=0&&chat.msgs[i].role==='user'&&chat.msgs[i+1]&&chat.msgs[i+1].role==='assistant')gone.add(chat.msgs[i+1]);
  chat.msgs=chat.msgs.filter(m=>!gone.has(m));
  for(const x of [...$('chatlog').children])if(x===d||gone.has(x._m))x.remove();
  if(chat.msgs.length)saveConvo(true);else if(chat.cid){convos.del(chat.cid);openConvo(null)}}
$('convodel').onclick=()=>{if(!chat.cid||!confirm(t('Dieses Gespräch löschen?','Delete this conversation?')))return;
  convos.del(chat.cid);endTurn();openConvo(null)};
// A new day starts a new conversation (setting "daily"); older ones stay in the history.
const today0=()=>new Date().setHours(0,0,0,0);
const latestConvo=()=>{const c=convos.load()[0];return c&&(!S.daily||c.updated>=today0())?c.id:null};
openConvo(latestConvo());
// ---------------------------------------------------------------- searching earlier conversations
// In this browser: a profile's conversations are already here (convos.cache), a guest's in localStorage.
const fold=x=>String(x).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ß/g,'ss');
function findHits(q){const words=fold(q).split(/[^\p{L}\p{N}]+/u).filter(w=>w.length>1);if(!words.length)return [];
  const hits=[];for(const c of convos.load())c.msgs.forEach((m,i)=>{const f=fold(m.content);
    if(words.every(w=>f.includes(w)))hits.push({c,i,m,score:words.reduce((n,w)=>n+f.split(w).length-1,0)})});
  return hits.sort((a,b)=>b.c.updated-a.c.updated||b.score-a.score).slice(0,40)}
function snippet(text,q){const words=fold(q).split(/[^\p{L}\p{N}]+/u).filter(w=>w.length>1),f=fold(text);
  const at=Math.max(0,Math.min(...words.map(w=>f.indexOf(w)).filter(i=>i>=0))-50);
  let out=esc((at?'… ':'')+text.slice(at,at+180)+(text.length>at+180?' …':''));
  const pat=w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&').replace(/ss/g,'(?:ss|ß)').replace(/[aou]/g,c=>'['+c+{a:'äáà',o:'öóò',u:'üúù'}[c]+']').replace(/e/g,'[eéè]');
  for(const w of words)out=out.replace(new RegExp('('+pat(w)+')','gi'),'<mark>$1</mark>');return out}
function findRun(){const q=$('findq').value.trim(),hits=findHits(q);
  $('findinfo').textContent=!q?(PROFILE?t('Sucht in allen Gesprächen deines Profils.','Searches all conversations of your profile.'):t('Sucht in den Gesprächen dieses Browsers.','Searches the conversations in this browser.')):hits.length?hits.length+(hits.length===40?'+':'')+t(' Treffer',' hits'):t('Nichts gefunden.','Nothing found.');
  const d=x=>new Date(x).toLocaleString(L==='en'?'en-GB':'de-DE',{day:'2-digit',month:'2-digit',year:'2-digit',hour:'2-digit',minute:'2-digit'});
  $('findlist').innerHTML=hits.map((h,k)=>`<li data-k="${k}"><span><small class="mut">${d(h.c.updated)} · ${esc((h.c.title||'').slice(0,50))} · ${h.m.role==='user'?t('du','you'):t('Assistent','assistant')}</small><br>${snippet(h.m.role==='user'?h.m.content:md.plain(h.m.content),q)}</span></li>`).join('');
  $('findlist').querySelectorAll('li').forEach(li=>li.onclick=()=>{const h=hits[+li.dataset.k];$('findmodal').style.display='none';
    endTurn();openConvo(h.c.id,true);if(typeof setView==='function'&&MOBILE.matches)setView('log');
    const el=[...$('chatlog').querySelectorAll('.msg')][h.i];if(el){el.scrollIntoView({block:'center'});el.classList.add('found');setTimeout(()=>el.classList.remove('found'),2500)}})}
let findT=null;$('findq').oninput=()=>{clearTimeout(findT);findT=setTimeout(findRun,150)};
$('findq').onkeydown=e=>{if(e.key==='Escape')$('findmodal').style.display='none'};
$('convofind').onclick=async()=>{if(typeof closeSheet==='function')closeSheet();if(PROFILE)try{await convos.sync()}catch{}$('findmodal').style.display='grid';findRun();setTimeout(()=>$('findq').focus(),50)};

// Nicht belegte Antworten markieren (systemone.py, Dominik 2026-11-14): the page asks once for the background check of
// this answer (the server waits at most a minute); „nicht belegt“ puts a fixed line and „Nochmal nachschauen“ under it,
// which asks the same question again with a tool as a must (chat_turn „recheck“). Never the model's words.
async function pruefWatch(el,id,text){let r;try{r=await (await api('/api/answer/check?id='+encodeURIComponent(id))).json()}catch{return}
  if(!r||r.state!=='unbelegt'||!el.isConnected||el.querySelector('.unbelegt'))return;
  const d=document.createElement('div');d.className='unbelegt';d.setAttribute('role','status');
  d.innerHTML=`${ic('warn')}<span>${esc(t('Nicht belegt, bitte prüfen.','Not backed up, please check.'))}</span><button type="button" class="b">${esc(t('Nochmal nachschauen','Look again'))}</button>`;
  d.querySelector('button').onclick=e=>{e.currentTarget.disabled=true;chat.nextRecheck=true;ask(text)};
  el.appendChild(d)}
