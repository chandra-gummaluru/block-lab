// Meshing: turns chunks into triangles (hidden faces skipped, corner shading, sky light, biome tint), and loads/unloads chunks around the player.
import { G } from './state.js';
import './icons.js';   // load order: the module before this one runs first
import * as THREE from 'three';
import { B, BLOCKS, CHUNK, HEIGHT, LAYER, LEAFY, OPAQUE, SHAPE, SKY_PASS, chunks, getChunk, key, shapeBoxes } from './engine.js';
import { R, S, px, tileUV } from './textures.js';
import { lights, scene, solidMat, waterMat } from './render.js';
import { player } from './player.js';
   // chunks
export function setRenderDist(n        ) { G.RENDER_DIST = n; }
// Each face: normal n, corner origin o, and edge vectors u, v (u x v = n, so triangles face outward).
export const FACES = [
  { n: [1, 0, 0], o: [1, 0, 1], u: [0, 0, -1], v: [0, 1, 0], c: [0.9, 0.86, 0.82] },
  { n: [-1, 0, 0], o: [0, 0, 0], u: [0, 0, 1], v: [0, 1, 0], c: [0.8, 0.8, 0.88] },
  { n: [0, 1, 0], o: [0, 1, 1], u: [1, 0, 0], v: [0, 0, -1], c: [1.03, 1.0, 0.92] },
  { n: [0, -1, 0], o: [0, 0, 0], u: [1, 0, 0], v: [0, 0, 1], c: [0.55, 0.57, 0.7] },
  { n: [0, 0, 1], o: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0], c: [0.76, 0.76, 0.86] },
  { n: [0, 0, -1], o: [1, 0, 0], u: [-1, 0, 0], v: [0, 1, 0], c: [0.88, 0.85, 0.82] },
];
export const CROSS_QUADS = [[[0.15, 0.15], [0.85, 0.85]], [[0.85, 0.85], [0.15, 0.15]], [[0.85, 0.15], [0.15, 0.85]], [[0.15, 0.85], [0.85, 0.15]]];
export const CU = [0, 1, 1, 0], CV = [0, 0, 1, 1];
export const AO = [0.56, 0.7, 0.85, 1.0];
export const TINT_OFS = { grass: 0, foliage: 3, water: 6 };

export const neighborsReady = ch => { for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) { const n = getChunk(ch.cx + dx, ch.cz + dz); if (!n || !n.generated) return false; } return true; };

