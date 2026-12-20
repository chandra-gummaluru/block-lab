// The outpost's status board (press O), and the Fabricator's dialogs.
// ----- the lab books -----
const esc = t => t.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function inline(t) {
  return esc(t)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[^\w*])\*([^*\s][^*]*)\*/g, '$1<i>$2</i>');
}
/** The Markdown the books use: # headings, paragraphs, - lists, - [ ] checklists, 1. lists, | tables |,
 *  ![caption](picture.png), ``` code blocks ```, > notes, and `code`, *italics* and **bold** inside text. */
export function markdown(src, asset) {
  const lines = src.replace(/\r/g, '').split('\n'), out = [];
  let i = 0;
  const para = [];
  const flush = () => { if (para.length) { out.push(`<p>${inline(para.join(' '))}</p>`); para.length = 0; } };
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { flush(); i++; continue; }
    let m;
    if (l.startsWith('```')) {
      flush(); const code = []; i++;
      while (i < lines.length && !lines[i].startsWith('```')) code.push(lines[i++]);
      i++; out.push(`<pre class="bkCode">${esc(code.join('\n'))}</pre>`); continue;
    }
    if ((m = l.match(/^(#{1,4})\s+(.*)/))) { flush(); const n = m[1].length; out.push(`<h${n + 1}>${inline(m[2])}</h${n + 1}>`); i++; continue; }
    if ((m = l.match(/^!\[([^\]]*)\]\(([^)]+)\)/))) {
      flush();
      out.push(`<figure><img src="${esc(asset(m[2]))}" alt="${esc(m[1])}">${m[1] ? `<figcaption>${inline(m[1])}</figcaption>` : ''}</figure>`);
      i++; continue;
    }
    if (l.startsWith('|')) {
      flush(); const rows = [];
      while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++]);
      const cells = r => r.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
      const head = cells(rows[0]), body = rows.slice(rows[1] && /^\|[\s:|-]+\|?$/.test(rows[1]) ? 2 : 1).map(cells);
      out.push(`<table><thead><tr>${head.map(c => `<th>${inline(c)}</th>`).join('')}</tr></thead><tbody>` +
        body.map(r => `<tr>${r.map(c => `<td>${inline(c)}</td>`).join('')}</tr>`).join('') + '</tbody></table>');
      continue;
    }
    if (l.startsWith('>')) {
      flush(); const note = [];
      while (i < lines.length && lines[i].startsWith('>')) note.push(lines[i++].replace(/^>\s?/, ''));
      out.push(`<div class="bkNote">${inline(note.join(' '))}</div>`); continue;
    }
    if (/^\s*(- |\d+\. )/.test(l)) {
      flush(); const ordered = /^\s*\d+\./.test(l), items = [];
      while (i < lines.length && (/^\s*(- |\d+\. )/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
        const x = lines[i++];
        if (/^\s*(- |\d+\. )/.test(x)) items.push(x.replace(/^\s*(- |\d+\. )/, '')); else items[items.length - 1] += ' ' + x.trim();
      }
      const check = items.every(x => x.startsWith('[ ] '));
      out.push(`<${ordered ? 'ol' : 'ul'}${check ? ' class="bkCheck"' : ''}>` +
        items.map(x => check ? `<li><label><input type="checkbox"> ${inline(x.slice(4))}</label></li>` : `<li>${inline(x)}</li>`).join('') +
        `</${ordered ? 'ol' : 'ul'}>`);
      continue;
    }
    para.push(l.trim()); i++;
  }
  flush();
  return out.join('\n');
}

const BOOK_CSS = `
.bkBook .modPanelBody{font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:6px 22px 22px;text-shadow:none}
.bkBook h2{font:600 24px/1.2 "Pixelify Sans",system-ui,sans-serif;margin:14px 0 6px}
.bkBook h3{font:600 18px/1.25 "Pixelify Sans",system-ui,sans-serif;margin:18px 0 4px}
.bkBook h4{font-size:15px;margin:12px 0 2px}
.bkBook p{margin:6px 0}
.bkBook ul,.bkBook ol{margin:6px 0;padding-left:24px}.bkBook li{margin:2px 0}
.bkBook ul.bkCheck{list-style:none;padding-left:4px}
.bkBook table{border-collapse:collapse;margin:8px 0;font-size:14px;width:100%}
.bkBook th,.bkBook td{border-bottom:1px solid rgba(128,128,128,.45);padding:4px 8px;text-align:left;vertical-align:top}
.bkBook th{border-bottom-width:2px}
.bkBook code{font:13px ui-monospace,Menlo,Consolas,monospace;background:rgba(128,128,128,.18);padding:0 3px;border-radius:2px}
.bkBook pre.bkCode{font:13px/1.4 ui-monospace,Menlo,Consolas,monospace;background:rgba(128,128,128,.15);padding:8px;overflow:auto}
.bkBook figure{margin:10px 0;text-align:center}.bkBook figure img{max-width:min(100%,640px);image-rendering:pixelated;background:#f2e9d8}
.bkBook figcaption{font-size:13px;opacity:.85;margin-top:3px}
.bkBook .bkNote{border-left:4px solid #d9a441;padding:4px 10px;margin:8px 0;background:rgba(217,164,65,.12)}
.bkTabs{display:flex;gap:4px;flex-wrap:wrap;margin:8px 0 4px}.bkTabs button{font:inherit;font-size:13px;padding:2px 8px;cursor:pointer}
.bkTabs button.on{font-weight:700;outline:2px solid #d9a441}
`;

