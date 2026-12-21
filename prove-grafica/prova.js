const d = new URLSearchParams(location.search).get('d') || 'aula';
if (['aula', 'clinica', 'vivace'].includes(d)) document.getElementById('tema').href = d + '.css';
const t = document.getElementById('schermo');
document.querySelectorAll('.tema').forEach(s => s.append(t.content.cloneNode(true)));
document.querySelectorAll(`.scegli a[href="?d=${d}"]`).forEach(a => a.setAttribute('aria-current', 'page'));
