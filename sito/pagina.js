'use strict';
/* Gli avvisi che servono solo al sito. In alto solo quello che ferma davvero: due schede, spazio finito, pagina aperta dentro Instagram.
   Versione nuova e voce da scaricare sono proposte: una sola, in fondo alle materie, dopo la prima interrogazione finita. */
(() => {
  const SITE = window.VV_SITE, UA = navigator.userAgent, $ = s => document.querySelector(s), NAME = $('meta[name="vv-name"]').content;
  const IOS = /iPhone|iPad|iPod/.test(UA) || (/Macintosh/.test(UA) && navigator.maxTouchPoints > 1);
  const HOME = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  const is = {dentro: /Instagram|FBA[NV]|FB_IAB|musical_ly|Bytedance|TikTok|Snapchat|Pinterest|LinkedInApp|Twitter for|\bLine\//i.test(UA)};
  const app = () => SITE.app, SW = navigator.serviceWorker;
  let waiting = null, reading = 0, awake = null;

  /* Quando si vede, testo, pulsante, che cosa fa, come si rimanda. Il primo che vale. */
  const BANDS = {
    pieno: [() => is.pieno, `<b>Lo spazio di questo browser è finito.</b> Quello che fai adesso non resta. Salva una copia, poi elimina qualche materiale o libera spazio nel dispositivo.`, 'Salva una copia', () => app().ACT.copySave()],
    dentro: [() => is.dentro && !is.dentroNo, IOS
      ? `<b>Apri ${NAME} in Safari.</b> Qui dentro il microfono e i salvataggi possono non funzionare. Tocca i tre puntini in alto e «Apri nel browser», oppure copia il link e incollalo in Safari.`
      : `<b>Apri ${NAME} in Chrome.</b> Qui dentro il microfono e i salvataggi possono non funzionare. Se il pulsante non va, tocca i tre puntini in alto e «Apri nel browser».`,
      IOS ? 'Copia il link' : 'Apri in Chrome', copyOrOpen, 'Continua qui', () => { is.dentroNo = true; }]
  };
  const TIPS = {
    nuova: [() => waiting, `<b>C'è una versione nuova di ${NAME}.</b> Materie e progressi restano.`, 'Aggiorna', () => waiting.postMessage('adesso'), 'Più tardi', () => { waiting = null; }],
    voce: [() => { const a = app(); return a.S.settings.tts && !a.S.settings.voiceTold && a.kvOffer(); },
      () => `<b>Vuoi una voce più naturale per il docente?</b> Si scarica una volta sola, ${app().kv.mb} MB: meglio con il Wi-Fi. Poi funziona anche senza rete. ${app().KV_TERMS}`,
      'Scarica', () => app().ACT.kvGet(), 'No, va bene così', () => app().saveSettings({voiceTold: true}, true)]
  };
  const firstOf = set => Object.keys(set).find(k => set[k][0]()) || '';
  const inside = ([, text, yes, , no], main) => `<p>${typeof text === 'function' ? text() : text}</p><div class="row"><button class="btn ${main ? 'pri' : 'sm'}" type="button" data-si>${yes}</button>${no ? `<button class="linkbtn" type="button" data-no>${no}</button>` : ''}</div>`;
  /* La proposta, dentro la pagina delle materie (renderHome in web/app.js) */
  SITE.tip = () => { const k = firstOf(TIPS); return k ? `<section class="tip" data-avviso="${k}">${inside(TIPS[k])}</section>` : ''; };
  /* Una riga nella prima schermata: mentre si prepara, poi, su iPhone, il consiglio che ha senso solo prima di caricare i file. */
  SITE.riga = () => !app().S.loaded ? is.lento ? `Preparo ${NAME}.${SW?.controller ? '' : ' La prima volta ci mette un po\', poi parte subito, anche senza rete.'}` : ''
    : IOS && !HOME && !is.dentro ? `<details class="foot"><summary>Su iPhone, prima mettila sulla Home</summary><p>Tocca Condividi <span aria-hidden="true">(il quadrato con la freccia)</span>, poi «Aggiungi alla schermata Home», e apri ${NAME} da lì. Altrimenti Safari può cancellare le tue materie dopo 7 giorni senza uso.</p></details>` : '';
  async function copyOrOpen(b) {
    const here = location.origin + location.pathname;
    if (!IOS) { location.href = `intent://${location.host}${location.pathname}#Intent;scheme=https;package=com.android.chrome;end`; return; }
    try { await navigator.clipboard.writeText(here); b.textContent = 'Copiato: incollalo in Safari'; }
    catch { b.replaceWith(Object.assign(document.createElement('code'), {textContent: here})); }
  }

  const box = Object.assign(document.createElement('div'), {id: 'avvisi'});
  box.setAttribute('role', 'status');
  $('main').before(box);
  let shown = '';
  function draw() {
    const name = firstOf(BANDS);
    if (name === shown) return;
    shown = name;
    box.innerHTML = name ? `<section class="band resume" data-avviso="${name}"><div class="wrap">${inside(BANDS[name], true)}</div></section>` : '';
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-si],[data-no]'), k = b?.closest('[data-avviso]')?.dataset.avviso; if (!k) return;
    (BANDS[k] || TIPS[k])['si' in b.dataset ? 3 : 5](b);
    if ('no' in b.dataset) { draw(); app().draw(); }
  });

  /* Quello che ferma tutto: un riquadro sopra la pagina. */
  const stop = Object.assign(document.createElement('div'), {id: 'altrove', className: 'modal', hidden: true});
  document.body.append(stop);
  function halt(title, text, button, go) {
    stop.innerHTML = `<div class="sheet" role="alertdialog" aria-modal="true" aria-labelledby="al-t" aria-describedby="al-p"><h2 id="al-t">${title}</h2><p id="al-p">${text}</p><div class="row end"><button class="btn pri" type="button">${button}</button></div></div>`;
    stop.querySelector('button').onclick = go;
    stop.hidden = false; stop.querySelector('button').focus();
  }
  const broken = m => /InvalidState|NotFound|Security|Unknown/.test(m.guasto) || typeof WebAssembly === 'undefined'
    ? halt('Questo browser non salva i dati', `Succede in incognito, o con un browser vecchio. Apri ${NAME} in una finestra normale, con Safari, Chrome, Edge o Firefox aggiornati.`, 'Riprova', () => location.reload())
    : /caduto|RangeError/.test(m.guasto) ? halt(`${NAME} si è fermato`, 'Il dispositivo ha finito la memoria. Chiudi le altre schede e riparti: le tue materie sono salvate.', 'Riparti', () => location.reload())
    : halt(`${NAME} non riesce a partire`, 'Controlla la connessione, poi riprova: la prima volta deve scaricare il programma.', 'Riprova', () => location.reload());

  addEventListener('vv', ({detail: m}) => {
    if (m.altrove) halt(`${NAME} è aperto in un'altra scheda`, 'Per non mescolare i dati lavora una scheda per volta.', 'Usa qui', () => SITE.take());
    if (m.altrove === false) stop.hidden = true;
    if (m.guasto) broken(m);
    if (m.pronto) { is.lento = false; clearTimeout(slow); stay(); }
    if (m.pagina) reading = Date.now();
    if (m.risposta === 507) is.pieno = true;
    else if (m.risposta < 400 && /PUT|DELETE/.test(m.method)) is.pieno = false;  // solo un salvataggio riuscito: una domanda all'AI non salva niente
    draw();
  });
  const slow = setTimeout(() => { is.lento = true; app()?.draw(); }, 2500);

  /* Una versione nuova si scarica da sola e aspetta: parte quando lo dice lo studente. */
  async function stay() {
    if (!SW) return;
    const old = !!SW.controller, offer = w => { if (w && old) { waiting = w; app()?.draw(); } };
    SW.addEventListener('controllerchange', () => { if (old && !app()?.S.sess) location.reload(); });
    keep(4000, offer);
    (await SW.ready).active.postMessage('tieni');
  }
  /* L'aiutante si installa solo se arrivano tutti i file: se la rete ne perde uno si riprova da soli, sempre più di rado. */
  async function keep(pause, offer) {
    const again = () => { if (pause < 300000) setTimeout(keep, pause, pause * 2, offer); };
    try {
      const reg = await SW.register('sw.js');
      const moved = ({target: w}) => { if (w.state === 'installed') offer(w); if (w.state === 'redundant' && !reg.active) again(); };
      const look = () => reg.installing?.addEventListener('statechange', moved);
      offer(reg.waiting); look(); reg.addEventListener('updatefound', look);
    } catch (e) { console.warn('service worker', e.name); again(); }  // in incognito può mancare: il sito va lo stesso
  }

  /* I grafici li dà il service worker; dove non c'è, si prendono qui dall'archivio. */
  addEventListener('error', async e => {
    const img = e.target, src = img.tagName === 'IMG' && img.getAttribute('src');
    if (!src || !src.startsWith('figure/')) return;
    const b = await DB.get('figure', decodeURIComponent(src.slice(7))).catch(() => null);
    if (!b || img.getAttribute('src') !== src) return;
    const url = URL.createObjectURL(new Blob([b], {type: 'image/png'}));
    img.addEventListener('load', () => URL.revokeObjectURL(url), {once: true});
    img.src = url;
  }, true);

  /* Lo schermo resta acceso mentre legge, analizza o interroga: spento, il telefono ferma tutto. */
  async function stayAwake() {
    draw();
    const s = app()?.S, need = s && !document.hidden && (s.reading || s.job || s.sess && s.view === 'session' || Date.now() - reading < 15000);
    if (!need) { awake?.release(); awake = null; return; }
    if (awake && !awake.released) return;
    try { awake = await navigator.wakeLock?.request('screen'); } catch {}  // batteria quasi scarica
  }
  setInterval(stayAwake, 3000);
  document.addEventListener('visibilitychange', stayAwake);
})();
