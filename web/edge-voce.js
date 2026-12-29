/* Pagina nascosta che Viva voce apre in Microsoft Edge (vv/edge.py): legge le frasi con le voci naturali di Edge
   e dice quando ognuna comincia e finisce. Se il programma non c'è più, si chiude da sola. */
(() => {
const K = encodeURIComponent(document.querySelector('meta[name="vv-token"]').content), synth = window.speechSynthesis;
const sleep = ms => new Promise(r => setTimeout(r, ms));
let posts = Promise.resolve(), gen = 0, keep = [];  // keep: senza un riferimento il browser può buttare una frase e il suo «fine»
const tell = o => { posts = posts.then(() => fetch('/api/edge/evento?k=' + K, {method: 'POST', body: JSON.stringify(o)})).catch(() => {}); };
const voices = () => synth.getVoices().filter(v => /^it/i.test(v.lang || '') && /natural|online/i.test(v.name || ''));
const hush = () => { gen++; keep = []; synth.cancel(); };
async function read({n, parti, voce, ritmo}) {
  const busy = synth.speaking || synth.pending;
  hush();
  const g = gen;
  if (busy) { await sleep(80); if (g !== gen) return; }  // subito dopo cancel() una frase nuova può perdersi
  const all = voices(), v = all.find(x => x.name.toLowerCase().includes(voce)) || all[0];
  if (!v) { tell({n, ev: 'errore'}); return; }
  parti.forEach((t, i) => {
    const u = new SpeechSynthesisUtterance(t);
    u.voice = v; u.lang = v.lang; u.rate = ritmo; keep.push(u);
    u.onstart = () => { if (g === gen) tell({n, ev: 'inizio', i}); };
    u.onend = () => { if (g === gen) tell({n, ev: 'fine', i}); };
    u.onerror = () => { if (g === gen) { hush(); tell({n, ev: 'errore', i}); } };
    synth.speak(u);
  });
}
(async () => {
  for (let i = 0; i < 80 && !voices().length; i++) await sleep(100);  // la lista arriva dopo un attimo
  tell({ev: 'pronta', voci: voices().map(v => v.name)});
  for (let n = 0, fails = 0; ;) {
    let c;
    try { const r = await fetch(`/api/edge/prossimo?k=${K}&n=${n}`); if (!r.ok) throw 0; c = await r.json(); fails = 0; }
    catch { if (++fails > 6) break; await sleep(1500); continue; }
    if (!c.n) continue;
    n = c.n;
    if (c.cmd === 'leggi') read(c); else hush();
    if (c.cmd === 'chiudi') break;
  }
  hush(); window.close();
})();
})();
