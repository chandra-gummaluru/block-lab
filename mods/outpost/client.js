// The outpost's status board (press O), and the Fabricator's dialogs.

export default function setup(api) {
  // ----- filling a tank or a barrel by hand, or taking water out of it -----
  for (const item of ['water_pail', 'wooden_pail', 'flask_empty']) api.onUse(item, () => {
    const t = api.target(); if (!t || !/^outpost:((house_|garden_)?tank|rain_barrel)(_\d)?$/.test(t.block)) return false;
    api.net.send('dip', { at: [t.x, t.y, t.z], item });
  });
  api.net.on('dipped', d => { if (d.item && !api.swap(d.item, d.becomes) && api.take(d.item, 1)) api.give(d.becomes, 1); api.toast(d.text, 3000); });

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
  api.net.on('give', d => { for (const [i, n] of Object.entries(d.take || {})) api.take(i, n); api.give(d.item, d.count); });

  // ----- the Fabricator: it prints from the schematics you carry (and copies the chips) -----
  const FAB_CSS = `
.modWindow.fabWin{width:min(680px,94vw);height:auto}
.fabWin .modPanelBody{display:grid;grid-template-columns:1fr 230px;gap:20px;min-height:300px}
.fabWin button{font:inherit;padding:5px 14px;cursor:pointer}.fabWin button:disabled{opacity:.5;cursor:default}
.fabRow{display:flex;flex-wrap:wrap;gap:6px;align-content:flex-start}.fabRow .slot{width:60px;height:60px;cursor:pointer;padding:0;border:0}.fabRow .slot img{width:46px;height:46px}
.fabRow .slot:hover{background:rgba(255,255,255,.16)}.fabRow .slot.on{outline:3px solid #f2c14e;outline-offset:-3px}
.fabPick{display:flex;flex-direction:column;gap:10px}.fabPick>img{width:88px;height:88px;align-self:center}.fabPick h2{font:inherit;font-size:20px;margin:0;text-align:center}
.fabMat{display:flex;align-items:center;gap:6px}.fabMat img{width:24px;height:24px}.fabMat i{font-style:normal;opacity:.6;margin-left:auto}.fabMat.short{color:#ff9a8a}
.fabNum{display:flex;align-items:center;justify-content:center;gap:10px}.fabNum output{min-width:3ch;text-align:center;font-size:20px}.fabMsg{min-height:1.4em;text-align:center}
`;
  if (!document.getElementById('fabCss')) { const st = document.createElement('style'); st.id = 'fabCss'; st.textContent = FAB_CSS; document.head.appendChild(st); }
  const ITEMS = ['copper_ingot', 'clay', 'iron_ingot', 'outpost:quartz', 'glass', 'gold_ingot'], ORDER = ['copper', 'clay', 'iron', 'quartz', 'glass', 'gold'], esc = t => String(t).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`), amount = v => (v % 1 ? v.toFixed(2).replace(/0+$/, '') : v);
  let fab = null, picked = '', times = 1;
  api.net.on('fabOpen', () => { fab = { win: api.window('Fabricator', 'fabWin') }; times = 1; picked = api.me().held || picked; });      // the schematic in your hand goes in
  const pack = () => Object.fromEntries(ITEMS.map(i => [i, api.count(i)]));
  api.net.on('chip', plan => api.net.send('print', { plan, times: 1, mine: pack(), chipper: true }));      // the Circuit Chipper's making one
  api.net.on('fab', d => { if (fab?.win.open) { fab.d = d; drawFab(); } });
  function drawFab() {
    const { win, d } = fab, mine = [...new Set(api.me().inventory.filter(Boolean).map(s => s.item))].filter(i => d.plans[i]);
    if (!mine.includes(picked)) picked = mine[0]; const it = d.plans[picked];
    const have = m => d.stock[m] + api.count(d.items[m]), need = it ? ORDER.filter(m => it.cost[m]) : [], can = it && (d.free || need.every(m => it.cost[m] * times <= have(m)));
    win.el.innerHTML = !it ? '<p>Bring a schematic. The ones for the basic parts are in the chest beside the Fabricator.</p>' : `
<div class="fabRow">${mine.map(i => `<button class="slot${i === picked ? ' on' : ''}" data-i="${esc(i)}"><img src="${api.icon(i)}" alt="${esc(api.itemName(i))}">${i.includes('.') ? `<span class="nm">${esc(i.split('.')[1])}</span>` : ''}</button>`).join('')}</div>
<div class="fabPick"><img src="${api.icon(it.item)}" alt=""><h2>${esc(api.itemName(it.item))}</h2>
<div class="fabNum"><button data-a="less" aria-label="Fewer">−</button><output>${it.n * times}</output><button data-a="more" aria-label="More">+</button></div>
${d.free ? '' : need.map(m => `<div class="fabMat${it.cost[m] * times > have(m) ? ' short' : ''}"><img src="${api.icon(d.items[m])}" alt="">${amount(it.cost[m] * times)} ${m}<i>of ${have(m)}</i></div>`).join('')}
<button data-a="print"${can ? '' : ' disabled'}>Print</button><div class="fabMsg">${esc(d.message || (d.printed ? 'Printed.' : ''))}</div></div>`;
    win.el.closest('.modWindow').focus();      // so that Esc still closes it: the button that was clicked is gone
    const again = () => { d.message = ''; d.printed = false; drawFab(); };
    win.el.onclick = e => {
      const slot = e.target.closest('[data-i]'), a = e.target.closest('[data-a]')?.dataset.a;
      if (slot) { if (picked !== slot.dataset.i) times = 1; picked = slot.dataset.i; again(); }
      else if (a === 'less') { times = Math.max(1, times - 1); again(); } else if (a === 'more') { times = Math.min(64, times + 1); again(); }
      else if (a === 'print') api.net.send('print', { plan: picked, times, mine: pack() });
    };
  }
}
