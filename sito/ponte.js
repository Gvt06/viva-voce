'use strict';
/* Il sito: al posto del programma sul computer risponde un aiutante (nucleo.js). app.js non se ne accorge: chiede con VV_NET e riceve una Response. */
(() => {
  const open = new Map(), tell = m => dispatchEvent(new CustomEvent('vv', {detail: m}));  // quello che l'aiutante dice da solo: chi vuole lo ascolta
  let worker = null, seq = 0, first, falls = [];
  const left = new Promise(ok => { first = ok; });
  const here = location.origin + location.pathname;
  /* Si torna da OpenRouter con un codice che vale una volta, ed esce subito dall'indirizzo. Il suo sito può cambiare i parametri: qui vale tutto
     quello che somiglia a un ritorno, e a riconoscerlo pensa l'aiutante, che ricorda il tentativo. «ritorno» è lo «state» della prima versione.
     Un codice da solo, senza «state», vale solo nella scheda che è andata da OpenRouter (vv-qui): un link di altri non deve collegare niente. */
  const q = new URLSearchParams((location.search + location.hash).replace(/[?#]/g, '&').replaceAll('+', '%2B')), sent = k => q.get(k) || '';
  const back = ['code', 'state', 'error', 'ritorno'].some(k => q.has(k)) && {state: sent('state') || sent('ritorno'), code: sent('code'), names: [...new Set(q.keys())]};
  if (back) history.replaceState(null, '', location.pathname);
  const from = (() => { try { return !!sessionStorage.getItem('vv-qui'); } catch { return false; } })();

  const NET = /^(Type|Network|Abort|Runtime)?Error$/;  // gli errori di un file che non arriva; quelli dell'archivio hanno altri nomi
  function start() {
    let up = false;
    worker = new Worker('nucleo.js');
    /* Se ne riparte un altro, i dati sono in archivio. Caduto mentre lavorava: subito. Mai partito: la rete ha perso un file, si riprova tra poco. */
    const fall = m => {
      console.warn('nucleo', m.guasto, m.why);
      worker.terminate(); worker = null;
      for (const f of [...open.values()]) f({rotto: 'riavvio'});
      falls = [...falls.filter(t => !up || Date.now() - t < 60000), Date.now()];
      if (falls.length > 3) tell(m); else if (up) start(); else setTimeout(start, 1500 * falls.length);
    };
    worker.onmessage = ({data: m}) => {
      if (m.n) { open.get(m.n)?.(m); return; }
      if (m.pronto) { up = true; first(m.pronto); }
      if (NET.test(m.guasto)) fall(m); else tell(m);
    };
    worker.onerror = e => { e.preventDefault(); fall({guasto: up ? 'caduto' : 'rete', why: e.message || '?'}); };
    worker.postMessage({op: 'avvio', back: here, env: window.VV_ENV || {}});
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
    await left;  // le richieste partono quando c'è chi risponde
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
    ritorno: back && {...back, state: back.state || (from ? '' : 'manca')},
    // il sito provato su un computer sta su 127.0.0.1: se OpenRouter riporta su «localhost», per il browser è un altro sito e il tentativo non c'è
    gemello: back && location.hostname === 'localhost' && (() => location.replace(`//127.0.0.1:${location.port}${location.pathname}?${new URLSearchParams({state: back.state, code: back.code})}`)),
    take: () => take(),
    /* Cancella tutto: materie, chiavi e file del sito. Resta il numero di chi scrive (meta), così un'altra scheda non rimette quello che aveva. */
    wipe: async () => {
      worker?.terminate(); worker = null;
      const all = ['dati', 'figure', 'arrivi'];
      await DB.tx(all, 'readwrite', t => all.map(s => t.objectStore(s).clear()));
      for (const r of await navigator.serviceWorker?.getRegistrations() || []) await r.unregister();
      for (const k of await caches.keys()) await caches.delete(k);
      sessionStorage.clear(); localStorage.clear();
      if (navigator.onLine) location.replace('../');
      else {
        document.body.innerHTML = '<main class="modal" tabindex="-1"><div class="sheet"><h1>Fatto: qui non resta niente</h1><p>Sei senza rete. Puoi chiudere questa pagina.</p></div></main>';
        document.body.firstChild.focus();
      }
    },
    left,  // i file rimasti da leggere quando la pagina si è chiusa: [{key, path}]
    /* Mette da parte un file prima di leggerlo: se il telefono chiude la pagina, la lettura riprende. Senza spazio si legge lo stesso. */
    keep: async (file, path) => {
      navigator.storage?.persist?.().catch(() => {});  // chiede al browser di non cancellare i dati quando gli manca spazio
      const key = `a${Date.now()}-${++seq}`;
      try { await DB.put('arrivi', key, {file, path}); return key; } catch { return ''; }
    },
    kept: key => worker ? DB.get('arrivi', key).then(Boolean, () => false) : false,
    drop: key => DB.del('arrivi', ...['', '/letto', '/pagina', '/volte'].map(x => key + x)).catch(() => {})  // la lettura l'ha annullata lo studente
  };
  window.VV_NET = async (path, o) => await window.VV_SITE.mine(path, o) || ask(path, o);  // voce e trascrizione rispondono da voce.js
})();
