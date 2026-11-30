// ---------------------------------------------------------------- Zustand → Modelle (admin)
// The model catalog (app/modelle.json) per kind, the models this configuration runs, the memory budget and the last
// measurement. Since Dominik's „1a 2a“ (2026-10-17) the page opens with a memory bar and one tile per kind („Läuft
// jetzt“); with Funktionen → Modelle wechseln on, „Wechseln“ on a tile shows that kind's models as cards: „Wechseln“,
// or „Ausprobieren“ (measure first, the page then asks with the numbers), and for the language model and image
// understanding, with Eigene Modelle on, „Suchen“ at Hugging Face („3a“: the panel checks the fixed rules, „Hinzufügen“
// checks the pinned commit again). Measurements, „Lange Gespräche“ and „Zurückholen“ are under „Mehr“. The root units
// do the work, the panel only asks.
const MD_NEIN={revision:['noch nicht gemessen','not measured yet'],schon:['schon in der Liste','already in the list'],zugang:['privat oder mit Freigabe','private or gated'],code:['braucht eigenen Code','needs code of its own'],format:['keine safetensors','no safetensors'],architektur:['Bauart unbekannt','unknown architecture'],aus:['erst umziehen','move first'],budget:['zu knapp','too tight'],engine:['nicht wählbar','not selectable'],ungeprueft:['erst messen','measure first'],docker:['nur in Docker','Docker only'],aufgabe:['andere Aufgabe','another task'],familie:['andere Bauart als die geprüften','not the family of the checked ones'],entwurf:['nur Entwurfsmodell','draft model only']};
// the weights' format (modelle.format_wort) and the search's star with its reasons (Dominik 2026-11-16 „1-3“)
const MD_FORMAT={nvfp4:'NVFP4',fp8:'FP8',int:'INT4/8',bf16:'BF16'};
function mdWarum(h){const w=h.warum||{};return `${t('Empfohlen','Recommended')}: ${MD_FORMAT[w.format]||''}${w.format==='nvfp4'?t(' für diesen Rechner',' for this computer'):''} · ~${mdGib(w.need_gib)} ${t('von','of')} ${mdGib(w.raum_gib)} ${t('frei','free')}`}
const MD_REGEL={alle:['Alle Modelle passen gleichzeitig in den Speicher.','All models fit into memory at the same time.'],
  ein_platz:['Knapp: Modelle bei Bedarf (Bilder malen, Bildverständnis, Nachsortieren) laden nacheinander, nie gleichzeitig.','Tight: models on demand (painting pictures, image understanding, re-ranking) load one after the other, never at once.'],
  zu_knapp:['Zu knapp: neben den festen Modellen bleibt weniger als die Reserve. Ein kleineres Modell wählen.','Too tight: beside the fixed models less than the reserve is left. Choose a smaller model.']};
// a model the configuration loads only on demand (VoiceDesign, image understanding) is set up, not loaded all the time
const mdLaeuft=m=>m.betrieb==='bei_bedarf'?t('bereit, lädt bei Bedarf','ready, loads on demand'):t('läuft','running');
function mdGib(v){return v==null?'–':(Math.round(v*10)/10).toLocaleString(L==='en'?'en':'de')+' GiB'}
const MD_ABLAGE={nvme:()=>t('Modelle auf interner NVMe','models on internal NVMe'),usb:()=>t('Modelle auf USB-Platte (langsamer)','models on USB disk (slower)'),
  andere:()=>t('Modelle auf anderer Platte','models on another disk'),unbekannt:()=>t('Ablage unbekannt','storage unknown')};
function mdMess(m){const x=m.messung||{};if(!Object.keys(x).length)return '';if(x.ok===false)return t('abgebrochen','broke off');
  const ja=v=>v?t('ok','ok'):t('falsch','wrong');
  return [x.tok_s!=null?x.tok_s+' tok/s':'',x.erste_s!=null?t('erste ','first ')+x.erste_s+' s':'',x.mtp_annahme!=null?'MTP '+Math.round(x.mtp_annahme*100)+' %':'',x.erste_warm_s!=null?t('warm ','warm ')+x.erste_warm_s+' s':'',x.zwischenspeicher!=null?t('Zwischenspeicher ','Prefix cache ')+Math.round(x.zwischenspeicher*100)+' %':'',
    x.frei_geladen_gib!=null?t('frei nach Laden ','free after loading ')+mdGib(x.frei_geladen_gib):'',x.ablage?(MD_ABLAGE[x.ablage]||MD_ABLAGE.unbekannt)():'',
    ...[2,4].map(n=>x['par'+n+'_tok_s']!=null?n+t(' gleichzeitig ',' at once ')+x['par'+n+'_tok_s']+t(' tok/s je Antwort',' tok/s per answer'):x['par'+n+'_fehler']?n+t(' gleichzeitig: Fehler',' at once: error'):''),
    x.lang_tokens!=null?Math.round(x.lang_tokens/1000)+t('K Tokens: erste ','K tokens: first ')+x.lang_erste_s+' s':x.lang_fehler?t('lange Frage: Fehler','long question: error'):'',
    x.platz_64k!=null?t('Platz für ','Room for ')+x.platz_64k+t(' × 64K',' × 64K'):'',
    'werkzeug' in x?t('Werkzeug ','Tool ')+ja(x.werkzeug):'','bild_text' in x?t('Text ','Text ')+ja(x.bild_text):'','bild_szene' in x?t('Szene ','Scene ')+ja(x.bild_szene):''].filter(Boolean).join(' · ')}
function mdBudget(b){const pct=v=>Math.max(0,Math.min(100,Math.round(100*v/(b.gesamt||1))));
  return `<div class="card"><h3>${esc(t('Speicher-Budget','Memory budget'))}</h3><div class="vb-hb vb-qbar"><i class="${b.regel==='alle'?'':'full'}" style="width:${pct(b.fest+b.system+b.reserve)}%"></i></div>`+
    `<div class="vb-tw"><table class="vb-tab"><tbody>`+
    [[t('Speicher gesamt','Memory in total'),b.gesamt],[t('Feste Modelle','Fixed models'),b.fest],[t('System','System'),b.system],[t('Reserve','Reserve'),b.reserve],
     [t('Modelle bei Bedarf','Models on demand'),b.bedarf],[t('Frei für Modelle bei Bedarf','Free for models on demand'),b.frei]]
      .map(([k,v])=>`<tr><td>${esc(k)}</td><td class="n">${esc(mdGib(v))}</td></tr>`).join('')+
    `</tbody></table></div><div class="mut vb-note">${esc(t(...(MD_REGEL[b.regel]||['',''])))}</div></div>`}
// „Messen“ (Dominik 2026-10-17): like sudo speech-spark modelle messen <id>; the language model pauses meanwhile
function mdMessKnopf(m,w){return m.messbar&&!w.laeuft&&!w.misst?` <button type="button" class="b sm" data-mdm="${esc(m.id)}">${esc(t('Messen','Measure'))}</button>`:''}
function mdTun(m,a,w){return w.an?mdMessKnopf(m,w):''}
function mdAlt(a,w,d){const x=(w.alte||{})[a.art];if(!w.an||!x)return '';
  const n=(d.arten.flatMap(y=>y.modelle).find(y=>y.id===x.id)||{}).name||x.id;
  return `<div class="row vb-note"><span class="mut">${esc(t('Vorher: ','Before: ')+n+(x.tage_frei?t(' · noch '+x.tage_frei+' Tage zurückholbar',' · can be brought back for '+x.tage_frei+' more days'):t(' · älter als '+w.tage+' Tage',' · older than '+w.tage+' days')))}</span>`+
    (x.tage_frei&&!w.laeuft?` <button type="button" class="b sm" data-mdz="${esc(a.art)}">${esc(t('Zurückholen','Bring back'))}</button>`:'')+`</div>`}
function mdArt(a,w,d){if(!a.modelle.length)return '';
  const rows=a.modelle.map(m=>`<tr><td>${esc(m.name)}${m.aktiv?` <span class="pill ok">${esc(mdLaeuft(m))}</span>`:''}${m.gewerblich?'':` <span class="pill warn">${esc(t('nur privat','private use only'))}</span>`}${m.eigen?` <span class="pill">${esc(t('eigenes','own'))}</span>`:''}</td>`+
    `<td class="n">${m.gemessen?'':'~'}${esc(mdGib(m.aktiv&&m.gib!=null?m.gib:m.need_gib))}</td><td>${esc(m.betrieb==='resident'?t('immer geladen','always loaded'):t('bei Bedarf','on demand'))}</td>`+
    `<td>${esc(m.lizenz)}</td><td>${esc(mdMess(m))}</td>${w.an?`<td>${mdTun(m,a,w)}</td>`:''}</tr>`).join('');
  return `<div class="card"><h3>${esc(a.name)}</h3><div class="vb-tw"><table class="vb-tab"><thead><tr><th>${esc(t('Modell','Model'))}</th><th class="n">${esc(t('Speicher','Memory'))}</th>`+
    `<th>${esc(t('Betrieb','Runs'))}</th><th>${esc(t('Lizenz','Licence'))}</th><th>${esc(t('Messung','Measurement'))}</th>${w.an?'<th></th>':''}</tr></thead><tbody>${rows}</tbody></table></div>${mdAlt(a,w,d)}</div>`}