export function buildMesh(ch) {
  const nb = [];
  for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) nb.push(getChunk(ch.cx + dx, ch.cz + dz));
  const get = (x, y, z) => {
    if (y < 0) return B.bedrock; if (y >= HEIGHT) return 0;
    let ox = 1, oz = 1;
    if (x < 0) { ox = 0; x += 16; } else if (x > 15) { ox = 2; x -= 16; }
    if (z < 0) { oz = 0; z += 16; } else if (z > 15) { oz = 2; z -= 16; }
    const c = nb[oz * 3 + ox];
    return c ? c.data[x + z * CHUNK + y * LAYER] : 0;
  };
  // a leaf block on the surface of a canopy: something see-through other than leaves (air, mostly) touches it
  const canopyEdge = (x, y, z) => { for (const F of FACES) { const id = get(x + F.n[0], y + F.n[1], z + F.n[2]); if (!OPAQUE[id] && !LEAFY[id]) return true; } return false; };
  const getM = (x, y, z) => {
    let ox = 1, oz = 1;
    if (x < 0) { ox = 0; x += 16; } else if (x > 15) { ox = 2; x -= 16; }
    if (z < 0) { oz = 0; z += 16; } else if (z > 15) { oz = 2; z -= 16; }
    const c = nb[oz * 3 + ox];
    return c ? c.meta[x + z * CHUNK + y * LAYER] : 0;
  };
  // water surface height from its level (source/falling = full, flowing = lower the further it spreads)
  const waterH = (x, y, z) => { if (get(x, y + 1, z) === B.water) return 1; const m = getM(x, y, z); return (m === 0 || m === 8) ? 0.88 : Math.max(0.12, 0.88 - m * 0.11); };
  const S = { pos: [], uv: [], col: [], sw: [], sk: [], idx: [] }, W = { pos: [], uv: [], col: [], sw: [], sk: [], idx: [] };
  const data = ch.data, maxY = Math.min(HEIGHT - 1, ch.maxY + 1), tint = ch.tint;
  const ao = [0, 0, 0, 0], vsk = [1, 1, 1, 1];
  // Sky light: how much open sky each cell sees. Light falls straight down each column (stone stops it, leaves
  // and water let some through), then is softened sideways so shade under trees and overhangs has soft edges.
  const M = 3, SW = CHUNK + 2 * M, SH = HEIGHT, sky0 = new Float32Array(SW * SW * SH), sky1 = new Float32Array(SW * SW * SH);
  const sidx = (x, y, z) => ((z + M) * SW + (x + M)) * SH + y;
  for (let z = -M; z < CHUNK + M; z++) for (let x = -M; x < CHUNK + M; x++) {
    let t = 1; const b = ((z + M) * SW + (x + M)) * SH;
    for (let y = SH - 1; y >= 0; y--) {
      sky0[b + y] = t;
      const id = get(x, y, z);
      if (id) t = OPAQUE[id] ? 0 : t * SKY_PASS[id];
    }
  }
  const K = [0.25, 0.6, 1, 0.6, 0.25];
  const blur = (src, dst, dx, dz) => {   // one direction of a 5-wide blur, skipping cells inside solid blocks
    for (let z = -M + 2 * dz; z < CHUNK + M - 2 * dz; z++) for (let x = -M + 2 * dx; x < CHUNK + M - 2 * dx; x++) for (let y = 0; y < SH; y++) {
      const i = sidx(x, y, z); let s = 0, w = 0;
      for (let k = -2; k <= 2; k++) { const j = sidx(x + k * dx, y, z + k * dz), id = get(x + k * dx, y, z + k * dz); if (OPAQUE[id]) continue; s += src[j] * K[k + 2]; w += K[k + 2]; }
      dst[i] = w ? s / w : src[i];
    }
  };
  sky1.set(sky0); blur(sky0, sky1, 1, 0); const sky2 = new Float32Array(sky1); blur(sky1, sky2, 0, 1);
  const skyAt = (x, y, z) => { if (y >= SH) return 1; if (y < 0) return 0; const i = sidx(x, y, z); return Math.max(sky0[i], sky2[i] * 0.9); };
  const push = (out, x, y, z, u, v, b, tr, tg, tb, sw = 0, sk = 1) => { out.pos.push(x, y, z); out.uv.push(u, v); out.col.push(b * tr, b * tg, b * tb); out.sw.push(sw); out.sk.push(sk); };
  for (let y = 0; y <= maxY; y++) for (let z = 0; z < CHUNK; z++) for (let x = 0; x < CHUNK; x++) {
    const id = data[x + z * CHUNK + y * LAYER]; if (!id) continue;
    const def = BLOCKS[id], out = def.liquid ? W : S, col9 = (x + z * CHUNK) * 9;
    if (def.flat) {   // a flat pad lying just above the block below (lily pads)
      const [u0, v0, u1, v1] = tileUV(def.tiles[0]), sk = skyAt(x, y, z), h = 0.03, r = (x * 7 + z * 13) & 3;
      const c = [[0, 0], [1, 0], [1, 1], [0, 1]], uvs = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
      const base = out.pos.length / 3;
      for (let i = 0; i < 4; i++) { const [a, b] = c[i], [u, v] = uvs[(i + r) & 3]; push(out, x + a, y + h, z + b, u, v, 1, 1, 1, 1, 0.3, sk); }
      out.idx.push(base, base + 2, base + 1, base, base + 3, base + 2, base, base + 1, base + 2, base, base + 2, base + 3);
      continue;
    }
    if (def.cross) {
      const [u0, v0, u1, v1] = tileUV(def.tiles[0]);
      const to = def.tint[0] ? col9 + TINT_OFS[def.tint[0]] : -1;
      const tr = to < 0 ? 1 : tint[to], tg = to < 0 ? 1 : tint[to + 1], tb = to < 0 ? 1 : tint[to + 2];
      const sk = skyAt(x, y, z), skTop = skyAt(x, y + 1, z) * 0.5 + sk * 0.5;
      for (const [a, b] of CROSS_QUADS) {
        const base = out.pos.length / 3;
        push(out, x + a[0], y, z + a[1], u0, v0, 0.8, tr, tg, tb, 0, sk);
        push(out, x + b[0], y, z + b[1], u1, v0, 0.8, tr, tg, tb, 0, sk);
        push(out, x + b[0], y + 1, z + b[1], u1, v1, 1.0, tr, tg, tb, 1, skTop);
        push(out, x + a[0], y + 1, z + a[1], u0, v1, 1.0, tr, tg, tb, 1, skTop);
        out.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
      }
      continue;
    }
    if (SHAPE[id]) {   // slabs, stairs, walls, panes, carpets: each box's faces, with the texture cut to fit
      const boxes = shapeBoxes(id, getM(x, y, z), x, y, z, get), lo = [0, 0, 0], hi = [0, 0, 0];
      for (const bx of boxes) {
        lo[0] = bx[0]; lo[1] = bx[1]; lo[2] = bx[2]; hi[0] = bx[3]; hi[1] = bx[4]; hi[2] = bx[5];
        for (let f = 0; f < 6; f++) {
          const F = FACES[f], n = F.n, ax = n[0] ? 0 : n[1] ? 1 : 2, pos = n[ax] > 0;
          const onEdge = pos ? hi[ax] === 1 : lo[ax] === 0;
          let fs;
          if (onEdge) {
            const nid = get(x + n[0], y + n[1], z + n[2]);
            if (OPAQUE[nid] || (nid === id && SHAPE[id] === 1 && getM(x + n[0], y + n[1], z + n[2]) === 2)) continue;
            fs = skyAt(x + n[0], y + n[1], z + n[2]);
          } else fs = skyAt(x, y, z);
          const [u0, v0, u1, v1] = tileUV(def.tiles[f]), fc = F.c;
          const ua = F.u[0] ? 0 : F.u[1] ? 1 : 2, us = F.u[ua], va = F.v[0] ? 0 : F.v[1] ? 1 : 2, vs = F.v[va];
          const base = out.pos.length / 3;
          for (let i = 0; i < 4; i++) {
            const c = [0, 0, 0];
            for (let k = 0; k < 3; k++) { const unit = F.o[k] + F.u[k] * CU[i] + F.v[k] * CV[i]; c[k] = unit ? hi[k] : lo[k]; }
            const fu = us > 0 ? c[ua] : 1 - c[ua], fv = vs > 0 ? c[va] : 1 - c[va];
            push(out, x + c[0], y + c[1], z + c[2], u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv, AO[3] * (onEdge ? 1 : 0.92), fc[0], fc[1], fc[2], 0, fs);
          }
          out.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
        }
      }
      continue;
    }
    for (let f = 0; f < 6; f++) {
      const F = FACES[f], n = F.n;
      const nid = get(x + n[0], y + n[1], z + n[2]);
      if (nid) {
        if (OPAQUE[nid]) continue;
        if (nid === id && def.liquid) { if (n[1] !== 0 || waterH(x + n[0], y, z + n[2]) >= waterH(x, y, z)) continue; }
        else if (nid === id && def.transparent && !LEAFY[id]) continue;   // glass hides its inner faces
        // leaves have gaps, so a face between two leaf blocks shows, but only one layer in: when the neighbour is on the
        // canopy's surface you can see this face through its gaps; deeper inside a tree nothing can, so it is skipped
        else if (LEAFY[id] && LEAFY[nid] && !canopyEdge(x + n[0], y + n[1], z + n[2])) continue;
        else if (def.liquid && !BLOCKS[nid].transparent) continue;
      }
      const tid = def.tiles[f];
      const [u0, v0, u1, v1] = tileUV(tid), fc = F.c;
      const px = x + n[0], py = y + n[1], pz = z + n[2];
      const fs = skyAt(px, py, pz);
      for (let i = 0; i < 4; i++) {
        if (def.liquid) { ao[i] = 3; vsk[i] = fs; continue; }
        const du = CU[i] ? 1 : -1, dv = CV[i] ? 1 : -1;
        const ax = px + F.u[0] * du, ay = py + F.u[1] * du, az = pz + F.u[2] * du;
        const bx = px + F.v[0] * dv, by = py + F.v[1] * dv, bz = pz + F.v[2] * dv;
        const cx2 = ax + F.v[0] * dv, cy2 = ay + F.v[1] * dv, cz2 = az + F.v[2] * dv;
        const s1 = OPAQUE[get(ax, ay, az)], s2 = OPAQUE[get(bx, by, bz)], cc = OPAQUE[get(cx2, cy2, cz2)];
        ao[i] = (s1 && s2) ? 0 : 3 - (s1 + s2 + cc);
        let s = fs, n2 = 1;   // average the sky of the open cells around this corner
        if (!s1) { s += skyAt(ax, ay, az); n2++; } if (!s2) { s += skyAt(bx, by, bz); n2++; } if (!cc && !(s1 && s2)) { s += skyAt(cx2, cy2, cz2); n2++; }
        vsk[i] = s / n2;
      }
      const to = def.tint[f] ? col9 + TINT_OFS[def.tint[f]] : -1;
      const tr = to < 0 ? 1 : tint[to], tg = to < 0 ? 1 : tint[to + 1], tb = to < 0 ? 1 : tint[to + 2];
      const base = out.pos.length / 3;
      const wh = def.liquid ? waterH(x, y, z) : 1, leafSway = LEAFY[id] ? 0.35 : 0;
      for (let i = 0; i < 4; i++) {
        const vx = F.o[0] + F.u[0] * CU[i] + F.v[0] * CV[i];
        let vy = F.o[1] + F.u[1] * CU[i] + F.v[1] * CV[i];
        const vz = F.o[2] + F.u[2] * CU[i] + F.v[2] * CV[i];
        let sw = leafSway;
        if (wh < 1 && vy === 1) { vy = wh; sw = 1; }
        push(out, x + vx, y + vy, z + vz, CU[i] ? u1 : u0, CV[i] ? v1 : v0, AO[ao[i]], tr * fc[0], tg * fc[1], tb * fc[2], sw, vsk[i]);
      }
      if (ao[0] + ao[2] < ao[1] + ao[3]) out.idx.push(base + 1, base + 2, base + 3, base + 1, base + 3, base);
      else out.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }
  }
  for (const k of ['mesh', 'water']) if (ch[k]) { scene.remove(ch[k]); ch[k].geometry.dispose(); ch[k] = null; }
  const make = (o, mat) => {
    if (!o.idx.length) return null;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(o.pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(o.uv, 2));
    g.setAttribute('color', new THREE.Float32BufferAttribute(o.col, 3));
    g.setAttribute('sway', new THREE.Float32BufferAttribute(o.sw, 1));
    g.setAttribute('sky', new THREE.Float32BufferAttribute(o.sk, 1));
    g.setIndex(o.idx); g.computeBoundingSphere();
    const m = new THREE.Mesh(g, mat); m.position.set(ch.cx * CHUNK, 0, ch.cz * CHUNK); m.matrixAutoUpdate = false; m.updateMatrix();
    scene.add(m); return m;
  };
  ch.mesh = make(S, solidMat); ch.water = make(W, waterMat);
  ch.dirty = false;
}
export function disposeChunk(ch) {
  for (const [k, l] of lights) if (Math.floor(l[0]) >> 4 === ch.cx && Math.floor(l[2]) >> 4 === ch.cz) lights.delete(k); for (const k of ['mesh', 'water']) if (ch[k]) { scene.remove(ch[k]); ch[k].geometry.dispose(); } chunks.delete(key(ch.cx, ch.cz)); }

