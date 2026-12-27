'use strict';
/* Il sito: al posto del programma sul computer risponde un aiutante (nucleo.js). app.js non se ne accorge: chiede con VV_NET e riceve una Response. */
(() => {
  const open = new Map();
  let worker = null, seq = 0;
  const here = location.origin + location.pathname;

  function start() {
    worker = new Worker('nucleo.js');
    worker.onmessage = ({data: m}) => {
      if (m.n) open.get(m.n)?.(m);
      else VV_SITE.on(m);
    };
    worker.onerror = e => {  // memoria finita o errore grave: i dati sono in archivio, si riparte da lì
      e.preventDefault();
      worker.terminate();
      for (const f of [...open.values()]) f({rotto: 'riavvio'});
      VV_SITE.on({caduto: e.message || '?'});
      start();
    };
    worker.postMessage({op: 'avvio', back: here + '?ritorno=', env: window.VV_ENV || {}});
  }

  const ask = (path, {method = 'GET', body, signal, key} = {}) => new Promise((ok, no) => {
    const n = ++seq;
    let out = null;
    const stop = () => { open.delete(n); worker.postMessage({op: 'basta', n}); };
    const stream = new ReadableStream({start: c => { out = c; }, cancel: stop});
    const fail = e => { open.delete(n); no(e); try { out.error(e); } catch {} };
    if (signal?.aborted) return fail(new DOMException('Annullato', 'AbortError'));
    signal?.addEventListener('abort', () => { if (open.has(n)) { stop(); fail(new DOMException('Annullato', 'AbortError')); } }, {once: true});
    open.set(n, m => {
      if (m.inizio) {
        const [status, headers] = m.inizio;
        VV_SITE.on({risposta: status, method});
        ok(new Response(status === 204 || status === 303 ? null : stream, {status, headers}));
      } else if (m.pezzo) { if (m.pezzo.length) out.enqueue(m.pezzo); }
      else if (m.fine) { open.delete(n); try { out.close(); } catch {} }
      else if (m.rotto) fail(new TypeError(m.rotto));
    });
    worker.postMessage({op: 'chiedi', n, method, path, key, ...(body instanceof Blob ? {file: body} : {body})});
  });

  window.VV_SITE = {on: () => {}, start};
  window.VV_NET = ask;
  start();
})();
