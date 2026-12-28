'use strict';
/* La voce del docente e la trascrizione dentro il browser: due pacchetti facoltativi. Si scaricano solo se lo studente vuole, una parte per volta
   (le tiene sw.js), e poi funzionano anche senza rete. Alla pagina rispondono come il programma: /api/voce…, /api/scritto…, /api/jobs/…. */
(() => {
  const PACKS = {}, ENGINE = [], STORE = 'vivavoce';  // li scrive costruisci.py: l'indice dei pacchetti e i file di ONNX Runtime
  const OPEN_MS = 120000, WORK_MS = 60000, IDLE_MS = 4 * 60000;  // aprire, una frase, e quanto resta acceso senza far niente
  const sleep = ms => new Promise(ok => setTimeout(ok, ms)), round = n => Math.round(n / 1e6);
  const reply = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {'Content-Type': 'application/json'}});
  const HEAVY = 'Su questo dispositivo ha fermato la pagina, forse per la memoria: resta spenta.';

  function pack(name, script, test) {
    const P = PACKS[name] && {name, ...PACKS[name]};
    const parts = P ? [...ENGINE, ...Array.from({length: P.n}, (_, i) => `${name}/${String(i).padStart(2, '0')}.bin`)] : [];
    const asked = new Map();
    let worker = null, seq = 0, rest = 0, job = null, down = false, st = null, opening = null, fresh = true;
    // quello che si ricorda: want, scaricamento voluto e non finito; ok, provata e funziona; speed, secondi di lavoro per secondo di voce; falls, pagine cadute usandola
    const state = async () => st ??= await DB.get('meta', name).catch(() => null) || {};
    const save = async o => { st = {...await state(), ...o}; await DB.put('meta', name, st).catch(() => {}); };
    const kept = async () => {
      const got = new Set((await (await caches.open(STORE)).keys()).map(r => new URL(r.url).pathname.split('/').slice(-2).join('/')));
      return parts.filter(p => got.has(p));
    };

    function off(why) {
      worker?.terminate(); worker = null; clearTimeout(rest);
      for (const [n, a] of asked) { asked.delete(n); clearTimeout(a.late); a.no(new Error(why)); }
    }
    function send(op, data, ms, signal) {
      if (!worker) {
        worker = new Worker(script, {type: 'module'});
        worker.onmessage = ({data: m}) => { const a = asked.get(m.n); if (!a) return; asked.delete(m.n); clearTimeout(a.late); if (m.bad) a.no(new Error(m.bad)); else a.ok(m.out); };
        worker.onerror = e => { e.preventDefault?.(); off(e.message || 'aiutante fermo'); };
      }
      clearTimeout(rest); rest = setTimeout(() => off('riposo'), IDLE_MS);  // occupa centinaia di MB: a riposo si spegne
      return new Promise((ok, no) => {
        const n = ++seq;
        asked.set(n, {ok, no, late: setTimeout(() => off('non risponde'), ms)});
        signal?.addEventListener('abort', () => {
          const a = asked.get(n); if (!a) return;
          asked.delete(n); clearTimeout(a.late); worker?.postMessage({op: 'basta', n}); no(new DOMException('Annullato', 'AbortError'));
        }, {once: true});
        worker.postMessage({n, op, ...data});
      });
    }
    /* Aprire i modelli e la prima frase sono i momenti più pesanti: se il dispositivo non ce la fa, il browser chiude la pagina e falls resta. */
    async function risky(fn) {
      await save({falls: ((await state()).falls || 0) + 1});
      try { return await fn(); } finally { await save({falls: 0}); }
    }
    function open() {
      if (worker && opening) return opening;
      fresh = true;
      opening = risky(() => send('apri', {pack: P}, OPEN_MS));
      opening.catch(() => { opening = null; });
      return opening;
    }
    async function use(op, data, signal, ms = WORK_MS) {
      if (down) throw new Error('fermo');
      const go = () => send(op, data, ms, signal);
      try {
        await open();
        const out = await (fresh ? risky(go) : go());
        fresh = false;
        return out;
      } catch (e) {
        if (e.name === 'AbortError' || e.message === 'basta') throw e;
        console.warn(name, e.message);
        off(e.message); down = true; throw e;
      }
    }

    async function bring(j) {
      const SW = navigator.serviceWorker;
      for (let k = 0; SW && !SW.controller && !j.stop && k < 40; k++) await sleep(500);  // alla prima visita arriva dopo qualche secondo
      if (!SW?.controller) throw new Error('Il sito non è ancora pronto: ricarica la pagina e riprova. Se sei in incognito, apri una finestra normale.');
      navigator.storage?.persist?.().catch(() => {});
      const have = new Set(await kept()), todo = parts.filter(p => !have.has(p)), {quota = Infinity, usage = 0} = await navigator.storage?.estimate?.() || {};
      if (quota - usage < todo.length * P.part * 1.1) throw new Error(`Non c'è abbastanza spazio: servono circa ${round(todo.length * P.part * 1.1)} MB liberi.`);
      j.n = parts.length; j.i = parts.length - todo.length;
      for (const p of todo) {
        for (let k = 1; ; k++) {  // una rete che va e viene non fa ricominciare da capo
          if (j.stop) throw new Error('annullato');
          try { const r = await fetch(p); if (!r.ok) throw new Error(r.status); await r.arrayBuffer(); break; } catch { if (k === 5) throw new Error('La rete è caduta. Quello che è già scaricato resta: riprova più tardi.'); }
          await sleep(1500 * k);
        }
        j.i++;
      }
      if ((await kept()).length < parts.length) throw new Error('Il browser non ha tenuto tutto: forse lo spazio è finito.');
    }
    function install() {
      if (job?.status === 'running') return;
      const j = job = {status: 'running', i: 0, n: 1};
      down = false;
      (async () => {
        await save({want: true, falls: 0});
        await bring(j);
        const speed = await test(use);
        await save({want: false, ok: true, speed});
        j.status = 'done';
      })().catch(async e => {
        if (j.stop) await save({want: false});
        Object.assign(j, j.stop ? {status: 'cancelled'} : {status: 'error', error: e.message});
      });
    }
    async function remove() {
      off('tolta'); job = null; down = false; st = {}; await save({});
      const c = await caches.open(STORE);
      for (const r of await c.keys()) if (new URL(r.url).pathname.includes(`/${name}/`)) await c.delete(r);
    }
    async function status() {
      if (!P || !window.caches || !window.WebAssembly) return {supported: false, ready: false};
      const s = await state(), have = (await kept().catch(() => [])).length, whole = have === parts.length, heavy = s.falls >= 2;
      // la pagina si era chiusa a metà, o una versione nuova del sito ha cambiato qualche parte: si finisce da soli
      if ((s.want || s.ok && !whole && have > parts.length / 2) && !heavy && !job && navigator.onLine) install();
      const err = heavy ? HEAVY : down ? 'Qui si è fermata: per ora non la uso.' : job?.status === 'error' ? job.error : '';
      return {supported: true, ready: !!(s.ok && whole && !heavy && !down), rtf: s.speed, mb: round(P.size), err, job: job?.status === 'running' ? name : null};
    }
    return {name, use, open: () => { if (!down) open().catch(() => {}); }, remove, status, install,
      job: () => job ? {status: job.status, i: job.i, n: job.n, error: job.error} : {status: 'cancelled'}, cancel: () => { if (job) job.stop = true; }};
  }

  const TEST = 'Buongiorno, cominciamo. Mi parli del ciclo cardiaco e di che cosa succede alla pressione durante la sistole.';
  const voce = pack('voce', 'voce-lavoro.mjs', async use => {
    await use('di', {text: 'Bene.', voice: 'sara'});  // la prima frase è più lenta: non conta
    const t = performance.now(), {secs} = await use('di', {text: TEST, voice: 'sara'});
    return Math.round((performance.now() - t) / 10 / secs) / 100;
  });
  const scritto = pack('scritto', 'scritto-lavoro.mjs', async use => { await use('trascrivi', {sound: new Float32Array(16000)}); return 0; });

  /* Le richieste che non arrivano al programma; per le altre niente. */
  window.VV_SITE.mine = async (path, {method = 'GET', body, signal} = {}) => {
    const [, what, id, op] = /^\/api\/(voce|scritto|jobs)(?:\/(\w+))?(?:\/(\w+))?$/.exec(path) || [], p = {voce, scritto}[what === 'jobs' ? id : what];
    if (!p) return null;
    if (what === 'jobs') { if (op === 'cancel') p.cancel(); return reply(p.job()); }
    if (!id) return reply(await p.status());
    if (id === 'install') { p.install(); return reply({job: p.name}); }
    if (id === 'togli') { await p.remove(); return reply(await p.status()); }
    if (!(await p.status()).ready) return reply({error: 'La voce non è scaricata.', code: 'voce_assente'}, 503);  // tolta: non si riscarica da sola
    if (id === 'pronta') { p.open(); return reply({ok: true}); }
    try {
      if (id === 'parla') { const {text, voice} = JSON.parse(body); return new Response((await p.use('di', {text, voice}, signal)).wave, {headers: {'Content-Type': 'audio/wav'}}); }
      return reply({text: await p.use('trascrivi', {sound: body}, signal, WORK_MS + body.length / 8)});  // 16 campioni sono un millesimo di secondo: il doppio della registrazione, più un minuto
    } catch (e) {
      if (e.name === 'AbortError') throw e;
      return reply({error: 'La voce scaricata non risponde su questo dispositivo.', code: 'voce_errore'}, 503);
    }
  };
})();
