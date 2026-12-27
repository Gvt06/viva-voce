'use strict';
/* Il sito: al posto del programma sul computer risponde un aiutante (nucleo.js). app.js non se ne accorge: chiede con VV_NET e riceve una Response. */
(() => {
  const open = new Map(), tell = m => dispatchEvent(new CustomEvent('vv', {detail: m}));  // quello che l'aiutante dice da solo: chi vuole lo ascolta
  let worker = null, seq = 0, first, falls = [];
  const left = new Promise(ok => { first = ok; });
  const here = location.origin + location.pathname;
  // si torna da OpenRouter con un codice che vale una volta: esce subito dall'indirizzo
  const back = /[?&]ritorno=([\w-]{20,60})/.exec(location.search), code = /[?&]code=([^&?#]+)/.exec(location.search);
  if (back) history.replaceState(null, '', location.pathname);

  function start() {
    worker = new Worker('nucleo.js');
    worker.onmessage = ({data: m}) => {
      if (m.n) { open.get(m.n)?.(m); return; }
      if (m.pronto) first(m.pronto);
      tell(m);
    };
    worker.onerror = e => {  // memoria finita o errore grave: i dati sono in archivio, si riparte da lì
      e.preventDefault();
      worker.terminate(); worker = null;
      for (const f of [...open.values()]) f({rotto: 'riavvio'});
      falls = [...falls.filter(t => Date.now() - t < 60000), Date.now()];
      if (falls.length > 3) tell({guasto: 'caduto', why: e.message || '?'}); else start();
    };
    worker.postMessage({op: 'avvio', back: here + '?ritorno=', env: window.VV_ENV || {}});
  }

  /* Una scheda per volta: due che scrivono si cancellerebbero il lavoro. Chi arriva dopo aspetta, o prende il posto con «Usa qui». */
  const lock = opts => new Promise(ok => navigator.locks.request('vivavoce', opts, () => { ok(); return new Promise(() => {}); })
    .catch(() => location.reload()));  // il posto l'ha preso un'altra scheda: questa si riapre ferma, con voce e microfono spenti
  let take = () => {};
  const ready = (async () => {
    if (navigator.locks) {
      const late = setTimeout(() => tell({altrove: true}), 1000);  // ricaricando, la pagina di prima lascia il posto un attimo dopo
      await Promise.race([lock({}), new Promise(ok => { take = () => lock({steal: true}).then(ok); })]);
      clearTimeout(late); tell({altrove: false});
    }
    start();
  })();

  const ask = (path, {method = 'GET', body, signal, key} = {}) => ready.then(() => new Promise((ok, no) => {
    const n = ++seq;
    let out = null;
    const stop = () => { open.delete(n); worker?.postMessage({op: 'basta', n}); };
    const stream = new ReadableStream({start: c => { out = c; }, cancel: stop});
    const fail = e => { open.delete(n); no(e); try { out.error(e); } catch {} };
    if (!worker) return fail(new TypeError('fermo'));
    if (signal?.aborted) return fail(new DOMException('Annullato', 'AbortError'));
    signal?.addEventListener('abort', () => { if (open.has(n)) { stop(); fail(new DOMException('Annullato', 'AbortError')); } }, {once: true});
    open.set(n, m => {
      if (m.inizio) {
        const [status, headers] = m.inizio;
        tell({risposta: status, method});
        ok(new Response(status === 204 || status === 303 ? null : stream, {status, headers}));
      } else if (m.pezzo) { if (m.pezzo.length) out.enqueue(m.pezzo); }
      else if (m.fine) { open.delete(n); try { out.close(); } catch {} }
      else if (m.rotto) fail(new TypeError(m.rotto));
    });
    worker.postMessage({op: 'chiedi', n, method, path, key, ...(body instanceof Blob ? {file: body} : {body})});
  }));

  window.VV_SITE = {
    ritorno: back && {state: back[1], code: code ? decodeURIComponent(code[1]) : ''},
    take: () => take(),
    left,  // i file rimasti da leggere quando la pagina si è chiusa: [{key, path}]
    /* Mette da parte un file prima di leggerlo: se il telefono chiude la pagina, la lettura riprende. Senza spazio si legge lo stesso. */
    keep: async (file, path) => {
      navigator.storage?.persist?.().catch(() => {});  // chiede al browser di non cancellare i dati quando gli manca spazio
      const key = `a${Date.now()}-${++seq}`;
      try { await DB.put('arrivi', key, {file, path, at: 0, tries: 0}); return key; } catch { return ''; }
    },
    kept: key => worker ? DB.get('arrivi', key).then(Boolean, () => false) : false
  };
  window.VV_NET = async (path, o) => await window.VV_SITE.mine(path, o) || ask(path, o);  // voce e trascrizione rispondono da voce.js
})();
