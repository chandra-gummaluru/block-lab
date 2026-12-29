// Your own hand, at the bottom right of the screen, with what you're holding in it: a block, a tool, a torch that burns. It swings as you work and sways as
// you walk. Other players hold what they hold too (inTheirHand, used by net.js).
import { G } from './state.js';
import './effects.js';   // load order: the module before this one runs first
import * as THREE from 'three';
import { ITEMS, SOLID, getBlock, topAt } from './engine.js';
import { SKY_MIN, camera, dayU, lightAt, renderer, scene, shaderTime, solidMat } from './render.js';
import { EYE, player } from './player.js';
import { dropLook, mouse } from './interaction.js';

const own = new THREE.Scene(), root = new THREE.Group(), arm = new THREE.Group(), grip = new THREE.Group(); own.fog = scene.fog; own.add(root); root.matrixAutoUpdate = false; root.add(arm, grip);
const box = (w, h, d, color, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color })); m.position.set(x, y, z); m.base = new THREE.Color(color); return m; };
// a box whose sides are a little darker than its top, like the rest of the game
function shaded(...a) {
  const m = box(...a), n = m.geometry.attributes.position.count, c = new Float32Array(n * 3), f = [0.86, 0.8, 1, 0.55, 0.78, 0.84];
  for (let i = 0; i < n; i++) c.fill(f[i >> 2], i * 3, i * 3 + 3); m.geometry.setAttribute('color', new THREE.BufferAttribute(c, 3)); m.material.vertexColors = true; return m;
}
arm.add(shaded(0.2, 0.2, 0.62, 0xe9edf0, 0, 0, 0.36), shaded(0.215, 0.215, 0.05, 0xc9d0d7, 0, 0, 0.06), shaded(0.17, 0.17, 0.16, 0xf1d6b8, 0, 0, -0.04));

/** A torch: a stick with pitch on its end, and a flame that's there while it burns. */
export function torchModel() {
  const g = new THREE.Group(), stick = shaded(0.055, 0.52, 0.055, 0x8a6238), head = shaded(0.074, 0.09, 0.074, 0x3a2a1c, 0, 0.27, 0);
  const flame = new THREE.Group(), parts = [[0.085, 0.09, 0xff8a24], [0.062, 0.12, 0xffb032], [0.036, 0.1, 0xffe28a], [0.018, 0.07, 0xfff6cc]].map(([w, h, c], i) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshBasicMaterial({ color: c, fog: false })); m.position.y = 0.35 + i * 0.055; m.home = m.position.y; flame.add(m); return m; });
  const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: halo(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false })); glow.position.y = 0.4; flame.add(glow);
  g.add(stick, head, flame);
  g.lit = f => { flame.visible = f > 0; if (!f) return; const t = shaderTime.value; parts.forEach((m, i) => { const k = 1 + 0.16 * Math.sin(t * (11 + i * 4) + i) * Math.sin(t * (7 + i)); m.scale.set(f * (2 - k), f * k, f * (2 - k)); m.position.y = m.home * (0.8 + 0.2 * f); m.rotation.y = t * (1 + i * .7); }); glow.scale.setScalar((0.75 + 0.07 * Math.sin(t * 9)) * f); };
  return g;
}
let haloTex = null;
function halo() {
  if (haloTex) return haloTex; const c = document.createElement('canvas'); c.width = c.height = 16; const g = c.getContext('2d');
  for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) { const d = Math.hypot(x - 7.5, y - 7.5) / 8, a = Math.max(0, 1 - d); g.fillStyle = `rgba(255,170,70,${(Math.round(a * a * 6) / 6 * 0.5).toFixed(3)})`; g.fillRect(x, y, 1, 1); }
  haloTex = new THREE.CanvasTexture(c); haloTex.magFilter = haloTex.minFilter = THREE.NearestFilter; haloTex.colorSpace = THREE.SRGBColorSpace; return haloTex;
}
/** What an item looks like in a hand, about the point it's held at. */
function model(item) {
  if (item === 'torch') return torchModel(); if (!ITEMS[item]) return new THREE.Group();
  const look = dropLook(item), g = new THREE.Group(), m = new THREE.Mesh(look.geo, look.flat ? look.mat.clone() : solidMat); g.add(m); g.flat = look.flat;
  if (look.flat) { if (!look.mat.map?.image) (look.ready ||= []).push(() => { m.material.map = look.mat.map; m.material.needsUpdate = true; }); const k = ITEMS[item].tool ? 0.62 : 0.4; m.scale.setScalar(k); m.position.set(0, ITEMS[item].tool ? 0.2 : 0.14, 0); }
  else { look.geo.computeBoundingBox(); const b = look.geo.boundingBox; m.scale.setScalar(0.29); m.position.set(0.02, 0.05 - (b.max.y - 0.5) * 0.29 * 0.9, 0); }      // something low is held higher, so that it shows
  m.frustumCulled = false; return g;
}

