'use strict';
/* L'archivio del browser (IndexedDB). dati: un documento o un testo per chiave; figure: i grafici; arrivi: file non ancora letti; meta: chi ha la penna. */
const DB = (() => {
  let base = null;
  const open = () => base ??= new Promise((ok, no) => {
    const r = indexedDB.open('vivavoce', 1);
    r.onupgradeneeded = () => { for (const s of ['dati', 'figure', 'arrivi', 'meta']) r.result.createObjectStore(s); };
    r.onsuccess = () => { const d = r.result; d.onversionchange = () => { d.close(); base = null; }; d.onclose = () => { base = null; }; ok(d); };
    r.onerror = () => { base = null; no(r.error); };
  });
  /* fn(t) chiede tutto quello che serve; il risultato arriva quando è davvero scritto */
  async function tx(stores, mode, fn, again = true) {
    try {
      const d = await open();
      return await new Promise((ok, no) => {
        const t = d.transaction(stores, mode), out = fn(t);
        t.oncomplete = () => ok(Array.isArray(out) ? out.map(q => q.result) : out?.result);
        t.onabort = () => no(t.why || t.error || new DOMException('Scrittura annullata', 'AbortError'));
      });
    } catch (e) {
      // iPhone: con lo schermo spento il collegamento all'archivio può cadere; si riapre e si riprova, una volta
      if (!again || !(e?.name === 'InvalidStateError' || /connection|closing|lost/i.test(e?.message || ''))) throw e;
      base = null;
      return tx(stores, mode, fn, false);
    }
  }
  return {
    tx,
    get: (s, k) => tx(s, 'readonly', t => t.objectStore(s).get(k)),
    put: (s, k, v) => tx(s, 'readwrite', t => t.objectStore(s).put(v, k)),
    del: (s, ...ks) => tx(s, 'readwrite', t => ks.map(k => t.objectStore(s).delete(k))),
    keys: s => tx(s, 'readonly', t => t.objectStore(s).getAllKeys()),
    all: async s => { const [k, v] = await tx(s, 'readonly', t => { const o = t.objectStore(s); return [o.getAllKeys(), o.getAll()]; }); return k.map((x, i) => [x, v[i]]); },
    /* Una scheda sola scrive: chi apre l'archivio prende il numero dopo, e chi ha un numero vecchio non scrive più niente.
       Con lo spazio finito tiene il numero che c'è: il sito deve aprirsi, per liberare spazio o salvare una copia. */
    claim: async () => {
      let was = 0;
      try { await tx('meta', 'readwrite', t => { const m = t.objectStore('meta'), q = m.get('penna'); q.onsuccess = () => { was = q.result || 0; m.put(was + 1, 'penna'); }; }); }
      catch (e) { if (e.name === 'QuotaExceededError') return was; throw e; }
      return was + 1;
    },
    save: (mine, rows) => tx(['dati', 'figure', 'arrivi', 'meta'], 'readwrite', t => {
      const q = t.objectStore('meta').get('penna');
      q.onsuccess = () => {
        if ((q.result || 0) !== mine) { t.why = new DOMException('Aperto in un\'altra scheda', 'NotAllowedError'); t.abort(); return; }
        for (const [s, k, v] of rows) v == null ? t.objectStore(s).delete(k) : t.objectStore(s).put(v, k);
      };
    })
  };
})();

/* Quello che Python può chiedere al browser. Python riconosce un errore solo se ha «stack», e certi non ce l'hanno (in Chrome quello dello spazio finito,
   in Safari quello della rete che manca): aspetterebbe la risposta per sempre. */
const perPython = calls => Object.fromEntries(Object.entries(calls).map(([name, fn]) => {
  const real = e => { throw 'stack' in Object(e) ? e : Object.assign(new Error(String(e?.message || e)), {name: e?.name || 'Error'}); };
  return [name, (...args) => { let out; try { out = fn(...args); } catch (e) { real(e); } return out instanceof Promise ? out.catch(real) : out; }];
}));
