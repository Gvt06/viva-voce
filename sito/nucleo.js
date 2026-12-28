'use strict';
/* L'aiutante sempre acceso: Python con il programma (nucleo.py), e quello che Python chiede al browser. */
importScripts('db.js', 'py/pyodide.js');
delete WebAssembly.Suspending;  // Python fermo a metà mentre arriva un messaggio: in Safari si blocca (Pyodide 0.29), e qui non serve
const files = new Map();  // i file scelti dallo studente, finché servono
const say = (m, move) => postMessage(m, move || []);
let mine = 0, nucleo = null, ready = null;

/* Un file per volta, in un aiutante che poi si spegne: la memoria che prende non la restituisce.
   Se si ferma (memoria finita) ne riparte un altro dall'ultima pagina salvata, finché ogni volta fa un passo avanti. */
let line = Promise.resolve();
const stuck = new Set();  // file che hanno chiuso la pagina tre volte nello stesso punto
const leggi = (key, job) => line = line.catch(() => {}).then(async () => {
  if (stuck.delete(key)) throw new Error('bloccato');
  for (let page = -2; ;) {  // -2: se cade prima ancora di una pagina si riprova una volta, può essere un caso
    const r = await helper({file: files.get(key), key, job, mine});
    if (r.out) return r.out;
    if (r.net) throw new DOMException(r.why, 'NetworkError');
    if (r.full) throw new DOMException(r.why, 'QuotaExceededError');
    if (r.page <= page || (r.page < 0 && r.why === 'fermo')) { console.warn('lettore', r.why); throw new Error(r.why); }
    page = r.page;
  }
});
const helper = job => new Promise(done => {
  const w = new Worker('lettore.js');
  let page = -1, quiet = 0, up = false;
  const end = r => { clearInterval(guard); w.terminate(); done(r); };
  // da sveglio, tre minuti senza una pagina. Prima deve scaricarsi, e con una rete lenta ce ne mette dieci: se non ci riesce la colpa è della rete
  const guard = setInterval(() => { if (++quiet > (up ? 36 : 120)) end({page, why: 'fermo', net: !up}); }, 5000);
  w.onmessage = ({data: m}) => {
    quiet = 0;
    if (m.acceso) { up = true; return; }
    if (!m.pagina) return end({page, ...m});
    page = m.pagina;
    say({leggo: job.key, pagina: m.pagina, di: m.di});
  };
  w.onerror = e => { e.preventDefault(); end({page, why: e.message || 'caduto'}); };  // l'errore finisce qui: altrimenti ferma anche questo aiutante
  w.postMessage(job);
});

/* In Safari l'errore della rete che manca non ha «stack»: Python non lo riconosce come errore e aspetterebbe fino al tempo massimo */
const vero = p => p.catch(e => { throw 'stack' in Object(e) ? e : Object.assign(new Error(String(e?.message || e)), {name: e?.name || 'Error'}); });
const sito = {
  leggi,
  byte: async (key, a, b) => new Uint8Array(await files.get(key).slice(a, b).arrayBuffer()),
  subito: (key, a, b) => new Uint8Array(new FileReaderSync().readAsArrayBuffer(files.get(key).slice(a, b))),
  figure: async names => { const v = await DB.tx('figure', 'readonly', t => names.map(k => t.objectStore('figure').get(k))); return names.map((k, i) => [k, v[i]]).filter(x => x[1]); },
  salva: rows => DB.save(mine, rows),
  chiama: (url, opts) => vero(fetch(url, opts)),
  tutto: res => vero(res.arrayBuffer()),
  tratto: stream => vero(stream.read()),
  inizio: (n, status, heads) => say({n, inizio: [status, heads]}),
  pezzo: (n, data) => say({n, pezzo: data}, [data.buffer]),
  rotto: (n, why) => say({n, rotto: why}),
  fine: n => say({n, fine: 1})
};

async function start({back, env}) {
  const [py, zip] = await Promise.all([loadPyodide({indexURL: 'py/'}), fetch('programma.zip').then(r => r.arrayBuffer()), DB.claim().then(n => { mine = n; })]);
  py.registerJsModule('sito', sito);
  py.unpackArchive(zip, 'zip', {extractDir: '/app'});
  py.runPython("import sys; sys.path.insert(0, '/app')");
  nucleo = py.pyimport('nucleo');
  const used = new Set(JSON.parse(await nucleo.boot(await DB.all('dati'), back, env)));
  const left = (await DB.keys('arrivi')).filter(k => !k.includes('/'));
  if (left.length) return Promise.all(left.map(async key => ({key, path: (await DB.get('arrivi', key)).path})));
  const lost = (await DB.keys('figure')).filter(k => !used.has(k));  // grafici di una lettura rimasta a metà e mai ripresa
  if (lost.length) await DB.del('figure', ...lost);
  return [];
}

onmessage = async ({data: m}) => {
  if (m.op === 'avvio') {
    ready = start(m);
    ready.then(left => say({pronto: left}), e => say({guasto: e?.name || 'Error', why: String(e?.message || e).slice(-400)}));
    return;
  }
  try { await ready; } catch { say({n: m.n, rotto: 'non partito'}); return; }
  if (m.op === 'basta') { nucleo.abort(m.n); return; }
  let key = '', size = 0;
  const was = m.key && await DB.get('arrivi', m.key).catch(() => null);  // messo da parte dalla pagina prima di leggerlo (ponte.js)
  if (was) {
    // i tentativi stanno a parte: riscriverli insieme al file vorrebbe dire ricopiarlo tutto ogni volta
    const left = k => DB.get('arrivi', m.key + k).catch(() => null);
    const [at] = await left('/pagina') || [0], [n, from] = await left('/volte') || [0, 0], tries = at > from ? 1 : n + 1;
    if (tries > 3) stuck.add(m.key); else await DB.put('arrivi', m.key + '/volte', [tries, at]).catch(() => {});  // senza spazio si legge lo stesso
    m.file = was.file;
  }
  if (m.file) { key = m.key || `a${Date.now()}-${m.n}`; size = m.file.size; files.set(key, m.file); }
  try { await nucleo.request(m.n, m.method, m.path, m.body || '', key, size); }
  catch (e) { setTimeout(() => { throw new Error('Python fermo: ' + String(e?.message || e).slice(-400)); }); }  // request risponde sempre: se arriva qui Python non funziona più, e ponte.js riparte da zero
  files.delete(key);
};