// „Sprachmodell wechselt“ (Dominik 2026-10-18 „1a“): the six fixed steps of a switch or restart with their times, the
// engine's phase while it starts and the minutes still expected (llmstart; fixed words and numbers only)
function mdStart(x){if(!x)return '';const fertig=x.ende;     // the texts come from the panel (llmstart.zeigen), the same as in the apps
  const cls={ok:'mdst-ok',jetzt:'mdst-jetzt',offen:'mdst-offen'};
  const zeilen=x.zeilen.map(z=>`<li class="${cls[z.zustand]||'mdst-offen'}"><span>${esc(z.name)}</span><span class="mut">${esc(z.zeit)}</span></li>`).join('');
  const rest=x.rest?`<div class="mut">${esc(x.rest)}</div>`:'';
  const hin=!fertig?`<div class="mut">${esc(t('Solange antwortet das Sprachmodell nicht; der Chat sagt das mit der erwarteten Zeit. Einzelheiten: Zustand → Logs (Modellwechsel).','Meanwhile the language model does not answer; the chat says so with the expected time. Details: Status → Logs (model switch).'))}</div>`:'';
  return `<div class="card mdstart" id="mdstart"><b>${esc(x.kopf)}</b><ol class="mdschritte">${zeilen}</ol>${rest}${hin}</div>`}
function mdWechsel(w){if(!w.an)return mdStart(w.start)+`<div class="mut vb-note">${esc(t('Wechseln: Funktionen → Modelle wechseln einschalten.','Switching: switch on Features → Routing models.'))}</div>`;
  if(w.start)return mdStart(w.start)+(w.misst?mdMisst(w):'');
  return (w.laeuft?`<div class="card"><b>${esc(t('Ein Modellwechsel läuft.','A model switch is running.'))}</b> <span class="mut">${esc(t('Fortschritt unter Zustand → Logs (Modellwechsel); die Seite zeigt das Ergebnis, sobald er fertig ist.','Progress under Status → Logs (model switch); the page shows the result once it is done.'))}</span></div>`:'')+
    (w.misst?mdMisst(w):'')}
function mdMisst(w){return `<div class="card"><b>${esc(t('Eine Messung läuft.','A measurement is running.'))}</b> <span class="mut">${esc(t('Das Sprachmodell pausiert so lange (pro Modell etwa 10 bis 25 Minuten); die Zahlen erscheinen hier, sobald sie fertig ist.','The language model pauses meanwhile (about 10 to 25 minutes per model); the numbers show here once it is done.'))}</span>`+
      ((w.stand||[]).length?`<pre class="mdstand">${esc(w.stand.join('\n'))}</pre>`:`<div class="mut">${esc(t('Startet gerade …','Starting …'))}</div>`)+`</div>`}
// „Lange Gespräche“: the own language model's context store as fixed choices (modelle.PLATZ); the panel checks the
// budget, root restarts the model with it
function mdPlatz(w){const p=w.platz;if(!p||w.laeuft||w.misst)return '';
  const grund={budget:t('Speicher zu knapp','not enough memory'),kontext:t('kann dieses Modell nicht','this model cannot')};
  const zeilen=p.wahl.map(x=>`<label class="row"><input type="radio" name="mdplatz" value="${esc(x.id)}"${x.id===p.jetzt?' checked':''}${x.nein&&x.nein!=='schon'?' disabled':''}> ${esc(x.name)}`+
    `${x.plus_gib?' <span class="mut">(+'+esc(mdGib(x.plus_gib))+')</span>':''}${x.id===p.jetzt?' <span class="mut">· '+esc(t('jetzt','now'))+'</span>':''}${grund[x.nein]?' <span class="mut">· '+esc(grund[x.nein])+'</span>':''}</label>`).join('');
  return `<div class="card"><h3>${esc(t('Lange Gespräche','Long conversations'))}</h3>${zeilen}`+
    `<div class="row"><button type="button" class="b sm" id="mdplatzok">${esc(t('Übernehmen','Apply'))}</button></div>`+
    `<div class="mut vb-note">${esc(t('Alle Gespräche teilen sich einen Gesprächsspeicher. Mehr Platz kostet Speicher, der Bildern, Musik und dem Sehen-Modell fehlt. Das Sprachmodell startet dafür neu.','All conversations share one context store. More room costs memory that pictures, music and the vision model then lack. The language model restarts for it.'))}</div></div>`}
