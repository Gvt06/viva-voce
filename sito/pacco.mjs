/* In comune tra la voce e la trascrizione: apre i modelli di un pacchetto e risponde a una richiesta per volta. */
import * as ort from './ort/ort.wasm.min.mjs';
const PHONE = /iPhone|iPad|Android/.test(navigator.userAgent);  // nei telefoni i processori lenti farebbero aspettare quelli veloci
ort.env.wasm.wasmPaths = new URL('./ort/', import.meta.url).href;
ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.max(1, Math.min(PHONE ? 2 : 4, navigator.hardwareConcurrency || 1)) : 1;

export const tensor = (data, dims, type = 'float32') => new ort.Tensor(type, data, dims);

/* Un file del pacchetto, ricomposto dalle sue parti. */
async function take({name, part, files}, file) {
  const [at, size] = files[file], out = new Uint8Array(size);
  for (let i = Math.floor(at / part); i * part < at + size; i++) {
    const r = await fetch(`${name}/${String(i).padStart(2, '0')}.bin`);
    if (!r.ok) throw new Error(`manca una parte (${r.status})`);
    const b = new Uint8Array(await r.arrayBuffer()), from = i * part;
    out.set(b.subarray(Math.max(0, at - from), at + size - from), Math.max(0, from - at));
  }
  return out;
}
export const facts = async pack => JSON.parse(new TextDecoder().decode(await take(pack, 'dati.json')));
// i pesi a 8 bit si ricompongono all'apertura (disable_quant_qdq): calcolare a 8 bit qui sarebbe più lento
export const model = async (pack, file) => ort.InferenceSession.create(await take(pack, file), {executionProviders: ['wasm'], extra: {session: {disable_quant_qdq: '1'}}});

/* ops: nome → (richiesta, smetti) => [risposta, da passare senza copiarla]. smetti() dà il tempo di sentire «basta» e in quel caso interrompe. */
export function serve(ops) {
  const enough = new Set();
  let was = Promise.resolve();
  onmessage = ({data: m}) => {
    if (m.op === 'basta') { enough.add(m.n); return; }
    was = was.then(async () => {
      const stop = async () => { await new Promise(r => setTimeout(r)); if (enough.has(m.n)) throw new Error('basta'); };
      try { await stop(); const [out, give] = await ops[m.op](m, stop); postMessage({n: m.n, out}, give || []); }
      catch (e) { postMessage({n: m.n, bad: String(e?.message || e).slice(0, 200)}); }
      enough.delete(m.n);
    });
  };
}
