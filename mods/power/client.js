// The browser half of the electricity mod: the soldering iron, and wire laid across wire.
export default function setup(api) {
  api.onBlock(({ x, y, z, block, item, point }) => {
    const wire = /^power:wire(_on)?$/.test(block), over = /^circuits:cross/.test(block);
    if (item === 'power:soldering_iron' && (wire || over)) { api.net.send('solder', { at: [x, y, z], point }); return true; }
    if (item === 'power:wire' && wire) { api.net.send('across', { at: [x, y, z] }); return true; }
    return false;
  });
  // the tutorial's part about electricity, in a house that has a fuse box and nothing feeding it yet
  const lesson = api.lessonTools(), dead = () => lesson.nearest('power:panel'), gen = () => lesson.nearest(/^power:generator/, 'power:panel');
  api.lesson({
    id: 'power', title: 'Electricity', when: () => api.mode() === 'survival' && !!dead() && !!gen(), steps: [
      { text: 'Get coal and power cable', keys: ['right'], more: 'They\'re in the chest in the cellar, beside the generator. It\'s dark down there: hold a torch.', mark: () => lesson.nearest(/_chest$/, 'power:panel'), done: () => lesson.has(n => n === 'power:cable') || !dead() },
      { text: 'Put coal in the generator', keys: ['right'], mark: gen, done: () => { const b = api.box(); if (b && /^power:generator/.test(b.block) && b.slots[0]) lit = true; return lit || !dead(); } },
      { text: 'Lay cable to the fuse box', keys: ['right'], more: 'From the generator to the battery, and on to the box on the wall.', mark: () => dead(), done: () => !dead() },
    ],
  });
  let lit = false;
  api.net.on('say', d => api.toast(d.text, 2500));
  api.net.on('used', d => { if (api.mode() === 'survival') api.take(d.item, 1); });
}
