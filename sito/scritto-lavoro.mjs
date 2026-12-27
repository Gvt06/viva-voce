/* La trascrizione sul computer dello studente: Whisper base a 8 bit. Meno precisa di Groq, ma senza account e senza rete. */
import {facts, model, serve, tensor} from './pacco.mjs';
const RATE = 16000, FFT = 400, HOP = 160, BINS = FFT / 2 + 1, MELS = 80, FRAMES = 3000, WINDOW = 30 * RATE, MIN = 20 * RATE;
const START = [50258, 50274, 50359, 50363], END = 50257, MAX = 220;  // inizio, italiano, trascrivi, senza orari; fine; parole al massimo per ogni mezzo minuto
let D = null, hear = null, write = null;

async function apri({pack}) {
  if (D) return [];
  const d = await facts(pack);
  hear = await model(pack, 'ascolta.onnx'); write = await model(pack, 'scrivi.onnx'); D = d;
  return [];
}
/* Lo spettro come lo vuole Whisper: 80 bande mel (scala di Slaney), logaritmo, tra −1 e 1 circa. */
const COS = Float32Array.from({length: FFT}, (_, i) => Math.cos(2 * Math.PI * i / FFT)), SIN = Float32Array.from({length: FFT}, (_, i) => Math.sin(2 * Math.PI * i / FFT));
const HANN = COS.map(c => 0.5 - 0.5 * c);
const BANDS = (() => {
  const mel = hz => hz < 1000 ? hz * 3 / 200 : 15 + Math.log(hz / 1000) * 27 / Math.log(6.4), hz = m => m < 15 ? m * 200 / 3 : 1000 * Math.exp(Math.log(6.4) / 27 * (m - 15));
  const p = Array.from({length: MELS + 2}, (_, i) => hz(mel(RATE / 2) * i / (MELS + 1)));
  return Array.from({length: MELS}, (_, m) => Array.from({length: BINS}, (_, k) => {
    const f = k * RATE / FFT, w = Math.min((f - p[m]) / (p[m + 1] - p[m]), (p[m + 2] - f) / (p[m + 2] - p[m + 1]));
    return [k, w * 2 / (p[m + 2] - p[m])];
  }).filter(([, w]) => w > 0));
})();
function spectrum(sound) {
  const out = new Float32Array(MELS * FRAMES).fill(-10), n = sound.length, at = i => { const j = Math.abs(i); return j < n ? sound[j] : 0; };
  const x = new Float32Array(FFT), power = new Float32Array(BINS), half = FFT / 2;
  let top = -10;
  for (let t = 0; t < FRAMES && t * HOP - half < n; t++) {
    for (let i = 0; i < FFT; i++) x[i] = at(t * HOP + i - half) * HANN[i];
    for (let k = 0; k < BINS; k++) {  // un'onda vera è simmetrica: bastano metà dei conti
      let re = x[0] + (k & 1 ? -x[half] : x[half]), im = 0;
      for (let i = 1, j = k; i < half; i++, j = (j + k) % FFT) { re += (x[i] + x[FFT - i]) * COS[j]; im += (x[i] - x[FFT - i]) * SIN[j]; }
      power[k] = re * re + im * im;
    }
    for (let m = 0; m < MELS; m++) {
      let s = 0;
      for (const [k, w] of BANDS[m]) s += w * power[k];
      const v = Math.log10(Math.max(s, 1e-10));
      out[m * FRAMES + t] = v; if (v > top) top = v;
    }
  }
  return out.map(v => (Math.max(v, top - 8) + 4) / 4);
}
/* Le parole di un pezzo di al massimo mezzo minuto. */
async function words(sound, stop) {
  const {last_hidden_state: heard} = await hear.run({input_features: tensor(spectrum(sound), [1, MELS, FRAMES])});
  const names = write.inputNames.filter(n => n.startsWith('past')), out = [];
  let past = Object.fromEntries(names.map(n => [n, tensor(new Float32Array(0), [1, 8, 0, 64])])), next = START, warm = false;
  while (out.length < MAX) {
    if (out.length % 8 === 0) await stop();
    const r = await write.run({input_ids: tensor(BigInt64Array.from(next, BigInt), [1, next.length], 'int64'), encoder_hidden_states: heard, use_cache_branch: tensor([warm], [1], 'bool'), ...past});
    const all = r.logits.dims[2], last = r.logits.data.subarray((next.length - 1) * all);
    for (const t of [...D.never, ...(out.length ? [] : D.notFirst)]) last[t] = -Infinity;
    let best = END;
    for (let t = 0; t <= END; t++) if (last[t] > last[best]) best = t;
    if (best === END || looping(out)) break;
    out.push(best); next = [best];
    past = Object.fromEntries(names.map(n => [n, warm && n.includes('.encoder.') ? past[n] : r[n.replace('past_key_values', 'present')]]));  // quello che ha sentito non cambia
    warm = true;
  }
  return new TextDecoder().decode(Uint8Array.from(out.map(t => D.words[t]).join(''), c => c.charCodeAt(0))).trim();
}
// nel silenzio Whisper può ripetere la stessa frase all'infinito
const looping = out => [2, 3, 4, 6, 8].some(n => out.length >= 4 * n && out.slice(-n).every((t, i) => [1, 2, 3].every(k => out[out.length - (k + 1) * n + i] === t)));

async function trascrivi({sound}, stop) {
  const said = [];
  for (let at = 0; at < sound.length;) {
    let end = Math.min(sound.length, at + WINDOW);
    if (end < sound.length) end = quiet(sound, at + MIN, end);  // si taglia dove tace, non a metà parola
    said.push(await words(sound.subarray(at, end), stop)); at = end;
  }
  return [said.filter(Boolean).join(' ')];
}
function quiet(sound, from, to) {
  const step = RATE / 10;
  let best = to, low = Infinity;
  for (let i = from; i + step <= to; i += step) {
    let s = 0;
    for (let k = i; k < i + step; k++) s += sound[k] * sound[k];
    if (s <= low) { low = s; best = i + step / 2; }
  }
  return Math.floor(best);
}
serve({apri, trascrivi});