async function mdPost(url,body,frage,method='POST'){if(!confirm(frage))return;const msg=$('mdmsg');msg.textContent='';
  // the answer is the page itself (after „Messen“ already showing the measurement that starts in a moment)
  try{const r=await api(url+(L==='en'?(url.includes('?')?'&':'?')+'lang=en':''),method==='POST'||method==='PUT'||body?{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{method});
    let d=null;try{d=await r.json()}catch(_){}loadModelle(d&&d.arten?d:null)}catch(e){msg.textContent=e.message}}
// „Läuft jetzt“: the memory bar and one tile per kind with the model it runs
let MD_OFFEN='',MD_MEHR=false;const MD_TREFFER={};
// one colored piece per running model (resident first, then system and reserve, then the models on demand striped)
// „Jetzt“ (modellseite._jetzt, Dominik 2026-11-30): the memory measured free now and the foreign model services on the
// same computer; the budget is a plan, their memory is in none, so the bar warns when an on-demand model would not fit now
function mdJetzt(b,j){if(!j||j.frei_gib==null)return {cls:'',text:''};const eng=j.frei_gib<(b.bedarf_max||0);
  const f=(j.fremd||[]).map(n=>'„'+n+'“').join(', ');
  return {cls:eng||f?'warn':'',text:' · '+t('Jetzt gemessen frei: ','Measured free now: ')+mdGib(j.frei_gib)+
    (f?t('. Der fremde Modell-Dienst '+f+' läuft auf diesem Rechner, sein Speicher steht in keinem Budget','. The foreign model service '+f+' runs on this computer, its memory is in no budget'):'')+
    (eng?t('. Ein Modell bei Bedarf (bis '+mdGib(b.bedarf_max)+') passt gerade nicht dazu.','. A model on demand (up to '+mdGib(b.bedarf_max)+') does not fit now.'):'.')}}
function mdBalken(b,j){const teile=b.teile||[],jz=mdJetzt(b,j),belegt=b.fest+b.system+b.reserve,skala=Math.max(b.gesamt||0,belegt+(b.bedarf||0))||1;
  // pictures and music share one place (never both loaded): one striped piece of the bigger one in both colors
  const platz=teile.filter(x=>x.betrieb!=='resident'&&(b.ein_platz||[]).includes(x.art)),geteilt=platz.length>1;
  const seg=(gib,cls,name)=>gib>0?`<i class="${cls}" style="width:${(100*gib/skala).toFixed(2)}%" title="${esc(name+' · '+mdGib(gib))}"></i>`:'';
  const teil=x=>seg(x.gib,'mdf-'+x.art+(x.betrieb==='resident'?'':' mdbb'),x.name);
  const zeichen=(cls,text)=>`<span><i class="${cls}"></i>${esc(text)}</span>`;
  return `<div class="card mdbalken"><div class="row mdzeile"><b>${esc(t('Speicher','Memory'))}</b><span class="mut">${esc(mdGib(belegt)+t(' von ',' of ')+mdGib(b.gesamt)+t(' fest belegt',' taken'))}</span></div>`+
    `<div class="mdbar ${b.regel==='zu_knapp'?'full':b.regel==='ein_platz'?'warn':jz.cls}">${teile.filter(x=>x.betrieb==='resident').map(teil).join('')}`+
    seg(b.system,'mdf-sys',t('System','System'))+seg(b.reserve,'mdf-res',t('Reserve','Reserve'))+teile.filter(x=>x.betrieb!=='resident'&&!(geteilt&&platz.includes(x))).map(teil).join('')+
    (geteilt?seg(Math.max(...platz.map(x=>x.gib)),'mdf-platz mdbb',platz.map(x=>x.name).join(t(' oder ',' or '))):'')+`</div>`+
    `<div class="mut mdlegende">${zeichen('mdf-sys',t('System','System'))}${zeichen('mdf-res',t('Reserve','Reserve'))}${zeichen('mdf-llm mdbb',t('gestreift: bei Bedarf','striped: on demand'))}${geteilt?zeichen('mdf-platz mdbb',t('Bilder oder Musik: ein Platz, nie beide','Pictures or music: one place, never both')):''}</div>`+
    `<div class="mut vb-note">${esc(t('Frei für Modelle bei Bedarf: ','Free for models on demand: ')+mdGib(b.frei))} · ${esc(t(...(MD_REGEL[b.regel]||['',''])))}${esc(jz.text)}</div></div>`}
function mdKurz(m){const x=m.messung||{};return [x.tok_s!=null?x.tok_s+' tok/s':'',mdGib(m.aktiv&&m.gib!=null?m.gib:m.need_gib),m.betrieb==='resident'?'':t('bei Bedarf','on demand')].filter(Boolean).join(' · ')}
function mdKachel(a,w){const m=a.modelle.find(x=>x.aktiv);
  const wahl=w.an&&!w.laeuft&&!w.misst&&(a.modelle.some(x=>!x.aktiv&&(x.waehlbar||x.messbar))||(w.eigene&&['llm','sehen'].includes(a.art)));
  return `<div class="mdkachel${m?' mdf-'+a.art+(m.betrieb==='resident'?'':' mdbb'):''}${MD_OFFEN===a.art?' offen':''}"><span class="mut">${esc(a.name)}</span><b>${esc(m?m.name:t('keins','none'))}</b>`+
    `<span class="mut mdzahl">${esc(m?mdKurz(m):'')}</span>`+
    // Rezept-Abgleich (stage B1b): it runs with other settings than its catalog entry gives now
    (m&&a.art==='llm'&&w.abweichung?`<span><span class="pill warn">${esc(t('Einstellung geändert','Settings changed'))}</span> <button type="button" class="b sm" data-mdn="1">${esc(t('Neu starten','Restart'))}</button></span>`:'')+
    (wahl?`<span><button type="button" class="b sm" data-mdo="${esc(a.art)}" aria-expanded="${MD_OFFEN===a.art}">${esc(MD_OFFEN===a.art?t('Schließen','Close'):t('Wechseln','Switch'))}</button></span>`:'')+`</div>`}
// „Wechseln“: the kind's models as cards
function mdKarte(m,a,w){const x=m.messung||{},probe=['revision','ungeprueft'].includes(m.nein)&&m.messbar;
  const tun=m.aktiv?`<span class="pill ok">${esc(mdLaeuft(m))}</span>`:m.waehlbar?`<button type="button" class="b sm" data-mdw="${esc(a.art)}" data-mdid="${esc(m.id)}">${esc(t('Wechseln','Switch'))}</button>`:
    probe?`<button type="button" class="b sm" data-mdp="${esc(m.id)}">${esc(t('Ausprobieren','Try'))}</button>`:`<span class="mut">${esc(t(...(MD_NEIN[m.nein]||['nicht wählbar','not selectable'])))}</span>`;
  const weg=w.eigene&&m.eigen&&!m.aktiv?` <button type="button" class="b sm danger" data-mde="${esc(m.id)}">${esc(t('Löschen','Delete'))}</button>`:'';
  const nur=m.laden&&!w.laeuft&&!w.misst?` <button type="button" class="b sm" data-mdl="${esc(m.id)}">${esc(t('Nur laden','Fetch only'))}</button>`:'';
  const rez=w.eigene&&m.rezept?` <button type="button" class="b sm" data-mdr="${esc(m.id)}" aria-expanded="${MD_REZEPT===m.id}">${esc(t('Rezept','Recipe'))}</button>`:'';
  const zeile=[x.ok===false?t('Messung abgebrochen','measurement broke off'):x.tok_s!=null?x.tok_s+t(' tok/s gemessen',' tok/s measured')+(m.gemessen_auf?t(' auf ',' on ')+m.gemessen_auf:''):probe?t('noch nicht gemessen','not measured yet'):'',
    (m.gemessen?'':'~')+mdGib(m.aktiv&&m.gib!=null?m.gib:m.need_gib),m.betrieb==='resident'?t('immer geladen','always loaded'):t('bei Bedarf','on demand'),m.lizenz].filter(Boolean).join(' · ');
  return `<div class="mdkarte${!m.aktiv&&!m.waehlbar&&!probe?' aus':''}"><div class="mdkopf"><b>${esc(m.name)}</b>${m.empfohlen?` <span class="pill ok">${ic('star')} ${esc(t('Empfohlen','Recommended'))}</span>`:''}${m.gewerblich?'':` <span class="pill warn">${esc(t('nur privat','private use only'))}</span>`}${m.eigen?` <span class="pill">${esc(t('eigenes','own'))}</span>`:''}</div>`+
    `<div class="mdtun">${tun}${nur}${rez}${weg}</div><div class="mut mdzahl">${esc(zeile)}</div>${MD_REZEPT===m.id?mdRezept(m):''}</div>`}
// Rezept-Editor (stage B1): the own model's engine settings, fixed ranges; saving drops its measurement
const MD_RZ=[['kontext','Kontext (Tokens)','Context (tokens)',2048,262144],['gpu_gib','Speicher (GiB)','Memory (GiB)',1,1024],['max_seqs','Anfragen gleichzeitig','Requests at once',1,16],
  ['mtp','MTP-Tokens (0 = aus)','MTP tokens (0 = off)',0,8],['batched_tokens','Tokens pro Schritt (0 = Standard)','Tokens per step (0 = default)',0,32768],['bilder_pro_frage','Bilder pro Frage (0 = Standard)','Pictures per question (0 = default)',0,8]];
const MD_RW=[['kv_cache_dtype','KV-Cache','KV cache',['','fp8']],['reasoning_parser','Denk-Parser','Reasoning parser',['','qwen3','qwen3_coder','qwen3_xml','hermes','gemma4','llama3_json','mistral','deepseek_r1']],
  ['tool_call_parser','Werkzeug-Parser','Tool parser',['','qwen3','qwen3_coder','qwen3_xml','hermes','gemma4','llama3_json','mistral','deepseek_r1']]];
let MD_REZEPT='',MD_ZEILE='';
function mdRezept(m){const r=m.rezept||{};
  return `<div class="mdrezept">`+MD_RZ.map(([k,de,en,lo,hi])=>`<label>${esc(t(de,en))} <input type="number" data-rz="${k}" min="${lo}" max="${hi}" step="${k==='gpu_gib'?'0.1':'1'}" value="${esc(String(r[k]||0))}"></label>`).join('')+
    MD_RW.map(([k,de,en,l])=>`<label>${esc(t(de,en))} <select data-rz="${k}">${l.map(x=>`<option value="${esc(x)}"${(r[k]||'')===x?' selected':''}>${esc(x||t('keiner','none'))}</option>`).join('')}</select></label>`).join('')+
    `<label>${esc(t('Entwurfsmodell','Draft model'))} <input data-rz="entwurf" maxlength="190" placeholder="anbieter/name" value="${esc(r.entwurf||'')}" autocomplete="off" spellcheck="false"></label>`+
    `<label>${esc(t('Stand des Entwurfsmodells','Draft model commit'))} <input data-rz="entwurf_revision" maxlength="40" value="${esc(r.entwurf_revision||'')}" autocomplete="off" spellcheck="false"></label>`+
    `<div class="row"><button type="button" class="b sm" id="mdrzok">${esc(t('Speichern','Save'))}</button> <button type="button" class="b sm" id="mdrzk">${esc(t('Katalogzeile zeigen','Show catalog line'))}</button></div>`+
    (MD_ZEILE?`<pre class="mdzeile">${esc(MD_ZEILE)}</pre>`:'')+
    `<div class="mut vb-note">${esc(t('Nur feste Bereiche und Wörter. Speichern verwirft die alte Messung: danach „Messen“. Die Katalogzeile kann in den festen Katalog übernommen werden.','Fixed ranges and words only. Saving drops the old measurement: then "Measure". The catalog line can go into the fixed catalog.'))}</div></div>`}
function mdTreffer(art){const l=MD_TREFFER[art];if(!l)return '';if(!l.length)return `<div class="mut vb-note">${esc(t('Nichts gefunden.','Nothing found.'))}</div>`;
  return l.map(h=>`<div class="mdkarte${h.nein?' aus':''}"><div class="mdkopf"><b>${esc(h.repo)}</b>${h.empfohlen?` <span class="pill ok">${ic('star')} ${esc(mdWarum(h))}</span>`:''}${h.gewerblich?'':` <span class="pill warn">${esc(t('nur privat','private use only'))}</span>`}</div>`+
    `<div class="mdtun">${h.nein?`<span class="mut">${esc(t(...(MD_NEIN[h.nein]||['geht nicht','not possible']))+(h.nein==='aufgabe'&&h.aufgabe?' ('+h.aufgabe+')':''))}</span>`:`<button type="button" class="b sm" data-mdh="${esc(h.repo)}">${esc(t('Hinzufügen','Add'))}</button>`}</div>`+
    `<div class="mut mdzahl">${esc([MD_FORMAT[h.format]||'',h.gb!=null?h.gb+' GB':'',h.need_gib!=null?'~'+mdGib(h.need_gib):'',h.lizenz,h.downloads.toLocaleString(L==='en'?'en':'de')+t(' Downloads',' downloads')].filter(Boolean).join(' · '))}</div></div>`).join('')}
function mdWahl(d,w){const a=d.arten.find(x=>x.art===MD_OFFEN);if(!a||!w.an||w.laeuft||w.misst)return '';
  const such=w.eigene&&['llm','sehen','asr','tts'].includes(a.art)?`<h4>${esc(t('Bei Hugging Face suchen','Search Hugging Face'))}</h4><div class="row">`+
    `<input id="mdq" maxlength="60" placeholder="${esc(t('z. B. qwen coder','e.g. qwen coder'))}" aria-label="${esc(t('Suchwort','Search words'))}" autocomplete="off" spellcheck="false">`+
    ` <button type="button" class="b sm" id="mdqs">${esc(t('Suchen','Search'))}</button></div><div class="mdkarten">${mdTreffer(a.art)}</div>`+
    `<div class="mut vb-note">${esc(t('Nur offene Modelle mit safetensors, ohne eigenen Code, mit einer Bauart, die die Engine kennt, und die in den Speicher passen. Geladen wird erst beim Ausprobieren, gepinnt auf den geprüften Stand. Passende stehen oben; den Stern bekommt nach fester Regel der erste, dessen Format dieser Rechner am besten kann (NVFP4, dann FP8) und der neben den laufenden Modellen Platz hat.','Only open models with safetensors, without code of their own, with an architecture the engine knows, that fit into memory. It downloads only when trying it, pinned to the checked state. The fitting ones come first; by a fixed rule the star goes to the first whose format this computer runs best (NVFP4, then FP8) and that has room beside the running models.'))}</div>`:'';
  // an own picture or music file (slot „Bilder“/„Musik“): a .gguf file of a repository on a basis variant
  const ba=(w.basen||{})[a.art];
  const datei=w.eigene&&ba&&a.art==='klein'?mdKleinDatei():w.eigene&&ba?`<h4>${esc(t('Eigene GGUF-Datei','Own GGUF file'))}</h4><div class="row"><input id="mdfr" placeholder="besitzer/modell" aria-label="${esc(t('Hugging-Face-Name','Hugging Face name'))}" autocomplete="off"> `+
    `<input id="mdfd" placeholder="datei.gguf" aria-label="${esc(t('Datei im Repository','File in the repository'))}" autocomplete="off"> <select id="mdfb" aria-label="${esc(t('Grundvariante','Basis'))}">${ba.map(b=>`<option value="${esc(b[0])}">${esc(b[1])}</option>`).join('')}</select> `+
    `<button type="button" class="b sm" id="mdfok">${esc(t('Prüfen und hinzufügen','Check and add'))}</button></div><div class="mut vb-note">${esc(t('Die Datei ersetzt das Hauptmodell der Grundvariante, alles andere bleibt. Vor dem Wechsel prüft der Spark Prüfsumme und Bauart im Dateikopf, danach malt beziehungsweise spielt er eine feste Probe; klappt sie nicht, geht es zurück.','The file replaces the main model of the basis, everything else stays. Before the switch the Spark checks the checksum and the family in the file header, afterwards it paints or plays a fixed probe; if that fails, it goes back.'))}</div>`:'';
  // an own re-ranking model (slot „Kleine Modelle“): one .onnx file of a repository, no basis
function mdKleinDatei(){return `<h4>${esc(t('Eigenes Nachsortier-Modell (ONNX)','Own re-ranking model (ONNX)'))}</h4><div class="row"><input id="mdfr" placeholder="besitzer/modell" aria-label="${esc(t('Hugging-Face-Name','Hugging Face name'))}" autocomplete="off"> `+
  `<input id="mdfd" placeholder="onnx/model_quantized.onnx" aria-label="${esc(t('Datei im Repository','File in the repository'))}" autocomplete="off"> `+
  `<button type="button" class="b sm" id="mdfok">${esc(t('Prüfen und hinzufügen','Check and add'))}</button></div><div class="mut vb-note">${esc(t('Nur für „Treffer nachsortieren“: eine einzelne ONNX-Datei mit tokenizer.json, ohne Code, öffentlich und von derselben Bauart wie die geprüften. Es läuft auf diesem Rechner auf dem Prozessor. Beim ersten Start muss es eine feste Probe bestehen, sonst arbeitet das kleine geprüfte weiter.','Only for "Re-rank hits": one ONNX file with tokenizer.json, no code, public and of the same family as the checked ones. It runs on this computer on the CPU. At its first start it must pass a fixed probe, else the small checked one keeps working.'))}</div>`}
// the checked recommendation for this computer first (modelle.json „empfohlen“), own models only the second way
  const emp=a.modelle.find(m=>m.empfohlen);
  const empf=emp?`<div class="mut vb-note">${ic('star')} ${esc(t('Geprüfte Empfehlung für ','Checked recommendation for ')+(d.geraet||t('diesen Rechner','this computer'))+': '+emp.name+(emp.aktiv?t(' (läuft schon)',' (already running)'):''))}</div>`:'';
  return `<div class="card mdwahl"><h3>${esc(a.name)}: ${esc(t('Modell wählen','choose a model'))}</h3>${empf}${mdRegale(a,w)}`+
    datei+`<div class="mut vb-note">${esc(t('„Ausprobieren“ lädt das Modell falls nötig und misst es (das Sprachmodell pausiert so lange); danach fragt die Seite mit den Zahlen, ob gewechselt wird. Das alte Modell bleibt '+w.tage+' Tage zum Zurückholen.','"Try" downloads the model if needed and measures it (the language model pauses meanwhile); afterwards the page asks with the numbers whether to switch. The old model stays '+w.tage+' days to bring back.'))}</div>${such}</div>`}
// two shelves (Dominik 2026-11-16 „es sollten geprüfte angezeigt werden sowie auch alles mögliche“): the checked catalog
// first (its recommendation in front), then the own models, which only the fixed rules checked
function mdRegale(a,w){const ge=a.modelle.filter(m=>!m.eigen).sort((x,y)=>(y.empfohlen?1:0)-(x.empfohlen?1:0)),ei=a.modelle.filter(m=>m.eigen);
  return (ei.length?`<h4>${esc(t('Geprüft','Checked'))}</h4>`:'')+`<div class="mdkarten">${ge.map(m=>mdKarte(m,a,w)).join('')}</div>`+
    (ei.length?`<h4>${esc(t('Eigene, ungeprüft','Own, unchecked'))}</h4><div class="mut vb-note">${esc(t('Selbst hinzugefügt und nur mit den festen Regeln geprüft (Dateiarten, kein Code, bekannte Bauart, Speicher); wählbar erst nach einer Messung auf diesem Rechner; Hören und Sprechen bestehen beim Wechsel eine feste Probe, sonst geht es zurück.','Added by you and checked only by the fixed rules (file kinds, no code, a known architecture, memory); selectable only after a measurement on this computer; listening and speaking pass a fixed probe when switching, else it goes back.'))}</div><div class="mdkarten">${ei.map(m=>mdKarte(m,a,w)).join('')}</div>`:'')}
// after „Ausprobieren“: the question with the numbers
// Neu verfügbar (modelleneu.py, stage D2): the fitting new models of fixed publishers, a hint; „Hinzufügen“ checks fully
function mdNeu(n,w){if(!n)return '';const l=n.treffer||[];
  return `<div class="card"><h3>${esc(t('Neu verfügbar','Newly available'))}</h3>`+(l.length?`<div class="mdkarten">${l.map(h=>`<div class="mdkarte"><div class="mdkopf"><b>${esc(h.repo)}</b> <span class="mut">${esc(h.art_name)}</span></div>`+
    `<div class="mut mdzahl">${esc([t('vor '+h.tage+' Tagen',h.tage+' days ago'),MD_FORMAT[h.format]||'',h.gb!=null?h.gb+' GB':'',h.need_gib!=null?'~'+mdGib(h.need_gib):'',h.lizenz].filter(Boolean).join(' · '))}</div>`+
    (w.eigene?`<div class="mdtun"><button type="button" class="b sm" data-mdneu="${esc(h.repo)}" data-mdneuart="${esc(h.art)}">${esc(t('Hinzufügen','Add'))}</button></div>`:'')+`</div>`).join('')}</div>`
    :`<div class="mut vb-note">${esc(t('In den letzten 30 Tagen nichts, was die Regeln zulassen.','Nothing in the last 30 days that passes the rules.'))}</div>`)+
    `<div class="mut vb-note">${esc(t('Einmal am Tag von festen Herausgebern, mit den Regeln der Suche geprüft. Geladen wird nichts.','Once a day from fixed publishers, checked by the rules of the search. Nothing is downloaded.'))}</div></div>`}
// Modellsätze (stage B2): the models running now kept under a name, brought back in one step (one switch after the other)
function mdSaetze(d,w){if(!w.an)return '';const l=d.saetze||[],lauf=d.lauf;
  const zeile=s=>`<div class="mdkarte"><div class="mdkopf"><b>${esc(s.name)}</b></div><div class="mut mdzahl">${esc(s.modelle.map(x=>x[1]).join(' · '))}</div>`+
    `<div class="mdtun">${lauf?'':`<button type="button" class="b sm" data-mdsa="${esc(s.name)}">${esc(t('Einstellen','Bring back'))}</button> `}<button type="button" class="b sm" data-mdsw="${esc(s.name)}">${esc(t('Löschen','Delete'))}</button></div></div>`;
  return `<div class="card"><h3>${esc(t('Modellsätze','Model sets'))}</h3>`+
    (lauf?`<div class="mut vb-note">${esc(t('„'+lauf.name+'“ wird eingestellt, noch '+lauf.offen+' Wechsel.','"'+lauf.name+'" is being brought back, '+lauf.offen+' switches left.'))}</div>`:'')+
    `<div class="mdkarten">${l.map(zeile).join('')}</div>`+
    (l.length<(d.max||10)?`<div class="row"><input id="mdsn" maxlength="40" placeholder="${esc(t('z. B. Alltag','e.g. everyday'))}" aria-label="${esc(t('Name des Satzes','Name of the set'))}" autocomplete="off"> <button type="button" class="b sm" id="mdsok">${esc(t('Jetzigen Stand behalten','Keep the current state'))}</button></div>`:'')+
    `<div class="mut vb-note">${esc(t('Ein Satz behält die Modelle, die jetzt je Art laufen. „Einstellen“ wechselt eine Art nach der anderen, jede mit ihrer Prüfung; eine, die nicht geht, wird übersprungen.','A set keeps the models running now per kind. "Bring back" switches one kind after the other, each with its check; one that does not work is skipped.'))}</div></div>`}
// Probetag nach dem Wechsel (probetag.py, stage B2): the fixed quality test after a switch of the language model
const MD_PT={wartet:['wartet, bis das neue Modell antwortet','waits until the new model answers'],laeuft:['der Qualitätstest läuft','the quality test runs'],
  behalten:['bleibt','stays'],ohne_vergleich:['bleibt, vom Modell davor gab es keinen Lauf','stays, there was no run of the model before'],
  zurueck:['war schlechter, zurück zum Modell davor','was worse, back to the model before'],fehler:['kein Ergebnis, das Modell bleibt','no result, the model stays'],
  aus:['ausgeschaltet, nichts entschieden','switched off, nothing decided']};
function mdProbetag(p){if(!p)return '';const z=x=>x?x[0]+'/'+x[1]:'–';
  return `<div class="card"><b>${esc(t('Probetag „'+p.name+'“: ','Trial "'+p.name+'": ')+t(...(MD_PT[p.ergebnis]||MD_PT.fehler)))}</b>`+
    (p.neu||p.vorher?` <span class="mut">${esc(t('Qualitätstest '+z(p.neu)+(p.alt_name?', „'+p.alt_name+'“ vorher '+z(p.vorher):''),'Quality test '+z(p.neu)+(p.alt_name?', "'+p.alt_name+'" before '+z(p.vorher):'')))}</span>`:'')+`</div>`}
function mdProbe(w){const p=w.probe;if(!p||w.laeuft)return '';
  if(!p.fertig)return `<div class="card"><b>${esc(t('„'+p.name+'“ wird ausprobiert.','Trying "'+p.name+'".'))}</b> <span class="mut">${esc(t('Erst laden und messen, dann fragt die Seite hier.','First download and measure, then the page asks here.'))}</span></div>`;
  const weg=`<button type="button" class="b sm" id="mdpv">${esc(t('Verwerfen','Discard'))}</button>`;
  if(!p.ok)return `<div class="card"><b>${esc(t('„'+p.name+'“: die Messung ist abgebrochen.','"'+p.name+'": the measurement broke off.'))}</b> <span class="mut">${esc(t('So läuft es auf dem Spark nicht; das jetzige Modell bleibt. Was passiert ist: Zustand → Logs (Messen).','It does not run on the Spark like this; the current model stays. What happened: Status → Logs (measuring).'))}</span><div class="row">${weg}</div></div>`;
  const vgl=p.tok_s!=null?p.tok_s+' tok/s'+(p.jetzt_tok_s!=null?t(' (jetzt „'+p.jetzt_name+'“: '+p.jetzt_tok_s+' tok/s)',' (now "'+p.jetzt_name+'": '+p.jetzt_tok_s+' tok/s)'):''):'';
  return `<div class="card"><b>${esc(t('„'+p.name+'“ ist gemessen: ','"'+p.name+'" is measured: ')+vgl)}</b> <span class="mut">${esc(p.waehlbar?t('Wechseln?','Switch?'):t('Wechseln geht so nicht (Speicher oder Regel), siehe Karte.','Switching is not possible like this (memory or rule), see the card.'))}</span>`+
    `<div class="row">${p.waehlbar?`<button type="button" class="b sm" data-mdw="${esc(p.art)}" data-mdid="${esc(p.id)}">${esc(t('Wechseln','Switch'))}</button> `:''}${weg}</div></div>`}
async function mdSuchen(){const art=MD_OFFEN,q=($('mdq')||{}).value||'',msg=$('mdmsg');msg.textContent='';if(!q.trim())return;
  try{MD_TREFFER[art]=(await (await api('/api/admin/modelle/eigen/suche',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({art,q:q.trim()})})).json()).treffer||[]}catch(e){msg.textContent=e.message;return}
  loadModelle(MD_SEITE)}
