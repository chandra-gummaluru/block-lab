// The browser half of the switches mod: a panel (press C) showing the numbers the server keeps.
export default function setup(api) {
  const panel = api.panel('Circuits');
  panel.el.innerHTML =
    '<p>Right-click a lever to switch it. Wire carries the signal 15 blocks; lamps light next to a signal.</p><p class="stats">…</p>';
  api.net.on('stats', s => {
    panel.el.querySelector('.stats').textContent = `Levers flipped: ${s.flips}. Lamps lit: ${s.lit}.`;
  });
  let timer = null;
  api.key(
    'KeyC',
    () => {
      panel.toggle();
      clearInterval(timer);
      if (panel.visible) {
        api.net.send('stats?');
        timer = setInterval(() => api.net.send('stats?'), 1000);
      }
    },
    'Circuits panel',
  );
}
