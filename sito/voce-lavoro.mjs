/* La voce del docente: Supertonic 3 (31 lingue, qui l'italiano). Dal testo alla durata, poi al suono in STEPS passaggi, poi all'onda. */
import {facts, model, serve, tensor} from './pacco.mjs';
const STEPS = 5, PACE = 1.05, REST = 0.2;  // passaggi, ritmo, secondi di pausa dopo la frase
let D = null;
const M = {};

async function apri({pack}) {
  if (D) return [];
  const d = await facts(pack);
  for (const n of ['duration_predictor', 'text_encoder', 'vector_estimator', 'vocoder']) M[n] = await model(pack, n + '.onnx');
  D = d;
  return [];
}
/* Come lo prepara chi ha fatto il modello (supertone-inc/supertonic, web/helper.js). */
function clean(text) {
  const t = text.normalize('NFKD').replace(/[–‑—−]/g, '-').replace(/[_[\]|/#→←]/g, ' ').replace(/[“”]/g, '"').replace(/[‘’´`]/g, "'").replace(/[^\u0000-\u20ff]/g, '')
    .replace(/ +([,.!?;:'])/g, '$1').replace(/\s+/g, ' ').trim();
  return `<it>${t}${/[.!?;:,'")\]}…»]$/.test(t) ? '' : '.'}</it>`;
}
async function di({text, voice}, stop) {
  const t = clean(text), n = t.length, {ttl, dp} = D.voices[voice];
  const text_ids = tensor(BigInt64Array.from([...t], c => BigInt(D.letters[c.charCodeAt(0)] ?? -1)), [1, n], 'int64'), text_mask = tensor(new Float32Array(n).fill(1), [1, 1, n]);
  const style_ttl = tensor(Float32Array.from(ttl[0]), ttl[1]), style_dp = tensor(Float32Array.from(dp[0]), dp[1]);
  const secs = (await M.duration_predictor.run({text_ids, style_dp, text_mask})).duration.data[0] / PACE;
  const {text_emb} = await M.text_encoder.run({text_ids, style_ttl, text_mask});
  const size = Math.floor(secs * D.rate), len = Math.ceil(size / D.chunk), latent_mask = tensor(new Float32Array(len).fill(1), [1, 1, len]);
  let x = Float32Array.from({length: D.dim * len}, () => Math.sqrt(-2 * Math.log(Math.max(1e-4, Math.random()))) * Math.cos(2 * Math.PI * Math.random()));
  for (let k = 0; k < STEPS; k++) {
    await stop();
    x = (await M.vector_estimator.run({noisy_latent: tensor(x, [1, D.dim, len]), text_emb, style_ttl, latent_mask, text_mask,
      current_step: tensor(new Float32Array([k]), [1]), total_step: tensor(new Float32Array([STEPS]), [1])})).denoised_latent.data;
  }
  const wave = wav((await M.vocoder.run({latent: tensor(x, [1, D.dim, len])})).wav_tts.data.subarray(0, size), D.rate);
  return [{wave, secs}, [wave]];
}
function wav(x, rate) {
  const n = x.length + Math.floor(REST * rate), b = new ArrayBuffer(44 + 2 * n), v = new DataView(b), tag = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  tag(0, 'RIFF'); v.setUint32(4, 36 + 2 * n, true); tag(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, 2 * rate, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); tag(36, 'data'); v.setUint32(40, 2 * n, true);
  const out = new Int16Array(b, 44);
  for (let i = 0; i < x.length; i++) out[i] = Math.max(-1, Math.min(1, x[i])) * 32767;
  return b;
}
serve({apri, di});
