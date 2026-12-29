'use strict';
/* La pagina di ingresso. «Prova una domanda» funziona da sola: niente AI, niente account, niente che esce dal dispositivo. */
(() => {
  const $ = q => document.querySelector(q), $$ = q => [...document.querySelectorAll(q)], UA = navigator.userAgent;
  const PHONE = /iPhone|iPad|iPod|Android/.test(UA) || (/Macintosh/.test(UA) && navigator.maxTouchPoints > 1);
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;

  /* L'onda è quella dell'app (ART in web/app.js). Si colora man mano che il docente parla. */
  const BARS = [18, 34, 58, 92, 124, 84, 48, 70, 112, 150, 118, 74, 40, 88, 132, 96, 56, 30, 46, 22];
  for (const p of $$('.onda path')) p.setAttribute('d', BARS.map((h, i) => `M${(8.4 + i * 16.8).toFixed(1)} ${(36 - h * 0.21).toFixed(1)}v${(h * 0.42).toFixed(1)}`).join(''));
  const paint = (wave, part) => wave.style.setProperty('--p', `${(part * 100).toFixed(1)}%`);
  if (!calm && location.hash !== '#prova') {  // aprendo la pagina il docente dice «Si accomodi»; poi arriva il timbro
    const wave = $('.saluto .onda'), from = performance.now();
    (function speak(t) { const part = Math.min(1, Math.max(0, (t - from) / 1400)); paint(wave, part); if (part < 1) requestAnimationFrame(speak); })(from);
  }

  /* La voce: file già pronti. Se il browser non la fa partire, il testo c'è comunque. */
  const voice = new Audio();
  let speaking = null;
  function hush() {
    if (!speaking) return;
    const {button, wave, then} = speaking;
    speaking = null; voice.pause();
    button.textContent = 'Riascolta'; if (wave) paint(wave, 1);
    then?.();
  }
  function say(id, button, wave, then) {
    hush();
    const me = speaking = {button, wave, then};
    button.textContent = 'Ferma'; voice.src = `audio/${id}.mp3`;
    voice.play().catch(() => failed(me));
    (function follow() { if (speaking !== me) return; if (wave) paint(wave, voice.duration ? voice.currentTime / voice.duration : 0); requestAnimationFrame(follow); })();
  }
  const failed = me => { if (!me || speaking !== me) return; hush(); me.button.textContent = 'Ascolta'; };  // audio bloccato, o rete caduta a metà
  voice.onended = hush; voice.onerror = () => failed(speaking);

  /* La domanda */
  const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  let q = 0, since = 0, clock = 0;
  const tick = () => { const s = since ? Math.floor((Date.now() - since) / 1000) : 0; $('#d-tempo').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const stopClock = () => { clearInterval(clock); since = 0; };
  function yourTurn() { if (since || $('#d-rispondi').hidden || $('#prova').hidden) return; since = Date.now(); clock = setInterval(tick, 500); }  // riascoltare la domanda non azzera il tempo
  function ask(n) {
    hush(); stopClock(); q = n % DOMANDE.length;
    const d = DOMANDE[q];
    $('#d-esame').textContent = d.esame; $('#d-testo').textContent = d.testo;
    $('#d-fig').hidden = !d.grafico; $('#d-fig').className = ''; $('#d-fig').innerHTML = d.grafico ? curve(d.grafico) : '';
    $('#d-rispondi').hidden = false; $('#d-confronto').hidden = true; write(false); $('#d-risposta').value = '';
    tick(); scrollTo(0, 0);
    $('#d-testo').focus({preventScroll: true});
    say(d.id, $('#d-voce'), $('#prova .onda'), yourTurn);
  }
  function compare() {
    $('#d-rispondi').hidden = true; hush(); stopClock();
    const d = DOMANDE[q], said = plain($('#d-risposta').value);
    $('#d-punti').replaceChildren(...d.punti.map(([text, words]) => {
      const li = document.createElement('li'), label = document.createElement('label'), box = document.createElement('input');
      box.type = 'checkbox'; box.checked = !!said && words.test(said);
      label.append(box, Object.assign(document.createElement('span'), {textContent: text})); li.append(label);
      return li;
    }));
    $('#d-detto').textContent = $('#d-risposta').value.trim(); $('#d-detto').hidden = !said.trim();
    $('#d-aiuto').textContent = $('#d-punti :checked') ? 'Ho spuntato quelli che riconosco nella tua risposta. Correggi pure.' : 'Spunta quelli che hai detto.';
    $('#d-fig').className = 'svelata';
    $('#d-confronto').hidden = false; count();
    $('#d-punti-t').focus({preventScroll: true}); $('#d-confronto').scrollIntoView({behavior: calm ? 'auto' : 'smooth', block: innerWidth < 760 ? 'start' : 'nearest'});
  }
  let next = '';
  function count(e) {
    const boxes = $$('#d-punti input'), miss = boxes.findIndex(b => !b.checked), d = DOMANDE[q], seal = $('#d-esito');
    const got = boxes.filter(b => b.checked).length;
    seal.classList.toggle('vuoto', !got);  // il timbro arriva con il primo punto: «0 su 5» prima di cominciare non dice niente
    seal.replaceChildren(Object.assign(document.createElement('b'), {textContent: got}), ` su ${boxes.length}`);
    if (e) { seal.classList.remove('scatta'); void seal.offsetWidth; seal.classList.add('scatta'); hush(); }
    next = miss < 0 ? 'bene' : `${d.id}-${miss + 1}`;
    $('#d-incalza-p').textContent = miss < 0 ? 'Il docente passa oltre:' : 'Su quello che manca, il docente insiste:';
    $('#d-incalza-t').textContent = miss < 0 ? FINITO : d.punti[miss][2];
    $('#d-voce2').textContent = 'Ascolta';
  }
  const toggle = (button, id, wave, then) => speaking?.button === button ? hush() : say(id, button, wave, then);
  $('#d-voce').onclick = e => toggle(e.target, DOMANDE[q].id, $('#prova .onda'), yourTurn);
  $('#d-voce2').onclick = e => toggle(e.target, next);
  const write = on => { $('#d-foglio').hidden = !on; $('#d-tocca').hidden = on; };
  $('#d-scrivi').onclick = () => { hush(); write(true); $('#d-risposta').focus(); };
  $('#d-confronta').onclick = compare;
  $('#d-punti').onchange = count;
  $('#d-altra').onclick = () => ask(q + 1);

  /* La curva di Hill dell'emoglobina (n = 2,7; P50 = 27 mmHg). Quella del muscolo che lavora si vede dopo aver risposto. */
  function curve({titolo, x, y}) {
    const X = p => 46 + p * 2.9, Y = s => 164 - s * 1.36, hill = p50 => p => 100 * p ** 2.7 / (p ** 2.7 + p50 ** 2.7);
    const line = f => Array.from({length: 51}, (_, i) => `${i ? 'L' : 'M'}${X(i * 2).toFixed(1)} ${Y(f(i * 2)).toFixed(1)}`).join('');
    const marks = [0, 25, 50, 75, 100].map(s => `<path class="griglia" d="M46 ${Y(s)}H336"/><text x="40" y="${Y(s) + 4}" text-anchor="end">${s}</text>`).join('')
      + [0, 20, 40, 60, 80, 100].map(p => `<text x="${X(p)}" y="181" text-anchor="middle">${p}</text>`).join('');
    return `<svg viewBox="0 0 350 202" role="img" aria-label="${titolo}">${marks}<path class="dopo" d="${line(hill(38))}"/><path class="curva" d="${line(hill(27))}"/>
      <text class="dopo" x="${X(47)}" y="${Y(35)}">nel muscolo che lavora</text><text x="46" y="14">${y}</text><text x="336" y="198" text-anchor="end">${x}</text></svg>`;
  }

  /* Aprire e chiudere la prova: anche con «Indietro» */
  let here = false;  // aperta da questa pagina: «Chiudi» torna indietro davvero, senza lasciare un passo a vuoto
  function route() {
    const on = location.hash === '#prova', was = !$('#prova').hidden;
    if (on === was) return;
    for (const s of $$('main>section, body>footer')) s.hidden = on !== (s.id === 'prova');
    if (on) return ask(0);
    here = false; hush(); stopClock(); scrollTo(0, 0); $('#apri-prova').focus({preventScroll: true});
  }
  addEventListener('popstate', route);
  $('#apri-prova').onclick = e => { e.preventDefault(); history.pushState(null, '', '#prova'); here = true; route(); };  // subito, dentro il tocco: Safari fa partire la voce solo così
  $('#d-chiudi').onclick = e => { e.preventDefault(); if (here) return history.back(); history.replaceState(null, '', location.pathname); route(); };
  route();

  /* Scaricare: prima quello giusto per questo computer. Dal telefono ci si manda il link. */
  const os = PHONE ? '' : /Windows/.test(UA) ? 'win' : /Mac/.test(UA) ? 'mac' : '';
  $('.scarica').hidden = PHONE; $('#manda').hidden = !PHONE;
  const best = a => { a?.classList.add('primo'); a?.parentNode.prepend(a); };
  best($(`.scarica [data-os="${os}"]`));
  if (os === 'mac') navigator.userAgentData?.getHighEntropyValues(['architecture']).then(({architecture: a}) => { if (a === 'x86') { $('.scarica .primo').classList.remove('primo'); best($('.scarica [href$="Intel.dmg"]')); } }).catch(() => {});
  $('.scarica').onclick = e => { const a = e.target.closest('a'); if (a) $(`details[data-os="${a.dataset.os}"]`).open = true; };  // mentre scarica, i passi da fare
  $('#manda-b').onclick = async e => {
    const b = e.currentTarget, url = location.origin + location.pathname + '#pc';
    try { if (navigator.share) return await navigator.share({title: document.title, url}); } catch (err) { if (err.name === 'AbortError') return; }
    try { await navigator.clipboard.writeText(url); b.textContent = 'Link copiato'; } catch { b.replaceWith(Object.assign(document.createElement('code'), {textContent: url})); }
  };
})();
