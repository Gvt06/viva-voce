'use strict';
/* L'aiutante che legge un file dello studente (PyMuPDF, python-docx) e poi si spegne. */
// Niente pulizia degli oggetti di Python: Safari la fa partire anche mentre Python legge dal disco, e Python si ferma del tutto.
// Qui non serve: questo aiutante vive il tempo di un file
self.FinalizationRegistry = class { register() {} unregister() {} };
importScripts('db.js', 'py/pyodide.js');
delete WebAssembly.Suspending;  // vedi nucleo.js
const WHEELS = [];  // le riempie costruisci.py
/* Il file in /in/file, letto dal disco a blocchi: un PDF da 200 MB non entra tutto in memoria. I blocchi usati da poco si tengono,
   perché PyMuPDF salta avanti e indietro a pezzetti, e ogni lettura dal disco costa. */
function openFile(py, file) {
  const BLOCK = 1 << 20, KEEP = 24, blocks = new Map(), disk = new FileReaderSync(), W = py.FS.filesystems.WORKERFS;
  W.stream_ops.read = (stream, buffer, offset, length, position) => {
    const i = Math.floor(position / BLOCK);
    const b = blocks.get(i) || new Uint8Array(disk.readAsArrayBuffer(file.slice(i * BLOCK, (i + 1) * BLOCK)));
    blocks.delete(i); blocks.set(i, b);
    if (blocks.size > KEEP) blocks.delete(blocks.keys().next().value);
    const part = b.subarray(position - i * BLOCK, position - i * BLOCK + length);
    buffer.set(part, offset);
    return part.length;
  };
  py.FS.mkdirTree('/in');
  py.FS.mount(W, {blobs: [{name: 'file', data: file}]}, '/in');
}
onmessage = async ({data: {file, key, job, mine}}) => {
  try {
    const [py, zip] = await Promise.all([loadPyodide({indexURL: 'py/'}), fetch('programma.zip').then(r => r.arrayBuffer())]).catch(e => { throw Object.assign(e, {net: true}); });
    await py.loadPackage(WHEELS.map(w => new URL('py/' + w, location.href).href), {messageCallback: () => {}, checkIntegrity: false});
    if (Object.keys(py.loadedPackages).length < WHEELS.length) throw Object.assign(new Error('librerie'), {net: true});  // senza rete loadPackage non dà errore
    py.registerJsModule('sito', perPython({
      letto: () => DB.get('arrivi', key + '/letto'),
      salva: rows => DB.save(mine, rows),
      pagina: (pagina, di) => postMessage({pagina, di}),
      memoria: () => py._module.HEAP8.length
    }));
    py.unpackArchive(zip, 'zip', {extractDir: '/app'});
    py.runPython("import sys; sys.path.insert(0, '/app')");
    openFile(py, file);
    postMessage({acceso: true});
    const out = await py.pyimport('lettore').go(key, job);
    postMessage(out ? {out} : {why: 'memoria'});
  } catch (e) { const why = String(e?.message || e); postMessage({why: why.slice(-400), net: !!e?.net, full: why.includes('QuotaExceeded')}); }
};