export default function setup(api) {
  if (!document.getElementById('bkCss')) { const st = document.createElement('style'); st.id = 'bkCss'; st.textContent = BOOK_CSS; document.head.appendChild(st); }
  let win = null;
  api.net.on('book', d => {
    if (!win || !win.open) win = api.window('Lab book', 'bkBook');
    if (!d.labs || !d.labs.length) { win.head.textContent = 'Lab book'; win.el.innerHTML = `<p>${esc(d.message || 'No lab book is open yet.')}</p>`; return; }
    win.head.textContent = d.title || `Lab ${d.lab}`;
    let tabs = '';
    if (d.labs.length > 1) {
      tabs = '<div class="bkTabs">' + d.labs.map(n => `<button data-lab="${n}" class="${n === d.lab ? 'on' : ''}">Lab ${n}${n === d.current ? ' (open to students)' : ''}</button>`).join('') + '</div>';
      if (d.staff) tabs += `<p class="small" style="opacity:.8;margin:0 0 6px">You are staff, so you can read every book. ${d.current ? `Students in this world can read only Lab ${d.current}.` : 'Students in this world can\'t read any book yet.'} Change it in the world's settings, under Lab book.</p>`;
    }
    win.el.innerHTML = tabs + markdown(d.text.split('\n').slice(1).join('\n'), f => api.asset(f));
    win.el.scrollTop = 0;
    for (const b of win.el.querySelectorAll('.bkTabs button')) b.onclick = () => api.net.send('book?', { lab: Number(b.dataset.lab) });
  });
  api.net.on('bookChanged', () => { if (win && win.open) api.net.send('book?', {}); });
  api.key('KeyB', () => api.net.send('book?', {}), 'Read this lab\'s book');
  for (let n = 1; n <= 9; n++) api.onUse(`book_${n}`, () => api.net.send('book?', { lab: n }));

  // ----- the computer (Lab 7) -----
  let pc = null;   // { win, pos, canvas, ctx, ... }
  const PC_CSS = `
.pcWin .modPanelBody{display:flex;flex-direction:column;gap:6px;font:14px/1.4 system-ui,sans-serif;text-shadow:none}
.pcTabs{display:flex;gap:4px}.pcTabs button{font:inherit;padding:2px 10px;cursor:pointer}.pcTabs button.on{font-weight:700;outline:2px solid #5fe08a}
.pcPane{flex:1;min-height:0;display:flex;flex-direction:column;gap:6px}.pcPane[hidden]{display:none}
.pcScreen{display:flex;gap:14px;align-items:flex-start}
.pcScreen canvas{flex:none;width:384px;height:384px;image-rendering:pixelated;background:#000;outline:3px solid #2b2f37;cursor:text}
.pcScreen canvas:focus{outline-color:#5fe08a}
.pcSrc{flex:1;min-height:260px;font:13px/1.35 ui-monospace,Menlo,Consolas,monospace;white-space:pre;tab-size:8;resize:none}
.pcRow{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.pcRow button,.pcRow select{font:inherit;padding:3px 10px;cursor:pointer}
.pcStatus{font-size:13px;white-space:pre-wrap}.pcStatus.err{color:#ff8a7a}
.pcOut,.pcRes{font:12px/1.35 ui-monospace,monospace;white-space:pre-wrap;max-height:140px;overflow:auto;background:rgba(0,0,0,.2);padding:4px 6px;margin:0}
`;
  if (!document.getElementById('pcCss')) { const st = document.createElement('style'); st.id = 'pcCss'; st.textContent = PC_CSS; document.head.appendChild(st); }
  api.net.on('pcOpen', d => {
    if (pc && pc.win.open) pc.win.close();
    const win = api.window('Computer', 'pcWin');
    win.el.innerHTML = `
<div class="pcTabs"><button data-t="screen" class="on">Screen</button><button data-t="prog">Program</button><button data-t="test">Test benches</button></div>
<div class="pcPane" data-p="screen"><div class="pcScreen"><canvas width="64" height="64" tabindex="0" title="Click here, then type: keys go to the keyboard"></canvas>
<div><p class="pcStatus"></p><p class="small">Click the screen, then type: your keys go to the computer's keyboard (KBREADY, KBDATA). Esc closes this window.</p><pre class="pcOut"></pre></div></div></div>
<div class="pcPane" data-p="prog" hidden><textarea class="pcSrc" spellcheck="false" placeholder="Paste your MIPS program here (the same .asm you run in MARS), then Load and run."></textarea>
<div class="pcRow"><button data-a="load">Load and run</button><button data-a="stop">Stop</button><span class="pcStatus"></span></div></div>
<div class="pcPane" data-p="test" hidden><p>Runs a test bench on the program in the Program tab (what's typed there now, even if you haven't loaded it).</p>
<div class="pcRow"><select class="pcBench"></select><button data-a="test">Run</button></div><pre class="pcRes">Choose a test bench and press Run.</pre></div>`;
    const q = sel => win.el.querySelector(sel), qa = sel => [...win.el.querySelectorAll(sel)];
    const canvas = q('canvas'), ctx = canvas.getContext('2d'), src = q('.pcSrc');
    src.value = d.source || '';
    for (const b of d.benches || []) { const o = document.createElement('option'); o.value = o.textContent = b; q('.pcBench').appendChild(o); }
    for (const b of qa('.pcTabs button')) b.onclick = () => {
      for (const x of qa('.pcTabs button')) x.classList.toggle('on', x === b);
      for (const p of qa('.pcPane')) p.hidden = p.dataset.p !== b.dataset.t;
      if (b.dataset.t === 'screen') canvas.focus();
    };
    src.addEventListener('keydown', e => { if (e.key === 'Tab') { e.preventDefault(); src.setRangeText('\t', src.selectionStart, src.selectionEnd, 'end'); } });
    q('[data-a=load]').onclick = () => api.net.send('pcLoad', { pos: d.pos, source: src.value });
    q('[data-a=stop]').onclick = () => api.net.send('pcStop', { pos: d.pos });
    q('[data-a=test]').onclick = () => { q('.pcRes').textContent = 'Running…'; api.net.send('pcTest', { pos: d.pos, bench: q('.pcBench').value, source: src.value }); };
    canvas.addEventListener('keydown', e => {
      if (e.key === 'Escape') return;
      let k = null;
      if (e.key.length === 1) k = e.key.charCodeAt(0); else if (e.key === 'Enter') k = 10; else if (e.key === 'Backspace') k = 8;
      if (k !== null && k < 128) { e.preventDefault(); api.net.send('pcKey', { pos: d.pos, key: k }); }
    });
    const img = ctx.createImageData(64, 64);
    pc = { win, pos: d.pos, ctx, img, q, qa };
    setTimeout(() => canvas.focus(), 50);
    const poll = setInterval(() => { if (!win.open) { clearInterval(poll); api.net.send('pcClose', { pos: d.pos }); if (pc && pc.win === win) pc = null; } }, 500);
  });
  api.net.on('pc', d => {
    if (!pc || pc.pos !== d.pos || !pc.win.open) return;
    const bus = d.bus || [];
    const parts = [d.running ? 'Running.' : 'Not running.'];
    if (!bus.includes('screen')) parts.push('No screen on the bus.');
    if (!bus.includes('keyboard')) parts.push('No keyboard on the bus.');
    if (!bus.includes('radio')) parts.push('No radio on the bus.'); else parts.push(d.linked ? 'The radio can hear the robot.' : 'The radio\'s link address doesn\'t match the robot\'s.');
    const text = (d.error ? d.error + '\n' : '') + parts.join(' ');
    for (const el of pc.qa('.pcStatus')) { el.textContent = text; el.classList.toggle('err', !!d.error); }
    pc.q('.pcOut').textContent = d.out || '';
    pc.q('.pcOut').hidden = !d.out;
    if (d.screen) {
      const raw = atob(d.screen), px = pc.img.data;
      for (let i = 0, j = 0; i < 4096; i++, j += 3) { px[4 * i] = raw.charCodeAt(j); px[4 * i + 1] = raw.charCodeAt(j + 1); px[4 * i + 2] = raw.charCodeAt(j + 2); px[4 * i + 3] = 255; }
      pc.ctx.putImageData(pc.img, 0, 0);
    }
  });
  api.net.on('pcTest', d => {
    if (!pc || pc.pos !== d.pos) return;
    pc.q('.pcRes').textContent = `${d.bench}: ${d.ok ? 'PASS' : 'FAIL'}\n` + (d.lines || []).join('\n');
  });

  const panel = api.panel('Outpost');
  panel.el.innerHTML = '<p class="os" style="white-space:pre-wrap">…</p>';
  const out = panel.el.querySelector('.os');
  let timer = null;
  api.net.on('status', d => { out.textContent = (d.lines || []).join('\n'); });
  api.key('KeyO', () => {
    panel.toggle(); clearInterval(timer);
    if (panel.visible) { api.net.send('status?'); timer = setInterval(() => api.net.send('status?'), 1000); }
  }, 'Outpost: sol, supplies, tanks, materials and weather');

  api.net.on('ask', async spec => {
    const r = await api.ask(spec);
    api.net.send('answer', { id: spec.id, button: r ? r.button : null, values: r ? r.values : null });
  });
  // the Fabricator printed something for us
  api.net.on('give', d => { api.give(d.item, d.count); });
  // put every material we carry into the Fabricator
  api.net.on('deposit?', items => {
    const got = {};
    for (const it of items) { const n = api.count(it); if (n) got[it] = api.take(it, n); }
    api.net.send('deposit', got);
  });
}
