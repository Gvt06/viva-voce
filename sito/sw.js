'use strict';
/* Il sito anche senza rete: pagine e librerie restano nel dispositivo, e i grafici arrivano dall'archivio del browser.
   Un file si usa solo se è quello previsto (impronta): due versioni del sito non si mescolano mai. */
importScripts('db.js');
// li scrive costruisci.py. FILES: percorso → impronta ('' è la pagina). CORE: le librerie che servono sempre. RULES: l'impronta di _headers
const FILES = {}, CORE = [], RULES = '';
const HEAVY = /^(py|ort|voce|scritto)\//;  // si tengono quando servono la prima volta
const HERE = new URL('./', location.href), STORE = 'vivavoce';
// una copia tiene anche le intestazioni con cui è arrivata: se cambiano, i file si riprendono (non quelli pesanti)
const key = path => new URL(`${path}?${FILES[path]}${HEAVY.test(path) ? '' : RULES}`, HERE).href;

async function bring(path) {
  const r = await fetch(new URL(path, HERE), {cache: 'no-cache', credentials: 'omit'}), body = await r.clone().arrayBuffer();
  const sum = [...new Uint8Array(await crypto.subtle.digest('SHA-256', body))].map(x => x.toString(16).padStart(2, '0')).join('');
  if (!r.ok || !sum.startsWith(FILES[path])) { if (r.ok) registration.update().catch(() => {}); throw new TypeError(`${path}: non è quello previsto`); }
  await (await caches.open(STORE)).put(key(path), r.clone()).catch(() => {});  // senza spazio si usa lo stesso
  return r;
}
const have = async path => await (await caches.open(STORE)).match(key(path)) || bring(path);

oninstall = e => e.waitUntil((async () => {
  const had = new Set((await (await caches.open(STORE)).keys()).map(r => decodeURIComponent(new URL(r.url).pathname.slice(HERE.pathname.length))));
  await Promise.all(Object.keys(FILES).filter(p => !HEAVY.test(p) || p.startsWith('py/') && had.has(p)).map(have));
})());
onactivate = e => e.waitUntil((async () => {
  const c = await caches.open(STORE), good = new Set(Object.keys(FILES).map(key));
  await Promise.all((await c.keys()).filter(r => !good.has(r.url)).map(r => c.delete(r)));
  await clients.claim();
})());
onmessage = e => {
  if (e.data === 'adesso') skipWaiting();
  if (e.data === 'tieni') e.waitUntil(CORE.reduce((was, p) => was.then(() => have(p)), Promise.resolve()).catch(() => {}));
};
async function figure(name) {
  const b = await DB.get('figure', name).catch(() => null);
  return b ? new Response(b, {headers: {'Content-Type': 'image/png'}}) : new Response('', {status: 404});
}
onfetch = e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== HERE.origin || !url.pathname.startsWith(HERE.pathname)) return;
  const path = decodeURIComponent(url.pathname.slice(HERE.pathname.length));
  if (path.startsWith('figure/')) e.respondWith(figure(path.slice(7)));
  else if (path in FILES) e.respondWith(have(path));
};
