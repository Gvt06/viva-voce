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
const leggi = (key, job) => line = line.catch(() => {}).then(async () => {
  for (let page = -1; ;) {
    const r = await helper({file: files.get(key), key, job, mine});
    if (r.out) return r.out;
    if (r.page <= page) { console.warn('lettore', r.why); throw new Error(r.why); }
    page = r.page;
  }
});
const helper = job => new Promise(done => {
  const w = new Worker('lettore.js');
  let page = -1, quiet = 0;
  const end = r => { clearInterval(guard); w.terminate(); done(r); };
  const guard = setInterval(() => { if (++quiet > 36) end({page, why: 'fermo'}); }, 5000);  // tre minuti da sveglio senza una pagina
  w.onmessage = ({data: m}) => {
    quiet = 0;
    if (!m.pagina) return end({page, ...m});
    page = m.pagina;
    say({leggo: job.key, pagina: m.pagina, di: m.di});
  };
  w.onerror = e => { e.preventDefault(); end({page, why: e.message || 'caduto'}); };  // l'errore finisce qui: altrimenti ferma anche questo aiutante
  w.postMessage(job);
});

const sito = {
  leggi,
  byte: async (key, a, b) => new Uint8Array(await files.get(key).slice(a, b).arrayBuffer()),
  figure: async names => { const v = await DB.tx('figure', 'readonly', t => names.map(k => t.objectStore('figure').get(k))); return names.map((k, i) => [k, v[i]]).filter(x => x[1]); },
  salva: rows => DB.save(mine, rows),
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
  if (left.length) return left;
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
  if (m.key) { const was = await DB.get('arrivi', m.key); if (was) { key = m.key; m.file = was.file; } }
  if (m.file) {
    key ||= `a${Date.now()}-${m.n}`; size = m.file.size;
    files.set(key, m.file);
    // si mette da parte: se il telefono chiude la pagina, la lettura riprende. Senza spazio si legge lo stesso.
    if (!m.key && m.path.startsWith('/api/upload?')) await DB.put('arrivi', key, {file: m.file, path: m.path}).catch(() => {});
    say({n: m.n, chiave: key});
  }
  try { await nucleo.request(m.n, m.method, m.path, m.body || '', key, size); }
  catch (e) { say({guasto: 'fermo', why: String(e?.message || e).slice(-400)}); }  // request risponde sempre: se arriva qui, Python si è fermato
  files.delete(key);
};