const shown = { item: undefined, model: null, up: 0, swing: 1, bob: 0, sky: 1, light: 1, wait: 0 };
/** How much of the sky gets to where you are, roughly: the columns round you that are open above your head. */
function skyHere() {
  const x = Math.floor(player.pos.x), z = Math.floor(player.pos.z), y = Math.floor(player.pos.y + EYE); let open = 0;
  for (let a = -2; a <= 2; a++) for (let c = -2; c <= 2; c++) if (topAt(x + a * 2, z + c * 2) <= y && !SOLID[getBlock(x + a * 2, y, z + c * 2)]) open += a || c ? 1 : 6;
  return Math.min(1, open / 14);
}
/** Every frame, after the world is drawn (loop.js). */
export function drawHand(dt) {
  if (G.state === 'title' || G.control || G.noHand) return;
  const s = shown, item = G.inv[G.selected]?.item ?? null, busy = G.state === 'playing' && (mouse.left || mouse.right && item);
  if (item !== s.item) { s.up += dt * 7; if (s.up >= 1 || s.item === undefined) { if (s.model) { grip.remove(s.model); } s.model = item ? model(item) : null; if (s.model) grip.add(s.model); s.item = item; s.up = 1; s.sent = -1; } }
  else s.up = Math.max(0, s.up - dt * 6);
  if (busy && s.swing >= 1) s.swing = 0; s.swing = Math.min(1, s.swing + dt * 3.6);
  const speed = Math.hypot(player.vel.x, player.vel.z); if (player.onGround && G.state === 'playing') s.bob += dt * speed * 1.7;
  const walk = Math.min(1, speed / 4.3), w = Math.sin(s.swing * Math.PI), sway = Math.sin(s.bob) * 0.018 * walk, lift = Math.abs(Math.cos(s.bob)) * 0.016 * walk;
  if ((s.wait -= dt) < 0) { s.wait = 0.2; s.skyTo = skyHere(); } s.sky += (s.skyTo - s.sky) * Math.min(1, dt * 5);
  // as bright as what's round it: the sky, and the nearest light
  const p = player.pos, l = lightAt(p.x, p.y + 1, p.z), near = G.torch || (l ? Math.max(0, 1 - Math.hypot(l[0] - p.x, l[1] - p.y - 1, l[2] - p.z) / l[3]) : 0), k = s.sky * s.sky * (3 - 2 * s.sky), day = dayU.value * (SKY_MIN + (1 - SKY_MIN) * k);
  const bright = Math.min(1.1, day + near * 0.8 * (1.05 - day)); s.light = bright;
  const tint = m => { if (m.material?.isMeshBasicMaterial && m.base) m.material.color.copy(m.base).multiplyScalar(bright); };
  arm.children.forEach(tint);
  if (s.model) {
    if (s.model.lit) { s.model.lit(G.torch ? +G.torch : 0); s.model.children.forEach(tint); }
    else if (s.model.flat) s.model.children[0].material.color.setScalar(bright);
    else if (!s.model.children.length) { /* nothing to show */ }
    else { const at = Math.round(s.sky * 10) / 10; if (s.sent !== at) { s.sent = at; const g = s.model.children[0].geometry.attributes.sky; if (g) { g.array.fill(at); g.needsUpdate = true; } } }
  }
  const x = 0.46 + sway - w * 0.16, y = -0.46 - lift - s.up * 0.45 + w * 0.05, z = -0.74 - w * 0.16;
  arm.position.set(x + 0.03, y - 0.05, z + 0.08); arm.rotation.set(0.5 - w * 0.55, 0.28 + w * 0.3, 0.12);
  grip.position.set(x, y, z);
  if (s.item === 'torch') grip.rotation.set(-0.18 - w * 0.7, 0.2, -0.12 + w * 0.2);
  else if (s.model?.flat) grip.rotation.set(-0.12 - w * 1.05, -1.15 + w * 0.25, 0.22 + w * 0.1);
  else grip.rotation.set(-w * 0.8, 0.75 + w * 0.3, 0);
  camera.updateMatrixWorld(); root.matrix.copy(camera.matrixWorld); root.matrixWorldNeedsUpdate = true;
  const auto = renderer.autoClear; renderer.autoClear = false; renderer.clearDepth(); renderer.render(own, camera); renderer.autoClear = auto;
}

/** What another player holds: put into their hand, a group in front of them. lit: it's a torch that burns. */
export function inTheirHand(hand, item, lit) {
  if (hand.item !== item) { hand.item = item; hand.clear(); hand.model = null; if (item) { try { hand.model = model(item); } catch (e) { return; } const flat = hand.model.flat; hand.model.scale.setScalar(item === 'torch' ? 1 : 0.95); if (flat) hand.model.rotation.set(-0.5, -Math.PI / 2, 0); hand.add(hand.model); } }
  hand.lit = lit;
}
