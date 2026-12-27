'use strict';
/* Le domande di «Prova una domanda»: contenuti nostri, scritti a mano. Niente AI: le parole chiave servono solo a spuntare i punti che hai già scritto.
   punti: [punto atteso, parole che lo fanno riconoscere, domanda di chi incalza se manca]. Audio: audio/<id>.mp3 la domanda, audio/<id>-<n>.mp3 chi incalza. */
const DOMANDE = [
  {id: 'emoglobina', esame: 'Fisiologia', testo: 'Guardi questo grafico. Che cosa rappresenta, e come si sposta la curva in un muscolo che lavora?',
    grafico: {titolo: 'Curva con la pressione parziale di ossigeno in ascissa e la saturazione dell\'emoglobina in ordinata: sale a forma di S e poi si appiattisce', x: 'pO₂ (mmHg)', y: 'Saturazione (%)'},
    punti: [
      ['È la curva di dissociazione dell\'emoglobina: quanta è satura di ossigeno a ogni pO₂.', /dissociazion|satur/, 'Partiamo dagli assi: che cosa mettono in relazione?'],
      ['Ha forma di S perché il legame è cooperativo: ogni ossigeno legato facilita il successivo.', /cooperativ|sigmoid|forma (di|a) s\b/, 'Perché la curva ha una forma a esse, e non è una retta?'],
      ['La P50 è la pO₂ a cui metà dell\'emoglobina è satura: circa 27 mmHg.', /p ?50|\b2[67]\b|ventisette/, 'Che cos\'è la P50, e quanto vale più o meno?'],
      ['Nel muscolo che lavora si sposta a destra: ci sono più CO₂, più H⁺ e più calore.', /destra/, 'E nel muscolo che lavora, da che parte si sposta, e perché?'],
      ['Così l\'affinità scende e l\'emoglobina cede più ossigeno proprio dove serve.', /affinit|\bced(e|on)|cessione|rilasci|\bliber/, 'Che vantaggio dà al muscolo questo spostamento?']
    ]},
  {id: 'aorta', esame: 'Anatomia', testo: 'Mi elenchi i rami dell\'arco dell\'aorta, in ordine. E mi dica come si divide il primo.',
    punti: [
      ['Il primo è il tronco brachiocefalico, detto anche arteria anonima.', /brachio ?cefalic|anonima/, 'Qual è il primo ramo, quello più a destra?'],
      ['Si divide in carotide comune destra e succlavia destra.', /(carotid|succlavi).*destr/, 'E il tronco brachiocefalico, in che cosa si divide?'],
      ['Il secondo è la carotide comune sinistra.', /carotid(?:(?!destr|succlavi)[^.;,])*sinistr/, 'Dopo il tronco brachiocefalico, quale arteria nasce?'],
      ['Il terzo è la succlavia sinistra.', /succlavi(?:(?!destr|carotid)[^.;,])*sinistr/, 'Manca l\'ultimo ramo: quale arteria va verso il braccio sinistro?']
    ]},
  {id: 'glicolisi', esame: 'Biochimica', testo: 'Quali sono le tappe irreversibili della glicolisi, e quanto rende una molecola di glucosio?',
    punti: [
      ['L\'esochinasi trasforma il glucosio in glucosio-6-fosfato. Nel fegato lo fa la glucochinasi.', /esochinas|glucochinas/, 'Qual è la prima tappa, quella che trattiene il glucosio nella cellula?'],
      ['La fosfofruttochinasi-1 forma il fruttosio-1,6-bisfosfato: è il punto di controllo principale.', /fosfofrutto|\bpfk/, 'Qual è la tappa di controllo più importante?'],
      ['La piruvato chinasi trasforma il fosfoenolpiruvato in piruvato.', /piruvato ?-?chinas/, 'E l\'ultima tappa irreversibile, qual è?'],
      ['In tutto si guadagnano 2 ATP e 2 NADH, e restano 2 molecole di piruvato.', /\b(2|due)\b[^.;,]*\batp\b[^.;]*\b(nett|nadh|piruvat)|(guadagn|nett|rend|resa|ricav|totale|tutto)[^.;]*\b(2|due)\b[^.;,]*\batp\b/, 'E il conto finale: quanti ATP si guadagnano, e che cos\'altro si forma?']
    ]}
];
const FINITO = 'Molto bene, non manca niente. Andiamo avanti.';  // audio/bene.mp3
