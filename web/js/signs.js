// What's written on signs, name plates and other blocks that take a name (sign: true, 'plate' or 'label'). The words are kept by the server with the world; here each sign near you gets a small picture of them on its board.
import * as THREE from 'three';
import { BLOCKS, MODEL, getBlock, getMeta, hooks } from './engine.js';
import { scene } from './render.js';
import { player } from './player.js';
import { ask } from './mods.js';
import { send } from './net.js';

const words = new Map(), shown = new Map(), FAR = 40;      // 'x,y,z' -> text; and -> the mesh that shows it
// where the words go: how wide and high (in 16ths), how high their middle is, and how far out from the back of the block
const KINDS = { true: { w: 14, h: 9, up: 8, out: 1 }, plate: { w: 14, h: 4, up: 3, out: 1 }, label: { w: 14, h: 4, up: 13, out: 16 } };
let font = null;
/** The words as large as they fit, in the middle: on the lines they were written on if that's large enough to read, and otherwise wrapped. */
function picture(text, { w, h }) {
  const W = w * 16, H = h * 16;
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'), rows = text.split('\n');
  const wide = l => g.measureText(l).width > W, at = n => { g.font = `${n}px VT323, monospace`; return n; };
  let lines = rows, size = (H < 80 ? [80, 64, 48, 40, 32] : [64, 56, 48, 40, 32]).find(n => at(n) && !rows.some(wide) && rows.length * n * (H < 80 ? 0.7 : 0.86) <= H);
  if (!size) for (size of [48, 40, 32, 26, 20]) {
    at(size); lines = [];
    for (const row of rows) { let line = ''; for (const w of row.split(' ')) { const next = line ? `${line} ${w}` : w; if (line && wide(next)) { lines.push(line); line = w; } else line = next; } lines.push(line); }
    if (!lines.some(wide) && lines.length * size * 0.86 <= H) break;
  }
  at(size);
  g.fillStyle = '#2e1c0c'; g.textAlign = 'center'; g.textBaseline = 'middle';
  lines.forEach((l, i) => g.fillText(l, W / 2, H / 2 + (i - (lines.length - 1) / 2) * size * 0.86));
  const t = new THREE.CanvasTexture(c); t.magFilter = THREE.NearestFilter; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
const boards = Object.fromEntries(Object.entries(KINDS).map(([k, { w, h }]) => [k, new THREE.PlaneGeometry(w / 16, h / 16)]));
function hide(k) { const m = shown.get(k); if (m) { scene.remove(m); m.material.map.dispose(); m.material.dispose(); shown.delete(k); } }
function show(k, x, y, z, meta) {
  const def = BLOCKS[getBlock(x, y, z)], kind = KINDS[def.sign], stands = kind === KINDS.true && meta & 8;
  const m = new THREE.Mesh(boards[def.sign], new THREE.MeshBasicMaterial({ map: picture(words.get(k), kind), transparent: true, alphaTest: 0.35, polygonOffset: true, polygonOffsetFactor: -1 }));
  const f = meta & 3, up = (stands ? 11 : kind.up) / 16, out = (stands ? 9 : kind.out) / 16 + 0.004 - 0.5, a = -f * Math.PI / 2;      // its back is toward -z, turned f quarter turns
  m.rotation.y = a; m.position.set(x + 0.5 + Math.sin(a) * out, y + up, z + 0.5 + Math.cos(a) * out); m.userData.meta = meta; scene.add(m); shown.set(k, m);
}
export function setSigns(all) { for (const k of [...shown.keys()]) hide(k); words.clear(); for (const [k, t] of Object.entries(all || {})) words.set(k, t); }
export function setSign([x, y, z], text) { const k = `${x},${y},${z}`; hide(k); if (text) words.set(k, text); else words.delete(k); }
/** A block changed: the words on a sign that's gone go too. */
export const signChanged = (x, y, z) => { if (words.size) { const k = `${x},${y},${z}`; if (words.has(k) && !BLOCKS[getBlock(x, y, z)].sign) { hide(k); words.delete(k); } } };
/** Every few frames: show the ones that are near. */
export function updateSigns() {
  if (!words.size) return;
  if (!font) { font = document.fonts?.load('32px VT323').catch(() => {}) || Promise.resolve(); font.then(() => { font.ready = true; }); }
  if (!font.ready) return;
  for (const k of words.keys()) {
    const [x, y, z] = k.split(',').map(Number), near = Math.abs(x - player.pos.x) < FAR && Math.abs(z - player.pos.z) < FAR && BLOCKS[getBlock(x, y, z)]?.sign, m = shown.get(k), meta = near ? getMeta(x, y, z) : 0;
    if (m && (!near || m.userData.meta !== meta)) hide(k);
    if (near && !shown.has(k)) show(k, x, y, z, meta);
  }
}
hooks.editSign = async (x, y, z) => {
  const got = await ask('sign', { title: BLOCKS[getBlock(x, y, z)].display.replace(/ \(.*/, ''), fields: [{ name: 'text', label: '', ...(BLOCKS[getBlock(x, y, z)].sign === true ? { type: 'area', rows: 4, max: 120 } : { max: 24 }), value: words.get(`${x},${y},${z}`) || '' }] });
  if (got) send({ t: 'sign', at: [x, y, z], text: got.values.text });
};