// „Hinzufügen“ from a hit: the full check on the newest commit, then the entry pinned to it
// the full check of one commit (nothing kept): the proposal, or null with the reason under the page's title
async function mdPruefen(body){const msg=$('mdmsg');msg.textContent='';
  try{return (await (await api('/api/admin/modelle/eigen/pruefen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json()).vorschlag}catch(e){msg.textContent=e.message;return null}}
async function mdDazu(repo){const art=MD_OFFEN,v=await mdPruefen({art,repo});if(!v)return;
  MD_TREFFER[art]=(MD_TREFFER[art]||[]).filter(h=>h.repo!==repo);
  mdPost('/api/admin/modelle/eigen',{art,repo,revision:v.revision},t('„'+repo+'“ hinzufügen? Stand '+v.revision.slice(0,12)+', Platte '+v.platte_gb+' GB, Speicher ~'+mdGib(v.need_gib)+', Lizenz '+v.lizenz+'. Geladen wird erst beim Ausprobieren.',
    'Add "'+repo+'"? Commit '+v.revision.slice(0,12)+', disk '+v.platte_gb+' GB, memory ~'+mdGib(v.need_gib)+', licence '+v.lizenz+'. It downloads only when trying it.'))}
async function mdDatei(){const f={art:MD_OFFEN,repo:$('mdfr').value.trim(),datei:$('mdfd').value.trim(),basis:$('mdfb')?$('mdfb').value:''},v=await mdPruefen(f);if(!v)return;
  mdPost('/api/admin/modelle/eigen',Object.assign(f,{revision:v.revision}),t('„'+f.datei+'“ hinzufügen? Stand '+v.revision.slice(0,12)+', Platte '+v.platte_gb+' GB, Speicher ~'+mdGib(v.need_gib)+', Lizenz '+v.lizenz+'.',
    'Add "'+f.datei+'"? Commit '+v.revision.slice(0,12)+', disk '+v.platte_gb+' GB, memory ~'+mdGib(v.need_gib)+', licence '+v.lizenz+'.'))}
function mdKnoepfe(d){const main=$('mdmain');
  main.querySelectorAll('[data-mdw]').forEach(b=>b.onclick=()=>{const m=d.arten.flatMap(y=>y.modelle).find(y=>y.id===b.dataset.mdid);
    mdPost('/api/admin/modelle/wechseln',{art:b.dataset.mdw,id:b.dataset.mdid},b.dataset.mdw==='klein'?t('„'+(m?m.name:b.dataset.mdid)+'“ zum Nachsortieren nehmen? Es lädt bei der nächsten Suche und besteht zuerst eine feste Probe.','Use "'+(m?m.name:b.dataset.mdid)+'" for re-ranking? It loads at the next search and first passes a fixed probe.'):
      t('Zu „'+(m?m.name:b.dataset.mdid)+'“ wechseln? Der Spark lädt und prüft das Modell; das alte bleibt '+d.wechsel.tage+' Tage zum Zurückholen.','Switch to "'+(m?m.name:b.dataset.mdid)+'"? The Spark loads and checks the model; the old one stays '+d.wechsel.tage+' days to bring back.'))});
  main.querySelectorAll('[data-mdm]').forEach(b=>b.onclick=()=>{const m=d.arten.flatMap(y=>y.modelle).find(y=>y.id===b.dataset.mdm);
    mdPost('/api/admin/modelle/messen',{id:b.dataset.mdm},t('„'+(m?m.name:b.dataset.mdm)+'“ messen? Der Spark lädt es falls nötig, das Sprachmodell pausiert für etwa 10 bis 25 Minuten und startet danach wieder. Gewechselt wird nichts.','Measure "'+(m?m.name:b.dataset.mdm)+'"? The Spark downloads it if needed, the language model pauses for about 10 to 25 minutes and starts again afterwards. Nothing is switched.'))});
  if($('mdplatzok'))$('mdplatzok').onclick=()=>{const r=main.querySelector('input[name=mdplatz]:checked'),p=(d.wechsel||{}).platz;if(!r||!p)return;
    if(r.value===p.jetzt){$('mdmsg').textContent=t('Das ist schon eingestellt.','That is set already.');return}
    const n=(p.wahl.find(x=>x.id===r.value)||{}).name||r.value;
    mdPost('/api/admin/modelle/platz',{platz:r.value},t('„'+n+'“ einstellen? Das Sprachmodell startet dafür neu und antwortet ein paar Minuten nicht.','Set "'+n+'"? The language model restarts for it and does not answer for a few minutes.'))};
  if($('mdhfok'))$('mdhfok').onclick=()=>{const v=$('mdhf').value.trim();if(v)mdPost('/api/admin/modelle/hftoken',{token:v},t('Den Token auf dem Modell-Rechner speichern?','Save the token on the model computer?'),'PUT')};
  if($('mdhfweg'))$('mdhfweg').onclick=()=>mdPost('/api/admin/modelle/hftoken',null,t('Den Hugging-Face-Token vom Modell-Rechner löschen? Widerrufen kannst du ihn auf Hugging Face.','Delete the Hugging Face token from the model computer? You revoke it on Hugging Face.'),'DELETE');
  main.querySelectorAll('[data-mdl]').forEach(b=>b.onclick=()=>{const m=d.arten.flatMap(a=>a.modelle).find(x=>x.id===b.dataset.mdl);
    mdPost('/api/admin/modelle/laden',{id:b.dataset.mdl},t('„'+(m?m.name:b.dataset.mdl)+'“ schon jetzt laden und prüfen? Das laufende Modell läuft weiter; gewechselt wird nichts.','Fetch and check "'+(m?m.name:b.dataset.mdl)+'" now? The running model keeps running; nothing is switched.'))});
  if($('mdhlok'))$('mdhlok').onclick=()=>{const repo=$('mdhl').value.trim(),rev=$('mdhlr').value.trim();if(!repo)return;
    mdPost('/api/admin/modelle/herunterladen',{repo,revision:rev},t('„'+repo+'“ herunterladen? Nur erlaubte Dateiarten; laufen wird es erst, wenn ein Programm des Sparks es prüft.','Download "'+repo+'"? Only allowed file kinds; it runs only once a program of the Spark checks it.'))};
  main.querySelectorAll('[data-mdbw]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/bibliothek',{repo:b.dataset.mdbw,revision:b.dataset.mdbr},t('Den losen Stand von „'+b.dataset.mdbw+'“ von der Platte löschen? Kein Modell im Katalog braucht ihn.','Delete the loose commit of "'+b.dataset.mdbw+'" from the disk? No model in the catalog needs it.'),'DELETE'));
  main.querySelectorAll('[data-mdn]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/neustart',{},t('Das Sprachmodell mit den Einstellungen aus dem Katalog neu starten? Es antwortet dafür ein paar Minuten nicht.','Restart the language model with the settings from the catalog? It does not answer for a few minutes.')));
  main.querySelectorAll('[data-mdz]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/zurueck',{art:b.dataset.mdz},t('Das vorige Modell zurückholen?','Bring back the previous model?')));
  main.querySelectorAll('[data-mde]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/eigen/'+encodeURIComponent(b.dataset.mde),null,t('Dieses eigene Modell aus der Liste und von der Platte löschen?','Delete this own model from the list and from the disk?'),'DELETE'));
  main.querySelectorAll('[data-mdo]').forEach(b=>b.onclick=()=>{MD_OFFEN=MD_OFFEN===b.dataset.mdo?'':b.dataset.mdo;loadModelle(MD_SEITE)});
  main.querySelectorAll('[data-mdp]').forEach(b=>b.onclick=()=>{const m=d.arten.flatMap(y=>y.modelle).find(y=>y.id===b.dataset.mdp);
    mdPost('/api/admin/modelle/messen',{id:b.dataset.mdp,probe:true},t('„'+(m?m.name:b.dataset.mdp)+'“ ausprobieren? Der Spark lädt es falls nötig und misst es; das Sprachmodell pausiert für etwa 10 bis 25 Minuten. Danach fragt die Seite, ob gewechselt wird.','Try "'+(m?m.name:b.dataset.mdp)+'"? The Spark downloads it if needed and measures it; the language model pauses for about 10 to 25 minutes. Afterwards the page asks whether to switch.'))});
  main.querySelectorAll('[data-mdh]').forEach(b=>b.onclick=()=>mdDazu(b.dataset.mdh));
  if($('mdfok'))$('mdfok').onclick=mdDatei;
  main.querySelectorAll('[data-mdneu]').forEach(b=>b.onclick=()=>{MD_OFFEN=b.dataset.mdneuart;mdDazu(b.dataset.mdneu)});
  if($('mdsok'))$('mdsok').onclick=()=>{const n=$('mdsn').value.trim();if(n)mdPost('/api/admin/modelle/saetze',{name:n},t('Die jetzigen Modelle als „'+n+'“ behalten?','Keep the current models as "'+n+'"?'))};
  main.querySelectorAll('[data-mdsa]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/saetze/anwenden',{name:b.dataset.mdsa},t('„'+b.dataset.mdsa+'“ einstellen? Der Spark wechselt eine Art nach der anderen; das dauert je Wechsel einige Minuten.','Bring back "'+b.dataset.mdsa+'"? The Spark switches one kind after the other; each switch takes a few minutes.')));
  main.querySelectorAll('[data-mdsw]').forEach(b=>b.onclick=()=>mdPost('/api/admin/modelle/saetze?name='+encodeURIComponent(b.dataset.mdsw),null,t('„'+b.dataset.mdsw+'“ löschen? Die Modelle bleiben.','Delete "'+b.dataset.mdsw+'"? The models stay.'),'DELETE'));
  main.querySelectorAll('[data-mdr]').forEach(b=>b.onclick=()=>{MD_REZEPT=MD_REZEPT===b.dataset.mdr?'':b.dataset.mdr;MD_ZEILE='';loadModelle(MD_SEITE)});
  if($('mdrzok'))$('mdrzok').onclick=()=>{const f={};main.querySelectorAll('.mdrezept [data-rz]').forEach(x=>{f[x.dataset.rz]=x.type==='number'?Number(x.value||0):x.value.trim()});
    mdPost('/api/admin/modelle/eigen/'+encodeURIComponent(MD_REZEPT)+'/rezept',f,t('Rezept speichern? Die alte Messung gilt dann nicht mehr; danach neu messen.','Save the recipe? The old measurement no longer counts; measure again afterwards.'),'PUT')};
  if($('mdrzk'))$('mdrzk').onclick=async()=>{try{MD_ZEILE=(await (await api('/api/admin/modelle/eigen/'+encodeURIComponent(MD_REZEPT)+'/katalogzeile')).json()).zeile||''}catch(e){$('mdmsg').textContent=e.message;return}loadModelle(MD_SEITE)};
  if($('mdqs')){$('mdqs').onclick=mdSuchen;$('mdq').onkeydown=e=>{if(e.key==='Enter')mdSuchen()}}
  if($('mdpv'))$('mdpv').onclick=()=>mdPost('/api/admin/modelle/probe',null,t('Die Frage zum ausprobierten Modell verwerfen? Gewechselt wird nichts.','Discard the question about the tried model? Nothing is switched.'),'DELETE');
  const mehr=$('mdmehr');if(mehr)mehr.ontoggle=()=>{MD_MEHR=mehr.open}}
