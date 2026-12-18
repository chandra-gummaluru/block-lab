// The outpost's status board (press O), and the Fabricator's dialogs.
export default function setup(api) {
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