export const dirtyQueue = new Set     ();
export function flushDirty() { for (const ch of dirtyQueue) { if (chunks.get(key(ch.cx, ch.cz)) === ch && neighborsReady(ch)) buildMesh(ch); } dirtyQueue.clear(); }

// Filled in by net.js (which loads later): asking the server for chunks, and telling it when we drop one.
export const chunkHooks = { want: (_list, _preview) => {}, dropped: (_cx, _cz) => {} };
export let spiral = [];
export function buildSpiral() {
  spiral = []; const R = G.RENDER_DIST + 1;
  for (let dz = -R; dz <= R; dz++) for (let dx = -R; dx <= R; dx++) { const d2 = dx * dx + dz * dz; if (d2 <= R * R + 1) spiral.push([dx, dz, d2]); }
  spiral.sort((a, b) => a[2] - b[2]);
}
export let unloadTick = 0;
export function updateChunks() {
  const pcx = Math.floor(player.pos.x / CHUNK), pcz = Math.floor(player.pos.z / CHUNK);
  const t0 = performance.now(), mr = G.RENDER_DIST * G.RENDER_DIST + 1;
  // ask the server for the chunks we don't have yet, nearest first (it sends them as it makes them)
  const missing = [];
  for (const [dx, dz] of spiral) if (!getChunk(pcx + dx, pcz + dz)) missing.push([pcx + dx, pcz + dz]);
  chunkHooks.want(missing, G.state === 'title');
  for (const [dx, dz, d2] of spiral) {
    if (d2 > mr) continue;
    const ch = getChunk(pcx + dx, pcz + dz);
    if (ch && ch.dirty && neighborsReady(ch)) { buildMesh(ch); if (performance.now() - t0 > 6) break; }   // at most ~6 ms a frame, so walking stays smooth
  }
  if (++unloadTick % 60 === 0) {
    const lim = G.RENDER_DIST + 3;
    for (const ch of [...chunks.values()]) if (Math.abs(ch.cx - pcx) > lim || Math.abs(ch.cz - pcz) > lim) { disposeChunk(ch); chunks.delete(key(ch.cx, ch.cz)); chunkHooks.dropped(ch.cx, ch.cz); }
  }
}