// Startprotokoll (stage B1d): per kind the last starts, how long until it answered, how much context fits
function mdStarts(d){const st=d.starts||[];if(!st.length)return '';
  const zahl=n=>n==null?'–':Number(n).toLocaleString(L==='en'?'en':'de');
  return `<div><h3>${esc(t('Letzte Starts','Last starts'))}</h3>`+st.map(a=>`<table class="mdstarts"><caption>${esc(a.name)}</caption><thead><tr><th>${esc(t('Wann','When'))}</th><th>${esc(t('Modell','Model'))}</th>`+
    `<th class="n">${esc(t('Speicher','Memory'))}</th><th class="n">${esc(t('Kontext','Context'))}</th><th class="n">${esc(t('Bereit nach','Ready after'))}</th><th class="n">${esc(t('Platz (Tokens)','Room (tokens)'))}</th></tr></thead><tbody>`+
    a.starts.map(x=>`<tr><td>${esc(new Date(x.zeit*1000).toLocaleString(L==='en'?'en':'de'))}</td><td>${esc(x.name)}${x.geraet?` <span class="mut">${esc(x.geraet)}</span>`:''}</td>`+
      `<td class="n">${esc(mdGib(x.gpu_gib))}</td><td class="n">${esc(zahl(x.kontext))}</td><td class="n">${esc(x.bereit_s!=null?Math.round(x.bereit_s/60*10)/10+' min':'–')}</td><td class="n">${esc(zahl(x.kv_tokens))}</td></tr>`).join('')+
    `</tbody></table>`).join('')+`<div class="mut vb-note">${esc(t('„Platz“: so viele Tokens passen in den Gesprächsspeicher, alle Gespräche zusammen.','“Room”: this many tokens fit into the context store, all conversations together.'))}</div></div>`}
