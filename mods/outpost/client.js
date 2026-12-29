// The outpost's status board (press O), the computer's window, and small dialogs.

export default function setup(api) {
  // ----- filling a tank or a barrel by hand, or taking water out of it -----
  for (const item of ['water_pail', 'wooden_pail', 'flask_empty']) api.onUse(item, () => {
    const t = api.target(); if (!t || !/^outpost:((house_|garden_)?tank|rain_barrel)(_\d)?$/.test(t.block)) return false;
    api.net.send('dip', { at: [t.x, t.y, t.z], item });
  });
  api.net.on('dipped', d => { if (d.item && !api.swap(d.item, d.becomes) && api.take(d.item, 1)) api.give(d.becomes, 1); api.toast(d.text, 3000); });

  // ----- the computer: a small shell. The server runs the commands (computer.py) and sends back the lines; here are the screen, the keys and the editor -----
  let pc = null;   // { win, pos, ctx, img, q, mode }
  const PC_CSS = `
.modWindow.pcWin{width:min(860px,94vw);height:min(680px,92vh)}.pcWin .modPanelBody{padding:0;display:flex;min-height:0;overflow:hidden}
.pcTerm,.pcEd,.pcRun{flex:1;min-width:0;display:none;background:#0a120e;margin:12px;box-shadow:0 0 0 3px #0c0b10;font:22px/1.18 VT323,ui-monospace,monospace;color:#5fe08a;text-shadow:none}
.pcTerm{overflow-y:auto;padding:10px 16px;cursor:text}.pcTerm div{white-space:pre-wrap;overflow-wrap:anywhere}.pcTerm .bit{color:#e3b448}.pcTerm .err{color:#ff8f7a}.pcTerm .dim{color:#4f9e6d;font-size:inherit}.pcTerm .in,.pcLine{color:#d9f7e3}
.pcLine{display:flex;gap:9px}.pcLine>*{height:26px;line-height:26px;min-height:0}.pcLine input{flex:1;min-width:0;background:none;border:0;outline:0;padding:0;margin:0;font:inherit;color:inherit;box-shadow:none;caret-color:#5fe08a}
.pcWin .pcLine input:focus,.pcWin textarea:focus,.pcWin canvas:focus{outline:0!important;border:0!important;box-shadow:none!important;background:none}
.pcEd,.pcRun{flex-direction:column}.pcEd textarea{flex:1;min-height:0;background:none;border:0;outline:0;margin:0;padding:10px 16px;font:21px/1.2 VT323,ui-monospace,monospace;color:#d9f7e3;resize:none;white-space:pre;tab-size:8;box-shadow:none;border-radius:0}
.pcBar{background:#5fe08a;color:#0a120e;padding:0 14px;display:flex;justify-content:space-between;gap:18px;font-size:20px;line-height:1.4}.pcBar button{all:unset;cursor:pointer}
.pcShow{flex:1;min-height:0;display:flex;background:#000}.pcShow canvas{flex:1;min-width:0;height:100%;object-fit:contain;image-rendering:pixelated;outline:0}.pcOut{flex:0 1 38%;margin:0;padding:10px 14px;overflow:auto;white-space:pre-wrap;font:inherit;background:#0a120e}.pcOut:empty{display:none}
.pcWin[data-m=term] .pcTerm{display:block}.pcWin[data-m=ed] .pcEd,.pcWin[data-m=run] .pcRun{display:flex}
`;
  const css = (id, text) => { if (!document.getElementById(id)) { const st = document.createElement('style'); st.id = id; st.textContent = text; document.head.appendChild(st); } };
  css('pcCss', PC_CSS);
  const typed = [];      // the commands typed here before, for the up arrow
  function pcMode(m) { pc.mode = m; pc.box.dataset.m = m; ({ term: pc.q('input'), ed: pc.q('textarea'), run: pc.q('canvas') })[m].focus({ preventScroll: true }); }
  function pcLines(lines) {
    const log = pc.q('.pcLog');
    for (const [text, kind] of lines) { const d = document.createElement('div'); d.className = kind; d.textContent = text || ' '; log.append(d); }
    while (log.children.length > 300) log.firstChild.remove();
    pc.q('.pcTerm').scrollTop = 1e6;
  }
  const pcKeep = () => api.net.send('pcBuf', { pos: pc.pos, source: pc.q('textarea').value });      // the editor's text stays with the computer until it's saved on the disk
  api.net.on('pcOpen', d => {
    if (pc?.win.open) pc.win.close();
    const win = api.window('Computer', 'pcWin');
    win.el.innerHTML = `<div class="pcTerm"><div class="pcLog"></div><div class="pcLine"><span>&gt;</span><input aria-label="Type a command" autocomplete="off" autocapitalize="off" spellcheck="false"></div></div>
<div class="pcEd"><textarea spellcheck="false" aria-label="The program on the disk"></textarea><div class="pcBar"><span></span><button data-a="save">Ctrl+S: save</button><button data-a="back">Esc: back to the shell</button></div></div>
<div class="pcRun"><div class="pcShow"><canvas width="64" height="64" tabindex="0" aria-label="The computer's screen"></canvas><pre class="pcOut"></pre></div><div class="pcBar"><span></span><button data-a="stop">Ctrl+C: stop</button></div></div>`;
    const box = win.el.closest('.modWindow'), q = sel => win.el.querySelector(sel), ctx = q('canvas').getContext('2d');
    pc = { win, box, pos: d.pos, ctx, img: ctx.createImageData(64, 64), q, mode: 'term', save: '' }; const me = pc, words = d.words || []; let back = typed.length;
    const run = text => api.net.send('pcCmd', { pos: d.pos, text }), save = () => { pcKeep(); run(me.save); };
    const leave = () => { pcKeep(); pcMode('term'); };
    win.el.onclick = e => {
      const a = e.target.closest('[data-a]')?.dataset.a;
      if (a === 'back') leave(); else if (a === 'save') { save(); leave(); } else if (a === 'stop') api.net.send('pcStop', { pos: d.pos });
      else if (me.mode === 'term' && !String(getSelection())) q('input').focus({ preventScroll: true }); else if (me.mode === 'run') q('canvas').focus({ preventScroll: true });
    };
    q('input').addEventListener('keydown', e => {
      const f = e.target;
      if (e.key === 'Enter') { const t = f.value.trim(); f.value = ''; if (t) { if (typed.at(-1) !== t) typed.push(t); back = typed.length; run(t); } }
      else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); back = Math.max(0, Math.min(typed.length, back + (e.key === 'ArrowUp' ? -1 : 1))); f.value = typed[back] || ''; f.setSelectionRange(99, 99); }
      else if (e.key === 'Tab') {      // the rest of the word, when only one command starts like this
        e.preventDefault(); const more = words.filter(w => w.startsWith(f.value) && w !== f.value); if (!f.value || !more.length) return;
        let same = more[0]; for (const w of more) while (!w.startsWith(same)) same = same.slice(0, -1); if (same.length > f.value.length) f.value = same;
      } else return;
      e.stopPropagation();
    });
    q('textarea').addEventListener('keydown', e => {
      if (e.key === 'Tab') { e.preventDefault(); e.target.setRangeText('\t', e.target.selectionStart, e.target.selectionEnd, 'end'); }
      else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); leave(); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); leave(); }
    });
    q('canvas').addEventListener('keydown', e => {
      if (e.ctrlKey && e.key.toLowerCase() === 'c') { e.preventDefault(); api.net.send('pcStop', { pos: d.pos }); return; }
      if (e.key === 'Escape' || e.ctrlKey || e.metaKey) return;
      let k = null;
      if (e.key.length === 1) k = e.key.charCodeAt(0); else if (e.key === 'Enter') k = 10; else if (e.key === 'Backspace') k = 8;
      if (k !== null && k < 128) { e.preventDefault(); api.net.send('pcKey', { pos: d.pos, key: k }); }
    });
    pcLines(d.log || []); setTimeout(() => { if (pc === me && win.open) pcMode(me.mode); }, 20);
    const poll = setInterval(() => { if (win.open) return; clearInterval(poll); if (me.mode === 'ed') api.net.send('pcBuf', { pos: d.pos, source: q('textarea').value }); api.net.send('pcClose', { pos: d.pos }); if (pc === me) pc = null; }, 300);
  });
  const mine = d => pc && pc.pos === d.pos && pc.win.open;
  api.net.on('pcOff', d => { if (mine(d)) { pc.win.close(); api.toast('The power went out.'); } });
  api.net.on('pcLog', d => { if (d.lines.some(l => l[0].includes('0001  printing'))) started = true; if (!mine(d)) return; if (d.clear) pc.q('.pcLog').innerHTML = ''; pcLines(d.lines); });
  api.net.on('pcEdit', d => { if (!mine(d)) return; pc.q('textarea').value = d.source; pc.save = d.save; pc.q('.pcEd span').textContent = d.name ? `${d.name}.asm` : 'new program'; pcMode('ed'); pc.q('textarea').setSelectionRange(0, 0); pc.q('textarea').scrollTop = 0; });
  api.net.on('pc', d => {
    if (!mine(d)) return;
    if (d.running && pc.mode !== 'run') { if (pc.mode === 'ed') pcKeep(); pc.q('.pcRun span').textContent = `${d.name}.asm is running`; pcMode('run'); }
    else if (!d.running && pc.mode === 'run') pcMode('term');
    const out = pc.q('.pcOut'); if (out.textContent !== d.out) { out.textContent = d.out; out.scrollTop = 1e6; }
    if (d.screen) {
      const raw = atob(d.screen), px = pc.img.data;
      for (let i = 0, j = 0; i < 4096; i++, j += 3) { px[4 * i] = raw.charCodeAt(j); px[4 * i + 1] = raw.charCodeAt(j + 1); px[4 * i + 2] = raw.charCodeAt(j + 2); px[4 * i + 3] = 255; }
      pc.ctx.putImageData(pc.img, 0, 0);
    }
  });

  // ----- the tutorial's part about the workshop: print something, from a schematic, with the computer -----
  const lesson = api.lessonTools(); let started = false, made = false, fed = false;
  const fabBox = () => { const b = api.box(); return b?.block === 'outpost:fabricator' ? b.slots : null; };
  api.lesson({
    id: 'workshop', title: 'The workshop', when: looking => { if (!looking) started = made = fed = false; return api.mode() === 'survival' && !!lesson.nearest('outpost:computer', 'outpost:fabricator') && !lesson.nearest('power:panel'); }, steps: [
      { text: 'Take a schematic', keys: ['right'], more: 'They\'re on the shelves over the Fabricator. Hold Shift and click one to take it.', mark: () => lesson.nearest(/_shelves$/, 'outpost:fabricator'), done: () => lesson.has(n => /schematic/.test(n)) || !!fabBox()?.[0] },
      { text: 'Put it in the Fabricator', keys: ['right'], more: 'It goes in the slot on the left.', mark: () => lesson.nearest('outpost:fabricator'), done: () => !!fabBox()?.[0] },
      { text: 'Give it some materials', keys: ['right'], more: 'They\'re on the shelf to the left of the schematics. What it needs is written under its slots.', mark: () => (lesson.has(n => /^(copper|iron)_ingot$/.test(n)) ? null : lesson.nearest(/_shelves$/, 'outpost:disk_drive')) || lesson.nearest('outpost:fabricator'), done: () => { const b = fabBox(); if (b?.slice(1, 10).some(Boolean)) fed = true; return fed || started; } },
      { text: 'Tell it to print', keys: ['right'], window: '.pcWin', more: 'Right-click the computer, type `dev -# 1 run` and press Enter.', mark: () => lesson.nearest('outpost:computer'), done: () => started },
      { text: 'Take out what it made', keys: ['right'], more: 'It\'s in the slot on the right.', mark: () => lesson.nearest('outpost:fabricator'), done: () => { const b = fabBox(); if (b?.[10]) made = true; return started && made && !!b && !b[10]; } },
    ],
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
  // something for our pack: a disk, a chip, or half the materials of a part we took out
  api.net.on('give', d => { for (const [i, n] of Object.entries(d.take || {})) api.take(i, n); api.give(d.item, d.count); });

  // the Circuit Chipper makes a chip from the materials we carry: only this side knows what they are
  const ITEMS = ['copper_ingot', 'clay', 'iron_ingot', 'outpost:quartz', 'glass', 'gold_ingot'];
  api.net.on('chip', plan => api.net.send('make', { plan, mine: Object.fromEntries(ITEMS.map(i => [i, api.count(i)])) }));
}
