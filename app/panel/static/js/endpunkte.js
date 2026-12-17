// Einstellungen → Endpunkte (endpunkteseite.py, Dominik 2026-12-17 „1a 2b 3a 4b 5a 6b“): for every kind of model the
// OpenAI-compatible service in the home network, a main one and an Ersatz. The page shows what the panel stores, never
// a key (only whether one is set); saving, checking and deleting ask for the code (stufen.py). A changed address counts
// as „nicht geprüft“ until „Prüfen“ passed; an https service is pinned to the fingerprint the admin confirmed.
const EP={arten:[],weg:30,modelle:{}};
const epQ=()=>L==='en'?'?lang=en':'';
const epSay=(x,bad)=>{const m=$('epmsg');if(!m)return;m.textContent=x||'';m.classList.toggle('err',!!bad)};
// the state of one slot in fixed words: not set, gone, checked, not checked, no answer
function epStand(x){if(!x)return ['',t('nicht eingerichtet','not set up')];
  if(x.weg)return ['bad',t('weg','gone')];
  if(!x.geprueft)return ['warn',t('nicht geprüft','not checked')];
  if(x.ok===false)return ['warn',t('keine Antwort','no answer')];
  return ['ok',t('geprüft','checked')+(x.ms!=null?' · '+x.ms+' ms':'')]}
function epField(lbl,el,hint){const w=document.createElement('label');w.className='epf';const s=document.createElement('span');s.textContent=lbl;w.append(s,el);
  if(hint){const h=document.createElement('small');h.className='mut';h.textContent=hint;w.appendChild(h)}return w}
