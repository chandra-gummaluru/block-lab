// The browser half of the circuits mod: the info panel (I), settings of what you look at (R), the chips menu (G),
// and the small forms the server asks us to show.
export default function setup(api) {
  const panel = api.panel('Circuit info');
  panel.el.innerHTML = '<p class="ci">Look at a wire or part.</p>';
  const out = panel.el.querySelector('.ci');
  let timer = null, last = '';

  const ask = () => { const t = api.target(); if (t) api.net.send('probe', { x: t.x, y: t.y, z: t.z }); else api.net.send('probe', null); };
  api.net.on('probe', d => {
    const text = (d && d.lines && d.lines.length) ? d.lines.join('\n') : 'Look at a wire or part.';
    if (text !== last) { last = text; out.textContent = text; out.style.whiteSpace = 'pre-wrap'; }
  });
  api.onName(t => api.net.send('name', { x: t.x, y: t.y, z: t.z }));
  api.net.on('name', d => api.toast(d.text, 5000));

  api.net.on('back', d => { if (api.mode() === 'survival') api.give(d.item, 1); });      // there was no room for it

  api.key('KeyI', () => {
    panel.toggle(); clearInterval(timer);
    if (panel.visible) { ask(); timer = setInterval(ask, 200); }
  }, 'Circuit info: what you look at and its values');

  api.key('KeyR', () => {
    const t = api.target();
    if (!t) { api.toast('Look at a part first'); return; }
    api.net.send('configure', { x: t.x, y: t.y, z: t.z });
  }, 'Settings of the part you look at (pin names, widths, values)');

  api.key('KeyG', () => {
    const t = api.target();
    api.net.send('chips', { target: t ? { x: t.x, y: t.y, z: t.z } : null });
  }, 'Chips: save a circuit as a chip, choose one to place');

  api.net.on('ask', async spec => {
    const r = await api.ask(spec);
    api.net.send('answer', { id: spec.id, button: r ? r.button : null, values: r ? r.values : null });
  });
}
