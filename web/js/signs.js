// What's written on signs, name plates and other blocks that take a name (sign: true, 'plate' or 'label'). The words
// are kept by the server with the world; here each sign near you gets a small picture of them on its board.
import * as THREE from 'three';
import { BLOCKS, conduits, getBlock, getMeta, hooks, plateAxes } from './engine.js';
import { hungUp, scene } from './render.js';
import { skyOf } from './boxes.js';
import { player } from './player.js';
import { ask } from './mods.js';
import { send } from './net.js';

const words = new Map();
const shown = new Map();
const FAR = 40; // 'x,y,z' -> text; and -> the mesh that shows it

// where the words go: how wide and high (in 16ths), how high their middle is, and how far out from the back of the
// block
const KINDS = {
  cover: { w: 12, h: 4 },
  true: { w: 14, h: 9, up: 8, out: 1 },
  plate: { w: 14, h: 4, up: 3, out: 1 },
  label: { w: 14, h: 4, up: 13, out: 16 },
  meter: { w: 10, h: 6, up: 8, out: 3, ink: '#ffc94a' },
};

let font = null;

/** The words as large as they fit, in the middle: on the lines they were written on if that's large enough to read, and otherwise wrapped. */
function picture(text, { w, h, ink = '#2e1c0c' }) {
  const W = w * 16;
  const H = h * 16;
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d');
  const rows = text.split('\n');
  const wide = l => g.measureText(l).width > W;
  const at = n => {
    g.font = `${n}px VT323, monospace`;
    return n;
  };
  let lines = rows;
  let size = (H < 80 ? [80, 64, 48, 40, 32] : [64, 56, 48, 40, 32]).find(
    n => at(n) && !rows.some(wide) && rows.length * n * (H < 80 ? 0.7 : 0.86) <= H,
  );
  if (!size)
    for (size of [48, 40, 32, 26, 20]) {
      at(size);
      lines = [];
      for (const row of rows) {
        let line = '';
        for (const w of row.split(' ')) {
          const next = line ? `${line} ${w}` : w;
          if (line && wide(next)) {
            lines.push(line);
            line = w;
          } else line = next;
        }
        lines.push(line);
      }
      if (!lines.some(wide) && lines.length * size * 0.86 <= H) break;
    }
  at(size);
  g.fillStyle = ink;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  lines.forEach((l, i) => g.fillText(l, W / 2, H / 2 + (i - (lines.length - 1) / 2) * size * 0.86));
  const t = new THREE.CanvasTexture(c);
  t.magFilter = THREE.NearestFilter;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

const boards = Object.fromEntries(
  Object.entries(KINDS).map(([k, { w, h }]) => [k, new THREE.PlaneGeometry(w / 16, h / 16)]),
);

function hide(k) {
  const m = shown.get(k);
  if (m) {
    scene.remove(m);
    m.material.map.dispose();
    m.material.dispose();
    shown.delete(k);
  }
}

const lettering = map =>
  new THREE.MeshBasicMaterial({
    map,
    transparent: true,
    alphaTest: 0.35,
    polygonOffset: true,
    polygonOffsetFactor: -1,
  });

function show(k, x, y, z, meta) {
  const def = BLOCKS[getBlock(x, y, z)];
  const kind = KINDS[def.sign];
  const stands = kind === KINDS.true && meta & 8;
  const sky = skyOf(x, y, z);
  if (sky === null) return; // (what it's on isn't drawn yet)
  const mat = lettering(picture(words.get(k), kind));
  // a meter's figures light up by themselves
  const m = new THREE.Mesh(boards[def.sign], kind === KINDS.meter ? mat : hungUp(mat, sky));
  // its back is toward -z, turned f quarter turns
  const f = meta & 3;
  const up = (stands ? 11 : kind.up) / 16;
  const out = (stands ? 9 : kind.out) / 16 + 0.004 - 0.5;
  const a = (-f * Math.PI) / 2;
  m.rotation.y = a;
  m.position.set(x + 0.5 + Math.sin(a) * out, y + up, z + 0.5 + Math.cos(a) * out);
  m.userData.meta = meta;
  scene.add(m);
  shown.set(k, m);
}

export function setSigns(all) {
  for (const k of [...shown.keys()]) hide(k);
  words.clear();
  for (const [k, t] of Object.entries(all || {})) words.set(k, t);
}

export function setSign([x, y, z], text) {
  const k = `${x},${y},${z}`;
  hide(k);
  if (text) words.set(k, text);
  else words.delete(k);
}

/** A block changed: the words on a sign that's gone go too. */
export const signChanged = (x, y, z) => {
  if (words.size) {
    const k = `${x},${y},${z}`;
    if (words.has(k) && !BLOCKS[getBlock(x, y, z)].sign) {
      hide(k);
      words.delete(k);
    }
  }
};

// The names on cover plates, which belong to a side of a block: 'x,y,z/side' -> its mesh
const names = new Map();

const drop = (k, m) => {
  scene.remove(m);
  m.material.map.dispose();
  m.material.dispose();
  names.delete(k);
};

let platesAt = 0;

hooks.conduit = () => {
  platesAt = 0;
};

function updatePlates() {
  if (platesAt-- > 0 || !(conduits.size || names.size)) return;
  platesAt = 4;
  const now = new Set();
  for (const [k, c] of conduits)
    if (Math.abs(c.x - player.pos.x) < FAR && Math.abs(c.z - player.pos.z) < FAR)
      for (const [side, [name, turn]] of Object.entries(c.p)) {
        if (!name) continue;
        const id = `${k}/${side}`;
        const was = `${name}/${turn}`;
        now.add(id);
        if (names.get(id)?.userData.was === was) continue;
        if (names.has(id)) drop(id, names.get(id));
        const { n, r, u } = plateAxes(+side, turn);
        const sky = skyOf(c.x + n[0], c.y + n[1], c.z + n[2]);
        if (sky === null) continue;
        const m = new THREE.Mesh(boards.cover, hungUp(lettering(picture(name, KINDS.cover)), sky));
        const at = i => [c.x, c.y, c.z][i] + 0.5 + n[i] * (0.5 + 0.55 / 16) + (u[i] * 4.5) / 16;
        m.quaternion.setFromRotationMatrix(
          new THREE.Matrix4().makeBasis(new THREE.Vector3(...r), new THREE.Vector3(...u), new THREE.Vector3(...n)),
        );
        m.position.set(at(0), at(1), at(2));
        m.userData.was = was;
        scene.add(m);
        names.set(id, m);
      }
  for (const [k, m] of names) if (!now.has(k)) drop(k, m);
}

hooks.editPlate = async (at, side) => {
  const got = await ask('sign', {
    title: 'Cover plate',
    fields: [{ name: 'text', label: '', max: 24, value: conduits.get(at.join())?.p[side]?.[0] || '' }],
  });
  if (got) send({ t: 'fit', at, side, op: 'name', name: got.values.text });
};

/** Every few frames: show the ones that are near. */
export function updateSigns() {
  if (!words.size && !conduits.size && !names.size) return;
  if (!font) {
    font = document.fonts?.load('32px VT323').catch(() => {}) || Promise.resolve();
    font.then(() => {
      font.ready = true;
    });
  }
  if (!font.ready) return;
  updatePlates();
  for (const k of words.keys()) {
    const [x, y, z] = k.split(',').map(Number);
    const near =
      Math.abs(x - player.pos.x) < FAR && Math.abs(z - player.pos.z) < FAR && BLOCKS[getBlock(x, y, z)]?.sign;
    const m = shown.get(k);
    const meta = near ? getMeta(x, y, z) : 0;
    if (m && (!near || m.userData.meta !== meta)) hide(k);
    if (near && !shown.has(k)) show(k, x, y, z, meta);
  }
}

hooks.editSign = async (x, y, z) => {
  const got = await ask('sign', {
    title: BLOCKS[getBlock(x, y, z)].display.replace(/ \(.*/, ''),
    fields: [
      {
        name: 'text',
        label: '',
        ...(BLOCKS[getBlock(x, y, z)].sign === true ? { type: 'area', rows: 4, max: 120 } : { max: 24 }),
        value: words.get(`${x},${y},${z}`) || '',
      },
    ],
  });
  if (got) send({ t: 'sign', at: [x, y, z], text: got.values.text });
};
