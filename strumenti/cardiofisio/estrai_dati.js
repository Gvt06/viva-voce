// Estrae i dati di CardioFisio (scene, passi, domande, argomenti) dagli oggetti letterali del bundle.
const fs = require('fs'), vm = require('vm');
const s = fs.readFileSync(process.argv[2], 'utf8');
function literalAt(i) {
  let depth = 0, str = null;
  for (let j = i; j < s.length; j++) {
    const c = s[j];
    if (str) { if (c === '\\') { j++; continue; } if (c === str) str = null; continue; }
    if (c === '`' || c === '"' || c === "'") { str = c; continue; }
    if (c === '{' || c === '[') depth++;
    else if (c === '}' || c === ']') { depth--; if (depth === 0) return s.slice(i, j + 1); }
  }
  return null;
}
function evalLit(src) { try { return vm.runInNewContext('(' + src + ')', {}, {timeout: 1000}); } catch (e) { return {__err: String(e).slice(0, 120)}; } }
const out = {scene: [], domande: [], argomenti: [], errori: []};
const seen = new Set();
const re = /\{id:`(L\d\d(?:-[\w-]+)?)`/g;
let m;
while ((m = re.exec(s))) {
  const lit = literalAt(m.index);
  if (!lit || seen.has(m.index)) continue;
  seen.add(m.index);
  const o = evalLit(lit);
  if (o.__err) { out.errori.push([m[1], o.__err, lit.slice(0, 200)]); continue; }
  if (Array.isArray(o.passi)) out.scene.push(o);
  else if (/^L\d\d$/.test(o.id)) out.argomenti.push(o);
}
const reQ = /\{domande:\[/g;
while ((m = reQ.exec(s))) {
  const o = evalLit(literalAt(m.index));
  if (o.__err) { out.errori.push(['domande', o.__err]); continue; }
  out.domande.push(...o.domande);
}
fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 1));
console.log('scene', out.scene.length, 'argomenti', out.argomenti.length, 'domande', out.domande.length, 'errori', out.errori.length);
console.log('esempio argomento:', JSON.stringify(out.argomenti[0] || {}).slice(0, 600));
console.log('chiavi scene:', [...new Set(out.scene.flatMap(o => Object.keys(o)))].join(', '));
console.log('errori:', JSON.stringify(out.errori.slice(0, 5)));
// valori di riferimento, formule e sigle: array dopo le rispettive chiavi
function arrAfter(key) {
  const res = [];
  let i = -1;
  while ((i = s.indexOf(key, i + 1)) >= 0) {
    const lit = literalAt(i + key.length - 1);
    const o = evalLit(lit);
    if (!o.__err && Array.isArray(o)) res.push(o);
  }
  return res;
}
const extra = {gruppi: arrAfter('gruppi:['), formule: arrAfter('formule:['), sigle: arrAfter('sigle:['), voci: arrAfter('legenda:[')};
for (const k in extra) console.log(k, extra[k].length, JSON.stringify(extra[k][0] || '').slice(0, 400));
fs.writeFileSync(process.argv[3].replace('.json', '-extra.json'), JSON.stringify(extra, null, 1));
