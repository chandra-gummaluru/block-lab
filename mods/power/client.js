// The browser half of the electricity mod: the soldering iron, and wire laid across wire.
export default function setup(api) {
  api.onBlock(({ x, y, z, block, item, point }) => {
    const wire = /^power:wire(_on)?$/.test(block);
    const over = /^circuits:cross/.test(block);
    if (item === 'power:soldering_iron' && (wire || over)) {
      api.net.send('solder', { at: [x, y, z], point });
      return true;
    }
    if (item === 'power:wire' && wire) {
      api.net.send('across', { at: [x, y, z] });
      return true;
    }
    return false;
  });
  api.net.on('mains', on => api.powered(on)); // the lights and screens of the machines
  api.net.on('say', d => api.toast(d.text, 2500));
  api.net.on('used', d => {
    if (api.mode() === 'survival') api.take(d.item, 1);
  });
}