function epInput(v,ph,type){const i=document.createElement('input');i.className='wide';i.type=type||'text';i.autocomplete='off';i.value=v||'';if(ph)i.placeholder=ph;i.maxLength=300;return i}
// one slot (main or Ersatz) of one kind: the form and its buttons
function epSlot(row,ersatz){const x=ersatz?row.ersatz:row.haupt,art=row.art,box=document.createElement('div');box.className='epslot';
  const [lv,wd]=ersatz||!row.wie_llm?epStand(x):['ok',t('wie Sprachmodell','like the language model')];
  const hd=document.createElement('div');hd.className='ephd';const b=document.createElement('b');b.textContent=ersatz?t('Ersatz','Ersatz'):t('Haupt-Endpunkt','Main endpoint');
  const p=document.createElement('span');p.className='pill '+lv;p.textContent=wd;hd.append(b,p);box.appendChild(hd);
  const url=epInput(x&&x.url,'http://192.168.178.20:8000/v1');
  const key=epInput('',x&&x.schluessel?t('gesetzt, leer lassen behält ihn','set, leave empty to keep it'):t('ohne Schlüssel','no key'),'password');
  const mod=epInput(x?x.modell:(ersatz?'':row.modell),t('leer = das erste, das der Dienst nennt','empty = the first the service lists'));
  const dl=document.createElement('datalist');dl.id='epdl-'+art+(ersatz?'-e':'');mod.setAttribute('list',dl.id);
  (EP.modelle[dl.id]||[]).forEach(n=>{const o=document.createElement('option');o.value=n;dl.appendChild(o)});
  const fp=epInput(x&&x.fp,'AB:CD:…');
  box.append(epField(t('Adresse','Address'),url,!ersatz&&row.wie_llm?t('Leer: die Adresse des Sprachmodells mit eigenem Modellnamen.','Empty: the language model\'s address with an own model name.'):''));
  const warn=document.createElement('div');warn.className='fh epwarn';box.appendChild(warn);
  const http=()=>{warn.textContent=/^http:/i.test(url.value.trim())?t('Ohne https geht alles unverschlüsselt durchs Heimnetz.','Without https everything crosses the home network unencrypted.'):''};
  url.addEventListener('input',http);http();
  box.append(epField(t('Schlüssel','Key'),key),epField(t('Modell','Model'),mod),dl);
  let stimme=null;
  if(art==='tts'){const vs=(x&&x.stimmen)||[];stimme=document.createElement('select');stimme.className='wide';
    const cur=(x&&x.stimme)||'';stimme.add(new Option(t('(Standard des Dienstes)','(service default)'),''));
    for(const v of new Set([...vs,...(cur?[cur]:[])]))stimme.add(new Option(v,v));stimme.value=cur;
    box.appendChild(epField(t('Stimme','Voice'),stimme,vs.length?'':t('„Prüfen“ holt die Stimmen des Dienstes.','„Check“ fetches the service\'s voices.')))}
  const fpf=epField(t('Fingerabdruck des Zertifikats (SHA-256)','Certificate fingerprint (SHA-256)'),fp,x&&x.gepinnt?t('gepinnt: nur dieses Zertifikat gilt','pinned: only this certificate counts'):t('nur bei https; „Zertifikat lesen“ holt ihn, du vergleichst ihn mit dem Dienst','https only; „Read certificate“ fetches it, you compare it with the service'));
  box.appendChild(fpf);const fpShow=()=>{fpf.hidden=!/^https:/i.test(url.value.trim())};url.addEventListener('input',fpShow);fpShow();
  const body=()=>{const o={art,ersatz,url:url.value.trim(),modell:mod.value.trim(),fp:/^https:/i.test(url.value.trim())?fp.value.trim():''};
    if(key.value)o.key=key.value;if(stimme)o.stimme=stimme.value;return o};
  const acts=document.createElement('div');acts.className='row epacts';
  const btn=(txt,fn,cls)=>{const k=document.createElement('button');k.type='button';k.className='b'+(cls?' '+cls:'');k.textContent=txt;
    k.onclick=async()=>{k.disabled=true;epSay('');try{await fn()}catch(e){epSay(e.message,true)}k.disabled=false};acts.appendChild(k);return k};
  btn(t('Speichern','Save'),async()=>{const d=await (await api('/api/admin/endpunkte'+epQ(),xjson('PUT',body()))).json();key.value='';epDraw(d);epSay(t('Gespeichert. Jetzt „Prüfen“.','Saved. Now „Check“.'))},'p');
  if(x||(!ersatz&&row.wie_llm)){
    btn(t('Prüfen','Check'),async()=>{epSay(t('prüft … (ein großes Modell lädt manchmal erst)','checking … (a big model may load first)'));
      const d=await (await api('/api/admin/endpunkte/pruefen'+epQ(),xjson('POST',{art,ersatz,modell:mod.value.trim()}))).json();epDraw(d);
      const z=d.zahlen||{};epSay(t('Geprüft','Checked')+(z.ms!=null?' · '+z.ms+' ms':'')+(z.stimmen?' · '+z.stimmen+t(' Stimmen',' voices'):''))});
    btn(t('Modelle holen','Fetch models'),async()=>{const d=await (await api('/api/admin/endpunkte/modelle'+epQ(),xjson('POST',{art,ersatz}))).json();
      EP.modelle[dl.id]=d.modelle||[];dl.textContent='';EP.modelle[dl.id].forEach(n=>{const o=document.createElement('option');o.value=n;dl.appendChild(o)});
      epSay(t(`Der Dienst nennt ${EP.modelle[dl.id].length} Modelle.`,`The service lists ${EP.modelle[dl.id].length} models.`));mod.focus()})}
  const cert=btn(t('Zertifikat lesen','Read certificate'),async()=>{const d=await (await api('/api/admin/endpunkte/zertifikat'+epQ(),xjson('POST',{url:url.value.trim()}))).json();
    fp.value=d.fp||'';epSay(t('Fingerabdruck geholt. Vergleiche ihn mit dem Dienst, dann „Speichern“.','Fingerprint fetched. Compare it with the service, then „Save“.'))});
  const certShow=()=>{cert.hidden=!/^https:/i.test(url.value.trim())};url.addEventListener('input',certShow);certShow();
  if(x&&x.schluessel)btn(t('Schlüssel entfernen','Remove key'),async()=>{const o=body();o.key='';epDraw(await (await api('/api/admin/endpunkte'+epQ(),xjson('PUT',o))).json());epSay(t('Schlüssel entfernt.','Key removed.'))});
  if(x||(!ersatz&&row.modell))btn(t('Löschen','Delete'),async()=>{if(!confirm(t('Diesen Endpunkt löschen?','Delete this endpoint?')))return;
    epDraw(await (await api(`/api/admin/endpunkte/${encodeURIComponent(art)}?ersatz=${ersatz?'true':'false'}`+(L==='en'?'&lang=en':''),{method:'DELETE'})).json());epSay(t('Gelöscht.','Deleted.'))});
  box.appendChild(acts);return box}
function epDraw(d){if(d){EP.arten=d.arten||[];if(d.weg_s)EP.weg=d.weg_s}const box=$('epbox');if(!box)return;box.textContent='';
  for(const row of EP.arten){const c=document.createElement('div');c.className='epart';c.id='ep-'+row.art;
    const h=document.createElement('h3');h.className='sec';h.textContent=t(row.name[0],row.name[1]);c.appendChild(h);
    c.appendChild(epSlot(row,false));
    const det=document.createElement('details');det.className='adv';det.open=!!row.ersatz;const s=document.createElement('summary');
    s.textContent=t('Ersatz','Ersatz');const m=document.createElement('span');m.className='mut';
    m.textContent=' · '+t(`übernimmt, wenn der Haupt-Endpunkt ${EP.weg} s weg ist`,`takes over when the main endpoint is gone for ${EP.weg} s`);s.appendChild(m);det.appendChild(s);
    if(row.haupt||row.wie_llm)det.appendChild(epSlot(row,true));else{const n=document.createElement('div');n.className='fh';n.textContent=t('Erst den Haupt-Endpunkt eintragen.','Enter the main endpoint first.');det.appendChild(n)}
    c.appendChild(det);box.appendChild(c)}}
async function epLoad(){if(!$('epbox')||!ADMIN)return;try{epDraw(await (await api('/api/admin/endpunkte')).json())}catch(e){epSay(e.message,true)}}
window.epLoad=epLoad;
if(document.getElementById('pane-end')&&$('pane-end').classList.contains('on'))epLoad();