// the admin's Hugging Face token (stage B1c): faster downloads and models whose terms the admin accepted; kept only
// on the computer the models run on, the page sees only whether one is set
// Fremde Modell-Dienste (fremdseite.py, plan E6): own endpoint, own card; never a key, the panel decides by fixed rules
let MD_FREMD_LISTE={};
async function mdFremdApi(url,method,body){const msg=$('mdmsg');msg.textContent='';
  try{const r=await api(url+(L==='en'?'?lang=en':''),body?{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{method});return await r.json()}catch(e){msg.textContent=e.message;return null}}
function mdFremdKarte(x,d){const s=x.status||{},l=MD_FREMD_LISTE[x.id];
  const st=s.t?(s.ok?`<span class="pill ok">${esc(t('erreichbar','reachable'))}</span>`+(s.ms!=null?` <span class="mut">${s.ms} ms${s.tok_s?' · '+s.tok_s+' tok/s':''}</span>`:''):`<span class="pill warn">${esc(t('Problem','problem'))}</span>`):'';
  const nutzung=[d.wahl===x.id?t('für alle','for everyone'):'',d.ersatz===x.id?t('Ersatz','fallback'):''].filter(Boolean).join(' · ');
  return `<div class="card"><b>${esc(x.name)}</b> <span class="pill">${esc(t('fremd, ungeprüft','foreign, unchecked'))}</span> ${st}`+
    `<div class="mut">${esc(x.url)} · ${esc(x.https?t('https','https'):t('ohne https: der Text geht unverschlüsselt durchs Heimnetz','without https: the text crosses the home network unencrypted'))}${x.schluessel?' · '+esc(t('mit Schlüssel','with key')):''}</div>`+
    `<div class="row">${x.geprueft?`<span class="pill ok">${esc(t('läuft: ','running: ')+x.modell)}</span>`+(nutzung?` <span class="pill">${esc(nutzung)}</span>`:''):esc(t('Noch kein geprüftes Modell.','No checked model yet.'))}</div>`+
    (x.geprueft&&d.an?`<div class="row"><label><input type="checkbox" data-mdfe="${esc(x.id)}"${x.einordnung?' checked':''}> ${esc(t('Einordnung (System One) über diesen Dienst, solange das eigene Sprachmodell aus ist','Classification (System One) through this service while the own language model is off'))}</label></div>`:'')+
    ((x.lanes||[]).length>1?`<div class="mut">${esc(t('Geprüft: ','Checked: ')+x.lanes.join(', ')+t('. Wechselt der Dienst auf eines davon, folgt der Spark von selbst.','. When the service switches to one of them, the Spark follows by itself.'))}</div>`:'')+
    (d.an?`<div class="row">`+(l?`<select id="mdfm_${esc(x.id)}" aria-label="${esc(t('Modell','Model'))}">${l.map(m=>`<option${m===x.modell?' selected':''}>${esc(m)}</option>`).join('')}</select> <button type="button" class="b sm" data-mdfp="${esc(x.id)}">${esc(t('Prüfen','Check'))}</button>`:
      `<button type="button" class="b sm" data-mdfl="${esc(x.id)}">${esc(t('Modelle holen','Get models'))}</button>`)+
      ` <button type="button" class="b sm danger" data-mdfx="${esc(x.id)}">${esc(t('Löschen','Delete'))}</button></div>`:'')+`</div>`}
function mdFremdWahl(d){const ok=d.dienste.filter(x=>x.geprueft);if(!d.an||!ok.length)return '';
  const sel=(id,v,leer)=>`<select id="${id}">${[['',leer]].concat(ok.map(x=>[x.id,x.name+' · '+x.modell])).map(([k,n])=>`<option value="${esc(k)}"${k===v?' selected':''}>${esc(n)}</option>`).join('')}</select>`;
  return `<div class="row"><label>${esc(t('Für alle','For everyone'))} ${sel('mdfwahl',d.wahl,t('eigenes Sprachmodell','own language model'))}</label> <label>${esc(t('Ersatz, wenn der Modell-Rechner weg ist','Fallback while the model computer is gone'))} ${sel('mdfersatz',d.ersatz,t('keiner','none'))}</label> <button type="button" class="b sm" id="mdfwok">${esc(t('Übernehmen','Apply'))}</button></div>`+
    `<div class="mut vb-note">${esc(t('Qualitätstest, Probetag, System One und das Hilfsmodell bleiben beim eigenen Modell. System One fragt den Dienst nur mit „Einordnung“ und nur, solange das eigene Modell aus ist.','The quality test, the trial, System One and the helper model stay with the own model. System One asks the service only with „Einordnung“ and only while the own model is off.'))}</div>`}
async function mdFremd(daten){const box=$('mdfremd');if(!box)return;let d=daten;
  if(!d)try{d=await (await api('/api/admin/modelle/fremd')).json()}catch(_){box.innerHTML='';return}
  if(!d.an&&!d.dienste.length){box.innerHTML='';return}
  felderNeu(box,`<div class="card"><h3>${esc(t('Fremde Modell-Dienste','Foreign model services'))}</h3>`+
    (d.an?'':`<div class="mut vb-note">${esc(t('Aus: Funktionen → Fremde Modell-Dienste einschalten. Bis dahin fragt das Panel das eigene Modell.','Off: switch on Features → Foreign model services. Until then the panel asks its own model.'))}</div>`)+
    d.dienste.map(x=>mdFremdKarte(x,d)).join('')+mdFremdWahl(d)+
    (d.an&&d.dienste.length<d.max?`<details><summary>${esc(t('Hinzufügen (Ollama, LM Studio)','Add (Ollama, LM Studio)'))}</summary><div class="row"><input id="mdfn" maxlength="30" placeholder="${esc(t('Name, z. B. Mac Studio','Name, e.g. Mac Studio'))}" aria-label="Name" autocomplete="off"> `+
      `<input id="mdfu" placeholder="http://192.168.178.20:11434/v1" aria-label="${esc(t('Adresse','Address'))}" autocomplete="off"> <input type="password" id="mdfk" placeholder="${esc(t('Schlüssel (optional)','Key (optional)'))}" aria-label="${esc(t('Schlüssel','Key'))}" autocomplete="off"> <button type="button" class="b sm" id="mdfok">${esc(t('Hinzufügen','Add'))}</button></div>`+
      `<div class="mut vb-note">${esc(t('Eine feste IP im Heimnetz mit Port: Ollama 11434, LM Studio 1234. Der Schlüssel steht nie auf einer Seite und nie im Log.','A fixed IP in the home network with a port: Ollama 11434, LM Studio 1234. The key never shows on a page or in a log.'))}</div></details>`:'')+`</div>`);
  const neu=x=>{if(x)mdFremd(x)};
  if($('mdfok'))$('mdfok').onclick=async()=>neu(await mdFremdApi('/api/admin/modelle/fremd','PUT',{id:'',name:$('mdfn').value.trim(),url:$('mdfu').value.trim(),key:$('mdfk').value}));
  if($('mdfwok'))$('mdfwok').onclick=async()=>neu(await mdFremdApi('/api/admin/modelle/fremd/wahl','POST',{wahl:$('mdfwahl').value,ersatz:$('mdfersatz').value}));
  box.querySelectorAll('[data-mdfl]').forEach(b=>b.onclick=async()=>{const r=await mdFremdApi('/api/admin/modelle/fremd/modelle','POST',{id:b.dataset.mdfl});if(r){MD_FREMD_LISTE[b.dataset.mdfl]=r.modelle;mdFremd(d)}});
  box.querySelectorAll('[data-mdfp]').forEach(b=>b.onclick=async()=>{const id=b.dataset.mdfp;b.disabled=true;b.textContent=t('prüft …','checking …');
    const r=await mdFremdApi('/api/admin/modelle/fremd/pruefen','POST',{id,modell:$('mdfm_'+id).value});delete MD_FREMD_LISTE[id];mdFremd(r||null)});
  box.querySelectorAll('[data-mdfe]').forEach(b=>b.onchange=async()=>{b.disabled=true;const r=await mdFremdApi('/api/admin/modelle/fremd/einordnung','POST',{id:b.dataset.mdfe,an:b.checked});mdFremd(r||null)});
  box.querySelectorAll('[data-mdfx]').forEach(b=>b.onclick=async()=>{if(confirm(t('Diesen Dienst und seinen Schlüssel löschen?','Delete this service and its key?')))neu(await mdFremdApi('/api/admin/modelle/fremd/'+encodeURIComponent(b.dataset.mdfx),'DELETE'))})}
function mdHf(d){const h=d.hf_token;if(!h)return '';
  return `<div><h3>${esc(t('Hugging-Face-Token','Hugging Face token'))}</h3>`+(h.gesetzt?
    `<div class="row"><span class="pill ${h.abgelehnt?'warn':'ok'}">${esc(h.abgelehnt?t('abgelehnt: neuen eintragen','refused: enter a new one'):t('gesetzt','set'))}</span>`+
      `${h.seit?` <span class="mut">${esc(t('seit ','since ')+new Date(h.seit*1000).toLocaleDateString(L==='en'?'en':'de'))}</span>`:''} <button type="button" class="b sm danger" id="mdhfweg">${esc(t('Löschen','Delete'))}</button></div>`:'')+
    (!h.gesetzt||h.abgelehnt?`<div class="row"><input type="password" id="mdhf" autocomplete="off" placeholder="hf_…" aria-label="${esc(t('Hugging-Face-Token','Hugging Face token'))}"> <button type="button" class="b sm" id="mdhfok">${esc(t('Speichern','Save'))}</button></div>`:'')+
    `<div class="mut vb-note">${esc(t('Ein Token mit Leserechten (huggingface.co → Settings → Access Tokens, Typ „Read“). Damit laden Modelle schneller, und Modelle mit Freigabe (z. B. Llama) gehen, sobald du ihren Bedingungen auf Hugging Face zugestimmt hast. Er bleibt nur auf dem Modell-Rechner und steht nie im Log.','A token with read access (huggingface.co → Settings → Access Tokens, type “Read”). Models then download faster, and models that need an approval (e.g. Llama) work once you accepted their terms on Hugging Face. It stays only on the model computer and never appears in a log.'))}</div></div>`}
// Modell-Bibliothek (stage B1c): every model commit on the disk, who needs it; only a loose one can go
function mdBib(d){const b=d.bibliothek||[],w=d.wechsel||{};
  // „Nur herunterladen“ (stage B1c): any public model, or one with an approval and the token; nothing runs it yet
  const holen=w.eigene&&!w.laeuft&&!w.misst?`<div class="row"><input id="mdhl" placeholder="besitzer/modell" aria-label="${esc(t('Hugging-Face-Name','Hugging Face name'))}" autocomplete="off"> <input id="mdhlr" placeholder="${esc(t('Stand (leer = neuester)','commit (empty = newest)'))}" aria-label="${esc(t('Stand','Commit'))}" autocomplete="off" size="14"> <button type="button" class="b sm" id="mdhlok">${esc(t('Nur herunterladen','Download only'))}</button></div>`+
    `<div class="mut vb-note">${esc(t('Lädt jedes öffentliche Modell (oder eines mit Freigabe und Token) auf einem festen Stand, nur safetensors, GGUF, ONNX und Textdateien, nie Python-Code oder Pickle, wenn danach noch 20 GB frei bleiben. Es liegt dann nur auf der Platte, bis ein Programm des Sparks es prüft.','Downloads any public model (or one with an approval and the token) on a pinned commit, only safetensors, GGUF, ONNX and text files, never Python code or pickle, if 20 GB stay free afterwards. It then only sits on the disk until a program of the Spark checks it.'))}</div>`:'';
  if(!b.length)return holen?`<div><h3>${esc(t('Bibliothek auf der Platte','Library on the disk'))}</h3>${holen}</div>`:'';
  const frei=b.filter(x=>x.lose).reduce((n,x)=>n+x.gib,0);
  return `<div><h3>${esc(t('Bibliothek auf der Platte','Library on the disk'))}</h3><table class="mdstarts"><thead><tr><th>${esc(t('Modell','Model'))}</th><th>${esc(t('Stand','Commit'))}</th><th class="n">${esc(t('Platte','Disk'))}</th><th>${esc(t('Für','For'))}</th><th></th></tr></thead><tbody>`+
    b.map(x=>`<tr><td>${esc(x.repo)}</td><td><code>${esc(x.revision.slice(0,12))}</code></td><td class="n">${esc(mdGib(x.gib))}</td>`+
      `<td>${x.laeuft?`<span class="pill ok">${esc(t('läuft','running'))}</span> `:''}${x.geladen?`<span class="pill">${esc(t('heruntergeladen','downloaded'))}</span>`:x.lose?`<span class="pill warn">${esc(t('lose','loose'))}</span>`:esc(x.namen.join(', '))}</td>`+
      `<td>${x.lose?`<button type="button" class="b sm danger" data-mdbw="${esc(x.repo)}" data-mdbr="${esc(x.revision)}">${esc(t('Löschen','Delete'))}</button>`:''}</td></tr>`).join('')+
    `</tbody></table>${holen}<div class="mut vb-note">${esc(frei?t('„lose“: kein Modell im Katalog braucht diesen Stand mehr (ein älterer Stand nach einem Update, ein entferntes Modell). Zusammen ','“loose”: no model in the catalog needs this commit any more (an older one after an update, a removed model). Together ')+mdGib(frei)+t(' frei zu machen.',' to free.'):t('Jeder Stand gehört zu einem Modell im Katalog.','Every commit belongs to a model in the catalog.'))}</div></div>`}
let MD_SEITE=null;
async function loadModelle(daten){const main=$('mdmain'),msg=$('mdmsg');if(!main)return;msg.textContent='';
  let d=daten;if(!d)try{d=await (await api('/api/admin/modelle'+(L==='en'?'?lang=en':''))).json()}catch(e){msg.textContent=e.message;return}
  const w=d.wechsel||{};
  MD_SEITE=d;if(MD_OFFEN&&!d.arten.some(a=>a.art===MD_OFFEN))MD_OFFEN='';
  felderNeu(main,mdWechsel(w)+mdProbe(w)+mdProbetag(d.probetag)+mdBalken(d.budget,d.jetzt)+mdNeu(d.neu,w)+mdSaetze(d,w)+'<div id="mdfremd"></div>'+`<div class="mdkacheln">${d.arten.filter(a=>a.modelle.length).map(a=>mdKachel(a,w)).join('')}</div>`+mdWahl(d,w)+
    `<details class="mdmehr" id="mdmehr"${MD_MEHR?' open':''}><summary>${esc(t('Mehr: Lange Gespräche, Messwerte, Messen, Zurückholen, letzte Starts, Bibliothek, Hugging-Face-Token','More: long conversations, measurements, measuring, bringing back, last starts, library, Hugging Face token'))}</summary>`+
    `<div class="vb-two">${mdPlatz(w)}${mdBudget(d.budget)}${d.arten.map(a=>mdArt(a,w,d)).join('')}${mdStarts(d)}${mdBib(d)}${mdHf(d)}</div>`+
    `<div class="mut vb-note">${d.geraet?esc(t('Gerät: ','Computer: ')+d.geraet)+' · ':''}${esc(d.messung_zeit?t('Letzte Messung: ','Last measurement: ')+new Date(d.messung_zeit*1000).toLocaleString(L==='en'?'en':'de'):t('Noch keine Messung. „Messen“ beim Modell (mit Funktionen → Modelle wechseln) oder auf dem Spark: sudo speech-spark modelle messen','No measurement yet. „Measure“ at the model (with Features → Routing models) or on the Spark: sudo speech-spark modelle messen'))}`+
    ` · ${esc(t('„~“ heißt geschätzt.','“~” means estimated.'))}</div></details>`);
  mdKnoepfe(d);mdFremd();if(typeof labelTables==='function')labelTables();
  clearTimeout(window.mdTick);const st=w.start&&!w.start.ende;if(w.laeuft||w.misst||st)window.mdTick=setTimeout(()=>{if($('mdmain')&&$('mdmain').offsetParent)loadModelle()},w.misst||st?8000:15000)}
