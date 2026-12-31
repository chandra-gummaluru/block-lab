// Draws the pictures in the lab books out of the game's own blocks. tools/book_pictures.py runs this inside the
// game's page. Everything is on one grid of pixels, the size the book shows them at, with no smoothing.
async D => {
  const mod = n => import(`/js/${n}.js`);
  const THREE = await import('three');
  const [R, En, Me, St, Ic] = await Promise.all(['render', 'engine', 'meshing', 'state', 'icons'].map(mod));
  const INK = '#33261a';
  const SOFT = '#7a6243';
  const RED = '#a03522';
  const PAPER = '#fbf3de';
  const LINE = '#cdb27a';
  await document.fonts.load('16px VT323').catch(() => {});
  const face = new FontFace('BookVT', 'url(/vendor/fonts/vt323-latin-400-normal.woff2)');
  await face.load();
  document.fonts.add(face);

  // ----- photographs: blocks put together in mid-air, seen from a corner (2 pixels across for 1 down) or straight on
  // -----
  const X0 = 4;
  const Y0 = 84;
  const Z0 = 4;
  const N = 0;
  const E = 1;
  const S = 2;
  const W = 3;
  const canvas = document.createElement('canvas');
  const keep = En.setCause ? await mod('engine') : En;
  keep.setCause?.('net');
  const gl = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true, preserveDrawingBuffer: true });
  gl.setPixelRatio(1);
  gl.outputColorSpace = R.renderer.outputColorSpace;
  // now, not when it's these chunks' turn
  const draw = () => {
    for (const x of [-1, 0, 1]) for (const z of [-1, 0, 1]) if (En.getChunk(x, z)) Me.dirtyQueue.add(En.getChunk(x, z));
    Me.flushDirty();
  };
  /** blocks: [x, y, z, name, meta]. p: pixels for a sixteenth of a block. Returns the picture and at(x, y, z): where a point of the scene is in it. */
  // conduits: [x, y, z, open sides, { side: [name, turn] }]
  function shoot(blocks, { p = 2, view = 'corner', yaw = 45, tilt = 30, conduits = [] } = {}) {
    const put = (b, id, m) => En.setBlock(X0 + b[0], Y0 + b[1], Z0 + b[2], id, m);
    for (const b of blocks) {
      if (En.B[b[3]] === undefined) throw Error(`no block ${b[3]}`);
      put(b, En.B[b[3]], b[4] || 0);
    }
    for (const [x, y, z, ...v] of conduits) En.setConduit([X0 + x, Y0 + y, Z0 + z], v);
    draw();
    if (view === 'front') {
      yaw = 0;
      tilt = 0;
    }
    // pixels for a block
    const a = (yaw * Math.PI) / 180;
    const t = (tilt * Math.PI) / 180;
    const s = view === 'front' ? 16 * p : (16 * p) / Math.SQRT1_2;
    const dir = new THREE.Vector3(Math.sin(a) * Math.cos(t), Math.sin(t), Math.cos(a) * Math.cos(t));
    const cam = new THREE.OrthographicCamera();
    const lo = [0, 1, 2].map(k => Math.min(...blocks.map(b => b[k])));
    const hi = [0, 1, 2].map(k => Math.max(...blocks.map(b => b[k])) + 1);
    const mid = new THREE.Vector3(X0 + (lo[0] + hi[0]) / 2, Y0 + (lo[1] + hi[1]) / 2, Z0 + (lo[2] + hi[2]) / 2);
    const right = new THREE.Vector3(Math.cos(a), 0, -Math.sin(a));
    const up = new THREE.Vector3().crossVectors(dir, right);
    let w = 0;
    let h = 0;
    for (const x of [lo[0], hi[0]])
      for (const y of [lo[1], hi[1]])
        for (const z of [lo[2], hi[2]]) {
          const v = new THREE.Vector3(X0 + x, Y0 + y, Z0 + z).sub(mid);
          w = Math.max(w, Math.abs(v.dot(right)));
          h = Math.max(h, Math.abs(v.dot(up)));
        }
    const cw = 2 * (Math.ceil(w * s) + 4);
    const ch = 2 * (Math.ceil(h * s) + 4);
    Object.assign(cam, {
      left: -cw / 2 / s,
      right: cw / 2 / s,
      top: ch / 2 / s,
      bottom: -ch / 2 / s,
      near: 1,
      far: 79,
    });
    cam.updateProjectionMatrix();
    cam.position
      .copy(mid)
      .addScaledVector(dir, 40)
      .addScaledVector(right, 0.31 / s)
      .addScaledVector(up, 0.27 / s);
    cam.lookAt(cam.position.clone().sub(dir));
    cam.updateMatrixWorld();
    const hid = R.scene.children.filter(
      o =>
        o.visible &&
        // chunks further away have given what they're made of to the game's own renderer
        !(
          o.isMesh &&
          (o.material === R.solidMat || o.material === R.shadeMat || o.material === R.waterMat) &&
          Math.max(Math.abs(o.position.x), Math.abs(o.position.z)) <= 16
        ),
    );
    const fog = [R.scene.fog.near, R.scene.fog.far];
    const day = R.dayU.value;
    const amp = R.windAmp.value;
    const bg = R.scene.background;
    hid.forEach(o => {
      o.visible = false;
    });
    R.scene.fog.near = 1e5;
    R.scene.fog.far = 2e5;
    R.dayU.value = 1;
    R.lightCountU.value = 0;
    R.windAmp.value = 0;
    R.scene.background = null;
    R.shaderTime.value = 0.2;
    gl.setSize(cw, ch, false);
    const snap = c => {
      gl.setClearColor(c, 1);
      gl.render(R.scene, cam);
      const o = document.createElement('canvas');
      o.width = cw;
      o.height = ch;
      const g = o.getContext('2d', { willReadFrequently: true });
      g.drawImage(canvas, 0, 0);
      return g.getImageData(0, 0, cw, ch);
    };
    // on black and on white: the difference says how see-through each pixel is
    const k = snap(0x000000);
    const l = snap(0xffffff);
    const out = new ImageData(cw, ch);
    for (let i = 0; i < k.data.length; i += 4) {
      const al =
        255 - Math.round((l.data[i] - k.data[i] + l.data[i + 1] - k.data[i + 1] + l.data[i + 2] - k.data[i + 2]) / 3);
      for (let j = 0; j < 3; j++) out.data[i + j] = al ? Math.min(255, (k.data[i + j] * 255) / al) : 0;
      out.data[i + 3] = al;
    }
    hid.forEach(o => {
      o.visible = true;
    });
    [R.scene.fog.near, R.scene.fog.far] = fog;
    R.dayU.value = day;
    R.windAmp.value = amp;
    R.scene.background = bg;
    for (const b of blocks) put(b, 0, 0);
    draw();
    const c = document.createElement('canvas');
    c.width = cw;
    c.height = ch;
    c.getContext('2d').putImageData(out, 0, 0);
    // trim the empty edges
    let x0 = cw;
    let y0 = ch;
    let x1 = 0;
    let y1 = 0;
    for (let y = 0; y < ch; y++)
      for (let x = 0; x < cw; x++)
        if (out.data[(y * cw + x) * 4 + 3]) {
          x0 = Math.min(x0, x);
          x1 = Math.max(x1, x);
          y0 = Math.min(y0, y);
          y1 = Math.max(y1, y);
        }
    const pic = document.createElement('canvas');
    pic.width = x1 - x0 + 1;
    pic.height = y1 - y0 + 1;
    pic.getContext('2d').drawImage(c, -x0, -y0);
    pic.at = (x, y, z) => {
      const v = new THREE.Vector3(X0 + x, Y0 + y, Z0 + z).sub(mid);
      return [Math.round(cw / 2 + v.dot(right) * s) - x0, Math.round(ch / 2 - v.dot(up) * s) - y0];
    };
    return pic;
  }

  // ----- drawing -----
  function sheet(w, h) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.imageSmoothingEnabled = false;
    g.fillStyle = PAPER;
    g.fillRect(0, 0, w, h);
    const q = {
      c,
      g,
      rect: (x, y, W, H, col) => {
        g.fillStyle = col;
        g.fillRect(Math.round(x), Math.round(y), Math.round(W), Math.round(H));
      },
      width: (t, k = 1) => {
        g.font = `${16 * k}px BookVT`;
        return Math.ceil(g.measureText(t).width);
      },
      /** Words, with every pixel fully on or off. y: the top of the capitals. */
      text(t, x, y, { col = INK, align = 'left', k = 1 } = {}) {
        const W = q.width(t, k);
        const o = document.createElement('canvas');
        o.width = W + 4;
        o.height = 20 * k;
        const og = o.getContext('2d', { willReadFrequently: true });
        og.font = `16px BookVT`;
        const small = document.createElement('canvas');
        small.width = Math.ceil(og.measureText(t).width) + 4;
        small.height = 20;
        const sg = small.getContext('2d', { willReadFrequently: true });
        sg.font = '16px BookVT';
        sg.fillStyle = '#000';
        sg.fillText(t, 0, 13);
        const d = sg.getImageData(0, 0, small.width, 20);
        const [r, gg, b] = [1, 3, 5].map(i => parseInt(col.slice(i, i + 2), 16));
        for (let i = 0; i < d.data.length; i += 4) {
          const on = d.data[i + 3] > 110;
          d.data.set([r, gg, b, on ? 255 : 0], i);
        }
        sg.putImageData(d, 0, 0);
        const X = Math.round(
          align === 'left' ? x : align === 'right' ? x - (small.width - 4) * k : x - ((small.width - 4) * k) / 2,
        );
        g.drawImage(small, X, Math.round(y - 3 * k), small.width * k, 20 * k);
      },
      img: (p, x, y) => g.drawImage(p, Math.round(x), Math.round(y)),
      /** A copper wire along a row or a column, lit from above. */
      wire(x0, y0, x1, y1) {
        const [a, b] = [Math.min(x0, x1), Math.max(x0, x1)];
        const [c0, d0] = [Math.min(y0, y1), Math.max(y0, y1)];
        q.rect(a - 2, c0 - 2, b - a + 4, d0 - c0 + 4, '#8a4a22');
        q.rect(a - 2, c0 - 2, b - a + 4 - (y0 !== y1 ? 1 : 0), d0 - c0 + 3 - (y0 === y1 ? 0 : -1), '#c9743b');
        if (y0 === y1) q.rect(a - 2, c0 - 2, b - a + 4, 1, '#eda36b');
        else q.rect(a - 2, c0 - 2, 1, d0 - c0 + 4, '#eda36b');
      },
      line(x0, y0, x1, y1, col = SOFT) {
        q.rect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0) + 1, Math.abs(y1 - y0) + 1, col);
      },
      bits(x, y, n) {
        for (let i = -4; i <= 4; i++) q.rect(x - i, y + i, 2, 1, INK);
        q.text(String(n), x + 5, y - 14, { col: INK });
      },
      /** One you make yourself: a small gold plus. */
      yours(x, y) {
        q.rect(x, y, 11, 11, '#5e4310');
        q.rect(x + 1, y + 1, 9, 9, '#f0c25a');
        q.rect(x + 5, y + 3, 1, 5, '#2a1d04');
        q.rect(x + 3, y + 5, 5, 1, '#2a1d04');
      },
      leg(x, y, side, kind) {
        const [hi, md, lo] = kind === 'in' ? ['#eef2f6', '#b9c2cb', '#7d8894'] : ['#f0ab78', '#cf7d45', '#8a4a22'];
        const X = side === 'left' ? x - 10 : x;
        q.rect(X, y - 5, 10, 10, lo);
        q.rect(X, y - 5, 10, 9, md);
        q.rect(X, y - 5, 10, 2, hi);
      },
      /** A chip from above: silver legs where values go in, copper where they come out, each with its name. */
      chip(x, y, w2, h2, name, ins, outs) {
        q.rect(x - 1, y - 1, w2 + 2, h2 + 2, '#0c0e11');
        q.rect(x, y, w2, h2, '#1d2126');
        q.rect(x, y, w2, 2, '#3b434d');
        q.rect(x, y, 2, h2, '#2c323a');
        q.rect(x, y + h2 - 2, w2, 2, '#121519');
        const m = Math.round(x + w2 / 2);
        q.rect(m - 7, y - 1, 14, 5, '#0c0e11');
        q.rect(m - 5, y - 1, 10, 3, PAPER);
        for (const [list, side] of [
          [ins, 'left'],
          [outs, 'right'],
        ])
          for (const [lab, yy] of list) {
            q.leg(side === 'left' ? x : x + w2, yy, side, side === 'left' ? 'in' : 'out');
            q.text(lab, side === 'left' ? x + 7 : x + w2 - 7, yy - 5, { col: '#e8dfca', align: side });
          }
        q.text(name, m, y + 12, { col: '#f0c25a', align: 'center' });
      },
    };
    return q;
  }
  const o = n => (n.includes(':') ? n : `outpost:${n}`);
  const out = {};
  const done = (name, q) => {
    out[name] = q.c.toDataURL('image/png');
  };
  /** A device on its own. Its wire is at the front if it gives a value, and at the back if it takes one; a display is read from the back. */
  const cache = {};
  const facing = (n, input) =>
    /tank|barrel|filter/.test(n) ? N : /pump|valve/.test(n) ? S : input && n.startsWith('display') ? W : E;
  const dev = (n, m = E, p = 2) => (cache[n + m + p] ??= shoot([[0, 0, 0, o(n), m]], { p }));
  const MADE = 'You make and place the ones with a plus.';

  /** Everything around one controller. ins, outs: [device, its name (| between lines), signal, bits, one you make?]. */
  function cabling(file, name, ins, outs, { pitch = 62, chipW = 124 } = {}) {
    // the order a chip's pins are in, and the terminals
    [ins, outs] = [ins, outs].map(l => [...l].sort((a, b) => (a[2] < b[2] ? -1 : 1)));
    const n = Math.max(ins.length, outs.length);
    const any = [...ins, ...outs].some(d => d[4]);
    const Wd = 484;
    const top = 26;
    const Hh = top + n * pitch + (any ? 26 : 8);
    const q = sheet(Wd, Hh);
    const cx = Math.round((Wd - chipW) / 2);
    const rows = list => list.map((d, i) => Math.round(top + (n * pitch * (i + 0.5)) / list.length + 6));
    const yi = rows(ins);
    const yo = rows(outs);
    const cy = 8;
    const chH = n * pitch + 18;
    const words = (d, x0, x1, y) => {
      const ls = d[1].split('|');
      ls.forEach((t, i) => q.text(t, (x0 + x1) / 2, y - 9 - 12 * (ls.length - i), { align: 'center' }));
    };
    ins.forEach((d, i) => {
      const p = dev(d[0], facing(d[0]));
      const [ax, ay] = p.at(1, 0.1, 0.5);
      const x = 40 - p.at(0.5, 0, 0.5)[0];
      const y = yi[i];
      q.wire(x + ax - 2, y, cx - 10, y);
      q.img(p, x, y - ay);
      words(d, 68, cx - 22, y);
      if (d[3] > 1) q.bits(cx - 20, y, d[3]);
      if (d[4]) q.yours(4, y - 26);
    });
    outs.forEach((d, i) => {
      const p = dev(d[0], facing(d[0], true));
      const [ax, ay] = p.at(0, 0.1, 0.5);
      const x = Wd - 42 - p.at(0.5, 0, 0.5)[0];
      const y = yo[i];
      q.wire(cx + chipW + 10, y, x + ax + 8, y);
      q.img(p, x, y - ay);
      words(d, cx + chipW + (d[3] > 1 ? 30 : 14), Wd - (d[3] > 1 ? 66 : 72), y);
      if (d[3] > 1) q.bits(cx + chipW + 18, y, d[3]);
      if (d[4]) q.yours(Wd - 15, y - 26);
    });
    q.chip(
      cx,
      cy,
      chipW,
      chH,
      name,
      ins.map((d, i) => [d[2], yi[i]]),
      outs.map((d, i) => [d[2], yo[i]]),
    );
    if (any) {
      const w = q.width(MADE);
      q.yours((Wd - w) / 2 - 16, Hh - 17);
      q.text(MADE, (Wd - w) / 2, Hh - 16, { col: SOFT });
    }
    done(file, q);
  }
  /** The controller by itself. ins, outs: [signal, bits]. */
  function controller(file, name, ins, outs, chipW = 170) {
    const pitch = 26;
    const n = Math.max(ins.length, outs.length);
    const Wd = chipW + 120;
    const Hh = n * pitch + 52;
    const q = sheet(Wd, Hh);
    const cx = 60;
    const rows = l => l.map((_, i) => Math.round(38 + (n * pitch * (i + 0.5)) / l.length));
    const yi = rows(ins);
    const yo = rows(outs);
    ins.forEach(([, b], i) => {
      q.wire(16, yi[i], cx - 10, yi[i]);
      if (b > 1) q.bits(26, yi[i], b);
    });
    outs.forEach(([, b], i) => {
      q.wire(cx + chipW + 10, yo[i], Wd - 16, yo[i]);
      if (b > 1) q.bits(cx + chipW + 22, yo[i], b);
    });
    q.chip(
      cx,
      10,
      chipW,
      Hh - 20,
      name,
      ins.map((d, i) => [d[0], yi[i]]),
      outs.map((d, i) => [d[0], yo[i]]),
    );
    done(file, q);
  }

  // ===================== the pictures =====================
  const chip3d = n => o(`circuits:${n}`);

  // ----- Lab 1 -----
  {
    // what each part costs, straight from the Fabricator's own list
    const list = D.parts;
    const rowsN = Math.ceil(list.length / 2);
    const pitch = 40;
    const colW = 238;
    const q = sheet(484, rowsN * pitch + 32);
    const mats = [...new Set(list.flatMap(p => Object.keys(p.cost)))];
    const art = {};
    for (const m of mats) {
      const im = new Image();
      im.src = Ic.icon(D.items[m]);
      await im.decode();
      const c = document.createElement('canvas');
      c.width = c.height = 16;
      const g = c.getContext('2d');
      g.imageSmoothingEnabled = false;
      g.drawImage(im, 0, 0, 16, 16);
      art[m] = c;
    }
    // an item that isn't a block
    const picture = async n => {
      const im = new Image();
      im.src = Ic.icon(n);
      await im.decode();
      const c = document.createElement('canvas');
      c.width = c.height = 32;
      const g = c.getContext('2d');
      g.imageSmoothingEnabled = false;
      g.drawImage(im, 0, 0, 32, 32);
      return c;
    };
    for (const [i, it] of list.entries()) {
      const x = 8 + ((i / rowsN) | 0) * colW;
      const y = 4 + (i % rowsN) * pitch;
      const row = it.block === 'circuits:splitter' || it.block === 'circuits:combiner';
      const p =
        En.B[it.block] === undefined
          ? await picture(it.block)
          : it.block === 'power:wire'
            ? shoot(
                [
                  [-1, 0, 0, it.block, 66],
                  [0, 0, 0, it.block, 66],
                ],
                { p: 1.4 },
              )
            : it.block === 'power:cable'
              ? shoot(
                  [
                    [-1, 0, 0, it.block],
                    [0, 0, 0, it.block],
                  ],
                  { p: 1.4 },
                )
              : En.B[it.block + '_b'] !== undefined
                ? shoot(
                    [
                      [0, 0, 0, it.block, E],
                      [0, 0, 1, it.block + '_b', E],
                    ],
                    { p: 1.3 },
                  )
                : it.block === 'outpost:pipe'
                  ? shoot(
                      [
                        [-1, 0, 0, o('pipe_wet'), 19],
                        [0, 0, 0, o('pipe_wet'), 19],
                      ],
                      { p: 1.4 },
                    )
                  : row
                    ? shoot(
                        [
                          [0, 0, 0, it.block, S],
                          [-1, 0, 0, `${it.block}_bit0`, S],
                        ],
                        { p: 1.1 },
                      )
                    : shoot([[0, 0, 0, it.block, it.block.includes('display') ? W : E]], { p: p2(it.block) });
      q.img(p, x + 30 - p.width / 2, y + 20 - p.height / 2);
      q.text(it.name, x + 68, y + 5);
      let xx = x + 68;
      for (const [m, n] of Object.entries(it.cost)) {
        q.img(art[m], xx, y + 18);
        q.text(String(n), xx + 17, y + 22, { col: SOFT });
        xx += 17 + q.width(String(n)) + 9;
      }
    }
    const y = rowsN * pitch + 14;
    let x = 14;
    q.rect(8, y - 9, 468, 1, LINE);
    for (const m of mats) {
      q.img(art[m], x, y - 3);
      q.text(m, x + 19, y, { col: SOFT });
      x += 19 + q.width(m) + 14;
    }
    done('parts', q);
  }
  function p2(b) {
    return /tank|valve|intake|radio|display|battery/.test(b)
      ? 1.1
      : /switch|lamp|light$/.test(b)
        ? 1.4
        : /dial|cross|clock/.test(b)
          ? 1.7
          : 2;
  }

  {
    // an AND gate with a wire on each terminal
    const w = 'power:wire';
    const c = 'power:cable_on';
    const p = shoot(
      [
        [0, 0, 0, 'power:and_on', E],
        [0, 0, 1, 'power:and_b_on', E],
        [1, 0, 0, w, 66],
        [2, 0, 0, w, 66],
        [-1, 0, 0, w, 66],
        [-2, 0, 0, w, 66],
        [-1, 0, 1, w, 66],
        [-2, 0, 1, w, 66],
        [0, 0, -1, c],
        [0, 0, -2, c],
      ],
      { p: 3 },
    );
    const q = sheet(484, p.height + 60);
    const x = 242 - p.at(0.5, 0, 0.5)[0];
    const y = 18;
    q.img(p, x, y);
    const at = (...a) => {
      const [u, v] = p.at(...a);
      return [x + u, y + v];
    };
    const [ax, ay] = at(-2, 0, 0.5);
    const [bx, by] = at(-2, 0, 1.5);
    const [cx, cy] = at(3, 0, 0.5);
    const [dx, dy] = at(0.5, 0, -2);
    q.text('input a', ax - 8, ay - 8, { align: 'right' });
    q.text('input b', bx - 8, by - 4, { align: 'right' });
    q.text('output', cx + 8, cy - 8);
    q.text('power', dx + 6, dy - 14);
    const fy = p.height + 38;
    q.leg(136, fy + 5, 'left', 'in');
    q.text('silver: input', 142, fy, { col: SOFT });
    q.leg(262, fy + 5, 'left', 'out');
    q.text('copper: output', 268, fy, { col: SOFT });
    done('and-gate', q);
  }

  {
    // the beacon on its plate in the deck, and the switch on the wall inside, joined to the plate over it. Cut open
    const b = [];
    for (let x = 0; x < 6; x++) {
      for (let y = 0; y < 4; y++) b.push([x, y, 0, x === 0 || x === 5 ? 'spruce_log' : 'spruce_planks']);
      for (let z = 1; z < 4; z++) b.push([x, -1, z, 'spruce_planks']);
      b.push([x, -1, 0, 'cobblestone']);
    }
    for (let x = -1; x < 7; x++)
      for (const z of [-3, -2, -1, 0]) {
        b.push([x, 4, z, 'spruce_planks']);
        if (z === -3) b.push([x, 5, z, 'spruce_fence']);
      }
    b.push(
      [4, 5, -1, o('beacon_on'), S],
      [2, 3, 1, 'power:wire_on', 4 | 32],
      [2, 2, 1, 'power:wire_on', 4 | 1],
      [2, 1, 1, 'circuits:switch_on', N | 4],
      [4, 0, 1, 'spruce_chest', S],
    );
    const p = shoot(b, {
      p: 1.5,
      conduits: [
        [2, 1, 0, 16, { 4: ['', 0] }],
        [2, 3, 0, 16, { 4: ['', 0] }],
        [4, 4, -1, 4, { 2: ['', 0] }],
      ],
    });
    const q = sheet(484, p.height + 16);
    const x = 230 - p.width / 2;
    q.img(p, x, 8);
    const at = (...a) => {
      const [u, v] = p.at(...a);
      return [x + u, 8 + v];
    };
    const call = (t, pt, tx, right) => {
      const [u, v] = at(...pt);
      q.line(right ? u + 6 : tx + 4, v, right ? tx - 4 : u - 6, v);
      q.text(t, tx, v - 5, { align: right ? 'left' : 'right' });
    };
    call('beacon light', [4.9, 5.6, -0.5], 402, true);
    call('bcn3, and a wire', [2.9, 3.3, 1], 372, true);
    call('swt1, and the switch', [2.9, 1.5, 1.3], 350, true);
    done('beacon', q);
  }

  // the house light: its circuit on the floor in the corner, an outlet at the foot of the wall, and the light on the
  // plate above
  {
    const b = [];
    for (let x = 1; x < 6; x++) {
      for (let y = 0; y < 3; y++) b.push([x, y, 0, x === 5 ? 'spruce_log' : y ? 'pine_planks' : 'cobblestone']);
      for (let z = 0; z < 6; z++) b.push([x, -1, z, 'spruce_planks']);
    }
    b.push(
      [3, 0, 1, 'power:wire_on', 2],
      [4, 0, 1, 'power:wire_on', 64],
      [4, 2, 1, 'power:light_on', N | 4],
      [3, 0, 2, 'power:and_on', N],
      [4, 0, 2, 'power:and_b_on', N],
      [3, 0, 3, 'power:not_on', N],
      [3, 0, 4, 'power:daylight', N],
      [4, 0, 3, 'circuits:switch_on', N],
      [2, 0, 1, 'power:cable_on'],
      [2, 0, 2, 'power:cable_on'],
      [2, 0, 3, 'power:cable_on'],
    );
    const p = shoot(b, {
      p: 2.6,
      conduits: [
        [4, 0, 0, 16, { 4: ['', 0] }],
        [4, 2, 0, 16, { 4: ['', 0] }],
        [2, 0, 0, 16, { 4: ['', 0] }, 1],
      ],
    });
    const q = sheet(484, p.height + 62);
    const x = 242 - p.width / 2;
    q.img(p, x, 8);
    const spots = [
      ['daylight sensor', [3.5, 0.45, 4.5]],
      ['NOT gate', [3.5, 0.3, 3.5]],
      ['AND gate', [4, 0.3, 2.5]],
      ['switch', [4.6, 0.1, 4]],
      ['house light', [4.5, 2.5, 1.7]],
      ['power outlet', [2.5, 0.75, 1]],
    ];
    const dot = (n, u, v) => {
      q.rect(u - 7, v - 8, 14, 15, '#33261a');
      q.rect(u - 6, v - 7, 12, 13, '#fbf3de');
      q.text(String(n), u + 0.5, v - 5, { align: 'center', col: RED });
    };
    spots.forEach(([t, pt], i) => {
      const [u, v] = p.at(...pt);
      dot(i + 1, x + u, 8 + v);
      const X = 30 + (i % 3) * 156;
      const Y = p.height + 26 + ((i / 3) | 0) * 20;
      dot(i + 1, X, Y);
      q.text(t, X + 14, Y - 5);
    });
    done('house-light', q);
  }

  // ----- Lab 2 -----
  {
    // all the plumbing, on a floor that says where each part of it is
    const b = [];
    const pw = o('pipe_wet');
    const floor = (x, z) =>
      x === 0 && z >= 3
        ? 'water'
        : x < 3
          ? 'grass'
          : z >= 3 && x >= 8
            ? 'farmland_wet'
            : z < 3 && x > 8
              ? null
              : 'stone_bricks';
    for (let x = 0; x < 10; x++)
      for (let z = 0; z < 5; z++) {
        const f = floor(x, z);
        if (f) b.push([x, -1, z, f]);
      }
    // the barrel is filling the house tank. (A pipe's meta says which side the water comes from, and which it goes
    // to: from * 6 + to.)
    const pipe = o('pipe');
    b.push(
      [0, 0, 0, o('sensor_rain'), E],
      [0, 0, 2, o('sensor_mud'), E],
      [1, 0, 2, o('sensor_ice'), E],
      [1, 0, 0, o('rain_barrel_3'), E],
      [2, 0, 0, pw, 19],
      [3, 0, 0, o('valve_on'), E],
      [4, 0, 0, pw, 20],
      [4, 0, 1, pw, 2],
      [4, 0, 2, pw, 1],
      [5, 0, 2, o('pump_on'), E],
      [6, 0, 2, pw, 18],
      [6, 0, 1, pw, 12],
      [6, 0, 0, pw, 13],
      [7, 0, 0, o('valve_on'), E],
      [8, 0, 0, o('tank_4'), W],
      [8, 1, 0, o('tank_1'), W],
      [1, 0, 4, o('intake'), E],
      [2, 0, 4, o('filter'), E],
      [3, 0, 4, o('valve'), E],
      [4, 0, 4, pipe],
      [4, 0, 3, pipe],
      [6, 0, 3, pipe],
      [6, 0, 4, pipe],
      [7, 0, 4, o('valve'), E],
      [8, 0, 4, pipe],
      [9, 0, 4, o('tank_2'), W],
    );
    const p = shoot(b, { p: 1.9 });
    const up = 84;
    const q = sheet(484, p.height + up + 40);
    const x = 8;
    const at = (...a) => {
      const [u, v] = p.at(...a);
      return [Math.round(x + u), up + v];
    };
    const label = (t, sig, x, y, align) => {
      for (const l of t.split('|')) {
        q.text(l, x, y, { align });
        y += 13;
      }
      if (sig) q.text(sig, x, y, { align, col: RED });
    };
    const onFloor = (t, pt) => {
      const [u, v] = at(...pt);
      const w = q.width(t);
      q.rect(u - w / 2 - 5, v - 4, w + 8, 17, '#33261a');
      q.text(t, u, v, { align: 'center', col: '#fbf3de' });
    };
    const over = (t, sig, pt, len, side = 1) => {
      const [u, v] = at(...pt);
      q.line(u, v - len, u, v - 1);
      label(t, sig, u + 5 * side, v - len, side > 0 ? 'left' : 'right');
    };
    const under = (t, sig, pt, len) => {
      const [u, v] = at(...pt);
      q.line(u, v, u, v + len);
      label(t, sig, u - 5, v + len - (sig ? 22 : 9), 'right');
    };
    q.img(p, x, up);
    over('rain sensor', 'wet3', [0.5, 0.95, 0.5], 82, -1);
    over('rain barrel', 'lvl3', [1.5, 0.95, 0.5], 58);
    over('barrel valve', 'vlv3', [3.5, 0.9, 0.5], 40);
    onFloor('pump', [5.2, 0, 3.7]);
    over('house valve', 'vlv1', [7.5, 0.9, 0.5], 92);
    over('house tank', 'lvl1', [8.5, 1.95, 0.5], 40, 1);
    over('turbidity|sensor', 'mud4', [0.5, 0.95, 2.5], 46, -1);
    {
      const [u, v] = at(1.5, 0.95, 2.5);
      q.line(u - 0, v - 86, u, v - 1);
      label('ice sensor', 'ice4', u - 5, v - 86, 'right');
    }
    under('intake', '', [1.5, -1, 5], 14);
    under('filter', 'clg4', [2.5, -1, 5], 30);
    under('lake valve', 'vlv4', [3.5, -1, 5], 40);
    under('garden valve', 'vlv2', [7.5, -1, 5], 22);
    under('garden tank', 'lvl2', [9.5, -1, 5], 26);
    onFloor('the cellar', [8, 0, 2.1]);
    done('water-system', q);
  }
  const water = {
    ins: [
      ['lvl1', 4],
      ['lvl2', 3],
      ['lvl3', 3],
      ['mud4', 1],
      ['clg4', 1],
      ['ice4', 1],
      ['wet3', 1],
    ],
    outs: [
      ['pmp1', 1],
      ['low1', 1],
      ['vlv1', 1],
      ['vlv2', 1],
      ['vlv3', 1],
      ['vlv4', 1],
    ],
  };
  cabling(
    'water-cabling',
    'waterctl',
    [
      ['tank_4', 'house tank', 'lvl1', 4],
      ['tank_2', 'garden tank', 'lvl2', 3],
      ['rain_barrel_3', 'rain barrel', 'lvl3', 3],
      ['sensor_mud', 'turbidity|sensor', 'mud4', 1],
      ['filter', 'filter', 'clg4', 1],
      ['sensor_ice', 'ice sensor', 'ice4', 1],
      ['sensor_rain', 'rain sensor', 'wet3', 1],
    ],
    [
      ['pump_on', 'pump', 'pmp1', 1],
      ['circuits:lamp_red_on', 'warning light', 'low1', 1, 1],
      ['valve_on', 'house valve', 'vlv1', 1],
      ['valve', 'garden valve', 'vlv2', 1],
      ['valve_on', 'barrel valve', 'vlv3', 1],
      ['valve', 'lake valve', 'vlv4', 1],
    ],
    { chipW: 142 },
  );
  controller('water-controller', 'waterctl', water.ins, water.outs, 190);
  cabling(
    'power-cabling',
    'powerctl',
    [['power:battery_4', 'battery', 'bat1', 3]],
    [['power:breaker', 'breaker', 'brk1', 1]],
    { pitch: 92 },
  );

  // ----- Lab 3 -----
  cabling(
    'weather-cabling',
    'station',
    [
      ['thermometer', 'outdoor|sensor', 'tmp3', 5],
      ['thermometer', 'indoor|sensor', 'tmp1', 5],
      ['thermometer', 'greenhouse|sensor', 'tmp2', 5],
      ['dial_1', 'dial', 'sel1', 2, 1],
    ],
    [
      ['display_92', 'what is|shown', 'lbl1', 7, 1],
      ['display_sign_on', 'sign', 'sgn1', 1, 1],
      ['display_tens_on', 'tens', 'ten1', 1, 1],
      ['display_109', 'ones', 'one1', 7, 1],
    ],
    { pitch: 78 },
  );
  controller(
    'station',
    'station',
    [
      ['sel1', 2],
      ['tmp3', 5],
      ['tmp1', 5],
      ['tmp2', 5],
    ],
    [
      ['lbl1', 7],
      ['sgn1', 1],
      ['ten1', 1],
      ['one1', 7],
    ],
  );
  {
    // the display from the front, with every segment lit, and its numbers
    const p = shoot([[0, 0, 0, o('display_127'), N]], { p: 9, view: 'front' });
    const q = sheet(p.width + 40, p.height + 16);
    q.img(p, 20, 8);
    D.segments.forEach(([x0, y0, x1, y1], i) => {
      const [u, v] = p.at((x0 + x1) / 32, (y0 + y1) / 32, 0.3);
      q.rect(20 + u - 6, 8 + v - 7, 12, 14, '#fff3d6');
      q.text(String(i), 20 + u + 0.5, 8 + v - 5, { align: 'center', col: INK });
    });
    done('seven-segment', q);
  }
  {
    // taking a value apart, and putting one together, each seen from the side with a leg for every bit
    const row = (fam, m) =>
      [0, 1, 2, 3].map(i => [m === S ? -i : i, 0, 0, i ? `circuits:${fam}_bit${3 - i}` : `circuits:${fam}_4`, m]);
    const q = sheet(484, 176);
    for (const [fam, m, X, what] of [
      ['splitter', S, 122, 'one value in'],
      ['combiner', N, 364, 'one value out'],
    ]) {
      const first = m === S ? 0 : 0;
      const p = shoot([...row(fam, m), [first, 0, -1, 'power:wire', 33], [first, 0, -2, 'power:wire', 33]], { p: 1.9 });
      const x = X - p.width / 2;
      const y = 42;
      q.img(p, x, y);
      q.text(fam, X, 8, { align: 'center' });
      for (let k = 0; k < 4; k++) {
        const [u, v] = p.at((m === S ? -k : k) + 0.5, 0, 1);
        q.text(`bit ${3 - k}`, x + u - 6, y + v + 6, { align: 'right', col: RED });
      }
      const [u, v] = p.at(first + 0.5, 0, -2);
      q.text(what, m === S ? x + u + 4 : 480, y + v - 14, { align: m === S ? 'center' : 'right' });
    }
    done('splitter-combiner', q);
  }

  // ----- Lab 4 -----
  cabling(
    'heating-cabling',
    'heatctl',
    [
      ['thermometer', 'indoor|sensor', 'tmp1', 5],
      ['dial_9', 'house dial', 'set1', 4, 1],
      ['thermometer', 'greenhouse|sensor', 'tmp2', 5],
      ['thermometer', 'outdoor|sensor', 'tmp3', 5],
      ['dial_6', 'greenhouse|dial', 'set2', 4, 1],
      ['dial_2', 'drift dial', 'dft2', 2, 1],
    ],
    [
      ['furnace_on', 'furnace', 'fur1', 1],
      ['heater_on', 'greenhouse|heater', 'htr2', 1],
      ['vents', 'greenhouse|vents', 'vnt2', 1],
      ['circuits:lamp_blue_on', 'frost light', 'frs2', 1, 1],
    ],
  );
  controller(
    'heating',
    'heatctl',
    [
      ['tmp1', 5],
      ['set1', 4],
      ['tmp2', 5],
      ['tmp3', 5],
      ['set2', 4],
      ['dft2', 2],
    ],
    [
      ['fur1', 1],
      ['htr2', 1],
      ['vnt2', 1],
      ['frs2', 1],
    ],
  );

  // ----- Lab 5 -----
  cabling(
    'sos-cabling',
    'sos',
    [
      ['daylight', 'daylight|sensor', 'day3', 1],
      ['circuits:switch_on', 'switch|(from Lab 1)', 'swt1', 1],
      ['circuits:clock', 'clock', 'clk', 1, 1],
    ],
    [['beacon_on', 'beacon light|(from Lab 1)', 'bcn3', 1]],
    { pitch: 76 },
  );
  controller(
    'sos',
    'sos',
    [
      ['day3', 1],
      ['swt1', 1],
      ['clk', 1],
    ],
    [['bcn3', 1]],
    130,
  );
  {
    // SOS, a square for each unit
    const bits = '1010100011101110111000101010000000000000';
    const q = sheet(476, 84);
    const X = 18;
    const w = 11;
    [...bits].forEach((v, i) => {
      const x = X + i * w;
      q.rect(x, 30, w - 1, 22, v === '1' ? '#8a5a10' : '#0c0e11');
      q.rect(x, 30, w - 1, 21, v === '1' ? '#f0c25a' : '#2a2e35');
      q.rect(x, 30, w - 1, 2, v === '1' ? '#fff0b8' : '#3b434d');
    });
    for (const [t, a, b] of [
      ['S', 0, 4],
      ['O', 8, 18],
      ['S', 22, 26],
      ['pause', 27, 39],
    ]) {
      const x0 = X + a * w;
      const x1 = X + (b + 1) * w - 2;
      q.line(x0, 25, x1, 25);
      q.line(x0, 25, x0, 28);
      q.line(x1, 25, x1, 28);
      q.text(t, (x0 + x1) / 2, 10, { align: 'center' });
    }
    for (const n of [0, 10, 20, 30, 39]) {
      q.line(X + n * w + 5, 54, X + n * w + 5, 58);
      q.text(String(n), X + n * w + 5.5, 62, { align: 'center', col: SOFT });
    }
    done('sos-pattern', q);
  }

  // ----- Lab 6 -----
  cabling(
    'fishing-cabling',
    'fisher',
    [
      ['bait_box', 'bait box', 'bai5', 1],
      ['fish_store', 'fish store', 'ful5', 1],
      ['sensor_ice', 'ice sensor', 'ice4', 1],
      ['line_out', 'line sensor|(out)', 'out5', 1],
      ['line_in', 'line sensor|(in)', 'lin5', 1],
      ['float_sensor', 'float sensor', 'flt5', 1],
      ['hook_sensor', 'hook sensor', 'fsh5', 1],
      ['circuits:clock', 'clock', 'clk', 1, 1],
    ],
    [
      ['arm_on', 'casting arm', 'arm5', 1],
      ['reel_on', 'reel', 'rel5', 1],
      ['chute', 'chute', 'cht5', 1],
      ['cutter', 'cutter', 'cut5', 1],
      ['display_91', 'digit chip,|display', 'state', 3, 1],
    ],
    { pitch: 60 },
  );
  controller(
    'fisher',
    'fisher',
    [
      ['bai5', 1],
      ['ful5', 1],
      ['ice4', 1],
      ['out5', 1],
      ['lin5', 1],
      ['flt5', 1],
      ['fsh5', 1],
      ['clk', 1],
    ],
    [
      ['arm5', 1],
      ['rel5', 1],
      ['cht5', 1],
      ['cut5', 1],
      ['state', 3],
    ],
    150,
  );

  // ----- Lab 7 -----
  {
    // the computer, and what's in each socket of its bus
    const b = [
      [0, -1, 0, o('computer'), S],
      [0, 0, 0, o('screen'), S],
      [0, 0, 1, o('keyboard'), S],
      [0, -1, 1, 'spruce_slab'],
      [1, 0, 0, o('disk_drive'), S],
      [2, 0, 0, o('fabricator'), S],
      [3, 0, 0, 'circuits:tester', S],
      [4, 0, 0, o('radio'), S],
    ];
    for (let x = 1; x < 5; x++) b.push([x, -1, 0, o('serial_bus_on'), 0]);
    const p = shoot(b, { p: 2.1 });
    const q = sheet(484, p.height + 92);
    const x = 236 - p.width / 2;
    const at = (...a) => {
      const [u, v] = p.at(...a);
      return [Math.round(x + u), 76 + v];
    };
    q.img(p, x, 76);
    const over = (t, pt, len) => {
      const [u, v] = at(...pt);
      q.line(u, v - len, u, v - 2);
      q.text(t, u + 5, v - len);
      return [u, v - len];
    };
    over('0: disk drive', [1.5, 0.6, 0.5], 92);
    over('1: Fabricator', [2.5, 1, 0.5], 74);
    over('2: chip tester', [3.5, 1, 0.5], 66);
    {
      const [u, v] = over('3: radio', [4.5, 0.95, 0.5], 58);
      q.yours(u + 9 + q.width('3: radio'), v - 1);
    }
    {
      const [u, v] = at(3, 0.1, 2);
      q.line(u, v - 6, u, v + 58, '#f6ecd2');
      q.line(u, v + 40, u, v + 58);
      q.text('serial bus', u - 5, v + 49, { align: 'right' });
    }
    done('computer-bus', q);
  }
  {
    // what the camera sends, and what each number means
    const pic = D.camera;
    const kinds = D.kinds;
    const w = 14;
    const q = sheet(16 * w + 148, 16 * w + 16);
    pic.forEach((r, y) =>
      [...r].forEach((c, x) => {
        q.rect(8 + x * w, 8 + y * w, w, w, kinds[c][1]);
      }),
    );
    q.rect(8 + 7 * w + 6, 8 + 8 * w + 2, 2, 5, '#2a1d04');
    kinds.forEach(([n, c], i) => {
      const y = 18 + i * 27;
      q.rect(16 * w + 28, y - 1, 16, 16, INK);
      q.rect(16 * w + 29, y, 14, 14, c);
      q.text(`${i} ${n}`, 16 * w + 52, y + 2);
    });
    done('camera', q);
  }

  // ----- the Survival Guide -----
  const guide = (name, q) => done(`guide/${name}`, q);
  const pics = {};
  const art = async (n, k = 16) => {
    if (pics[n + k]) return pics[n + k];
    const im = new Image();
    im.src = Ic.icon(n);
    await im.decode();
    const c = document.createElement('canvas');
    c.width = c.height = k;
    const g = c.getContext('2d');
    g.imageSmoothingEnabled = k % 16 > 0;
    g.drawImage(im, 0, 0, k, k);
    return (pics[n + k] = c);
  };
  // the symbols on the screen, as they are there
  for (const [name, ic] of [
    ['heart', 'heartFull'],
    ['food', 'foodFull'],
    ['water', 'dropFull'],
    ['energy', 'boltFull'],
    ['temperature', 'thermo'],
    ['air', 'bubble'],
  ]) {
    const im = new Image();
    im.src = Ic.ICONS[ic];
    await im.decode();
    const c = document.createElement('canvas');
    c.width = im.width;
    c.height = im.height;
    c.getContext('2d').drawImage(im, 0, 0);
    guide(name, { c });
  }
  /** Recipes on the crafting table's grid, straight from the game's list: [what it makes, its name here]. */
  async function recipes(file, list, cols = 2) {
    const cw = 484 / cols;
    const rh = 86;
    const S9 = 22;
    const q = sheet(484, Math.ceil(list.length / cols) * rh + 4);
    const slot = (x, y, w = S9) => {
      q.rect(x, y, w, w, '#a98f5c');
      q.rect(x + 1, y + 1, w - 1, w - 1, '#fffdf4');
      q.rect(x + 1, y + 1, w - 2, w - 2, '#ecdfba');
    };
    for (const [i, [item, name]] of list.entries()) {
      const r = En.RECIPES.find(r => !r.station && r.out[0] === item);
      const x = Math.round((i % cols) * cw) + 8;
      const y = ((i / cols) | 0) * rh + 8;
      const grid =
        r.pattern ||
        r.shapeless
          .map(n => [n])
          .reduce((a, n, k) => {
            (a[(k / 3) | 0] ||= []).push(n[0]);
            return a;
          }, []);
      for (let b = 0; b < 3; b++)
        for (let a = 0; a < 3; a++) {
          slot(x + a * S9, y + b * S9);
          const it = grid[b]?.[a];
          if (it) q.img(await art(it), x + a * S9 + 3, y + b * S9 + 3);
        }
      const ax = x + 3 * S9 + 8;
      const my = y + 33;
      q.rect(ax, my - 1, 10, 3, SOFT);
      for (let k = 0; k < 5; k++) q.rect(ax + 10 + k, my - 4 + k, 1, 9 - 2 * k, SOFT);
      q.img(await art(item, 32), ax + 22, y + 17);
      const need = new Map();
      for (const it of grid.flat()) if (it) need.set(it, (need.get(it) || 0) + 1);
      const words = {
        planks: ['plank', 'planks'],
        stick: ['stick', 'sticks'],
        log: ['log', 'logs'],
        plant_fiber: ['plant fibre', 'plant fibres'],
        iron_ingot: ['iron ingot', 'iron ingots'],
        cobblestone: ['cobblestone', 'cobblestone'],
        bricks: ['bricks', 'bricks'],
        wool: ['wool', 'wool'],
        clay: ['clay', 'clay'],
      };
      const says = (r.out[1] > 1 ? `${r.out[1]} ${name}` : name).split('|');
      const lines = [...says, ...[...need].map(([it, n]) => `${n} ${(words[it] || [it, it])[n > 1 ? 1 : 0]}`)];
      lines.forEach((t, k) =>
        q.text(t, ax + 60, y + 34 - 7 * lines.length + 14 * k, { col: k < says.length ? INK : SOFT }),
      );
    }
    guide(file, q);
  }
  await recipes('basics', [
    ['planks', 'planks'],
    ['stick', 'sticks'],
    ['crafting_table', 'crafting table'],
    ['torch', 'torches'],
    ['campfire', 'campfire'],
    ['flint_and_steel', 'flint and steel'],
    ['fishing_rod', 'fishing rod'],
    ['bandage', 'bandage'],
    ['flask_empty', 'flask'],
    ['bedroll', 'bedroll'],
  ]);
  await recipes('tools', [
    ['wooden_pickaxe', 'pickaxe'],
    ['wooden_axe', 'axe'],
    ['wooden_shovel', 'shovel'],
    ['wooden_hoe', 'hoe'],
  ]);
  await recipes('stations', [
    ['furnace', 'furnace'],
    ['kiln', 'kiln'],
    ['sawbench', 'sawbench'],
    ['masons_bench', "mason's bench"],
    ['anvil', 'anvil'],
    ['kitchen_counter', 'kitchen counter'],
    ['oven', 'brick oven'],
    ['carpenters_bench', "carpenter's|bench"],
    ['quern', 'quern'],
  ]);
  {
    // the ores, and the softest pickaxe each one needs
    const list = [
      ['coal_ore', 'coal'],
      ['copper_ore', 'copper'],
      ['iron_ore', 'iron'],
      ['tin_ore', 'tin'],
      ['zinc_ore', 'zinc'],
      ['lead_ore', 'lead'],
      ['silver_ore', 'silver'],
      ['gold_ore', 'gold'],
    ];
    const q = sheet(484, 256);
    const w = 484 / 4;
    list.forEach(([b, name], i) => {
      const p = shoot([[0, 0, 0, b]], { p: 2.2 });
      const x = Math.round(w * ((i % 4) + 0.5));
      const y = 8 + ((i / 4) | 0) * 124;
      q.img(p, x - p.width / 2, y);
      q.text(name, x, y + 6 + p.height, { align: 'center' });
      q.text(`${['', 'any', 'stone', 'iron', 'steel'][En.BLOCKS[En.B[b]].tier]} pickaxe`, x, y + 20 + p.height, {
        align: 'center',
        col: SOFT,
      });
    });
    guide('ores', q);
  }

  // scenes: little models of a place
  const { SPECIES } = await mod('species');
  const { buildModel } = await mod('animals');
  const box = (x0, y0, z0, x1, y1, z1, n, m) => {
    const l = [];
    for (let x = x0; x <= x1; x++)
      for (let y = y0; y <= y1; y++) for (let z = z0; z <= z1; z++) l.push([x, y, z, n, m]);
    return l;
  };
  // later ones take the place of earlier ones
  const over = (...lists) => [...new Map(lists.flat().map(b => [b.slice(0, 3).join(), b])).values()].filter(b => b[3]);
  const tree = (x, z, h = 4) => [
    ...box(x - 1, h - 1, z - 1, x + 1, h, z + 1, 'leaves'),
    [x, h + 1, z, 'leaves'],
    [x - 1, h + 1, z, 'leaves'],
    [x + 1, h + 1, z, 'leaves'],
    [x, h + 1, z - 1, 'leaves'],
    [x, h + 1, z + 1, 'leaves'],
    ...box(x, 1, z, x, h - 1, z, 'log'),
  ];
  const hut = (x, z) =>
    over(
      box(x, 1, z, x + 3, 2, z + 3, 'planks'),
      box(x, 1, z, x, 2, z, 'log'),
      box(x + 3, 1, z, x + 3, 2, z, 'log'),
      box(x, 1, z + 3, x, 2, z + 3, 'log'),
      box(x + 3, 1, z + 3, x + 3, 2, z + 3, 'log'),
      box(x + 1, 1, z + 1, x + 2, 2, z + 2, null),
      [
        [x + 1, 1, z + 3, null],
        [x + 1, 2, z + 3, null],
      ],
      box(x, 3, z, x + 3, 3, z + 3, 'cobblestone_slab'),
    );
  const FLAME = [
    '.....r',
    '.....rr',
    '...r.ror',
    '..rr.oor.r',
    '..rorooorr',
    '.rroooyoor',
    '.roooyyoorr',
    'rrooyyyyoor',
    'roooywwyyoor',
    'rooyywwwyoor',
    '.rooywwwyor',
    '..rooyyoor',
  ];
  const HEAT = { r: '#d8431f', o: '#f08a24', y: '#f9cf45', w: '#fff3b8' };
  /** Flames, which the game draws apart from its blocks: their foot in the middle at a point of the scene, k pixels to a square. */
  const flame = (p, at, k) => {
    const [X, Y] = p.at(...at);
    const g = p.getContext('2d');
    FLAME.forEach((r, y) =>
      [...r].forEach((v, x) => {
        if (HEAT[v]) {
          g.fillStyle = HEAT[v];
          g.fillRect(X + (x - 6) * k, Y + (y - 11) * k, k, k);
        }
      }),
    );
    return p;
  };
  const plate = (name, p, pad = 8) => {
    const q = sheet(484, p.height + 2 * pad);
    q.img(p, 242 - p.width / 2, pad);
    guide(name, q);
  };
  {
    // the first day, job by job
    const pics8 = [
      [shoot(over([[0, 0, 0, 'grass']], tree(0, 0, 4)), { p: 0.68 })],
      [shoot([[0, 0, 0, 'crafting_table']], { p: 1.7 })],
      [await art('planks', 32), await art('stick', 32)],
      [await art('wooden_pickaxe', 32), shoot([[0, 0, 0, 'stone']], { p: 1.2 })],
      [await art('stone_pickaxe', 32), await art('stone_axe', 32)],
      [shoot([[0, 0, 0, 'coal_ore']], { p: 1.2 }), await art('torch', 32)],
      [await art('flask_dirty', 32), await art('berries', 32)],
      [
        flame(
          shoot(over(box(0, 0, 0, 4, 0, 5, 'grass'), hut(0, 0), [[4, 1, 5, 'campfire', 12]]), { p: 0.56 }),
          [4.5, 1.1, 5.5],
          1,
        ),
      ],
    ];
    const names = [
      'wood',
      'workbench',
      'planks, sticks',
      'dig stone',
      'stone tools',
      'coal, torches',
      'water, food',
      'inside by dark',
    ];
    const q = sheet(484, 272);
    pics8.forEach((ps, i) => {
      const x = (i % 4) * 121;
      const y = ((i / 4) | 0) * 134 + 4;
      q.rect(x + 4, y + 2, 113, 126, LINE);
      q.rect(x + 6, y + 4, 109, 122, '#f6ebcd');
      const w = ps.reduce((a, p) => a + p.width, 0) + (ps.length - 1) * 4;
      let X = x + 60 - w / 2;
      for (const p of ps) {
        q.img(p, X, y + 58 - p.height / 2);
        X += p.width + 4;
      }
      q.rect(x + 8, y + 6, 16, 16, RED);
      q.text(String(i + 1), x + 16, y + 9, { align: 'center', col: '#fff6dc' });
      q.text(names[i], x + 61, y + 108, { align: 'center' });
    });
    guide('firstday', q);
  }
  plate(
    'camp',
    flame(
      shoot(
        over(
          box(0, 0, 0, 9, 0, 7, 'grass'),
          box(0, 1, 0, 1, 1, 7, 'grass'),
          box(0, 1, 0, 9, 1, 0, 'grass'),
          box(0, 2, 0, 0, 2, 5, 'grass'),
          box(0, 2, 0, 5, 2, 0, 'grass'),
          tree(8, 1, 5),
          hut(2, 1),
          [
            [6, 1, 2, 'crafting_table'],
            [6, 1, 3, 'spruce_chest', E],
            [5, 1, 6, 'campfire', 12],
            [3, 1, 7, 'log', 4],
            [2, 1, 7, 'log', 4],
            [2, 2, 7, 'log', 4],
            [8, 1, 4, 'tall_grass'],
            [9, 1, 5, 'flower_yellow'],
            [8, 1, 6, 'tall_grass'],
            [1, 2, 6, 'berry_bush'],
            [1, 2, 3, 'tall_grass'],
            [7, 1, 7, 'torch'],
          ],
        ),
        { p: 1.55 },
      ),
      [5.5, 1.1, 6.5],
      2,
    ),
  );
  {
    const list = [
      ['campfire', 8, 'burning'],
      ['campfire_out', 0, 'out'],
    ];
    const ps = list.map(([b, m]) =>
      shoot(
        [
          [0, 0, 0, 'grass'],
          [0, 1, 0, b, m],
        ],
        { p: 2.6 },
      ),
    );
    const q = sheet(484, ps[0].height + 54);
    const H = ps[0].height;
    ps.forEach((p, i) => {
      q.img(p, 121 + i * 242 - p.width / 2, 28 + H - p.height);
      if (!i) {
        const [u, v] = p.at(0.5, 1.25, 0.5);
        const c = document.createElement('canvas');
        c.width = 80;
        c.height = 80;
        c.at = () => [40, 70];
        flame(c, [0, 0, 0], 4);
        q.img(c, 121 - p.width / 2 + u - 40, 28 + H - p.height + v - 70);
      }
      q.text(list[i][2], 121 + i * 242, H + 36, { align: 'center' });
    });
    guide('fire', q);
  }
  {
    const row = (z, crop) =>
      [0, 0, 1, 1, 2, 2, 3, 3].flatMap((n, x) => [
        [x, 0, z, 'farmland_wet'],
        [x, 1, z, `${crop}_crop_${n}`],
      ]);
    plate(
      'farm',
      shoot(
        over(row(0, 'wheat'), row(1, 'wheat'), box(0, 0, 2, 7, 0, 2, 'water'), row(3, 'carrot'), row(4, 'potato')),
        { p: 1.9 },
      ),
    );
  }
  {
    const b = box(0, 0, -1, 10, 6, -1, 'basalt');
    for (let x = 0; x <= 10; x++) {
      const floor = Math.max(1, 6 - x);
      const roof = x < 2 ? 9 : floor + 4;
      for (let y = 0; y <= 6; y++)
        if (y < floor || y >= roof) b.push([x, y, 0, y === 6 ? 'grass' : y === 5 ? 'dirt' : 'stone']);
    }
    b.push(
      [0, 6, 0, 'grass'],
      [4, 2, 0, 'torch'],
      [8, 1, 0, 'torch'],
      [10, 1, 0, 'iron_ore'],
      [10, 2, 0, 'iron_ore'],
      [9, 0, 0, 'coal_ore'],
      [10, 3, 0, 'stone'],
      [10, 4, 0, 'stone'],
    );
    plate('stairs', shoot(over(b), { p: 2.4, view: 'front' }));
  }
  /** An animal, seen from its front corner. */
  function portrait(kind, s = 46, yaw = 145) {
    const sp = SPECIES[kind];
    const fur = sp.fur ? (sp.fur.default ?? sp.fur.list[0]) : 0;
    const g = buildModel(sp, fur).group;
    const stage = new THREE.Scene();
    const sun = new THREE.DirectionalLight(0xffffff, 2.2);
    sun.position.set(-2, 5, 3);
    stage.add(new THREE.AmbientLight(0xffffff, 1.5), sun);
    g.rotation.y = (yaw * Math.PI) / 180;
    stage.add(g);
    stage.updateMatrixWorld(true);
    const cam = new THREE.OrthographicCamera();
    const W = 260;
    const H = 220;
    Object.assign(cam, { left: -W / 2 / s, right: W / 2 / s, top: H / 2 / s, bottom: -H / 2 / s, near: 0.1, far: 50 });
    cam.position.set(0, 6.5, 14);
    cam.lookAt(0, 0.5, 0);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    gl.setSize(W, H, false);
    gl.setClearColor(0x000000, 0);
    gl.render(stage, cam);
    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(canvas, 0, 0);
    const d = x.getImageData(0, 0, W, H).data;
    let a = W;
    let b = 0;
    let t = H;
    let u = 0;
    for (let i = 0; i < W * H; i++)
      if (d[i * 4 + 3] > 20) {
        const X = i % W;
        const Y = (i / W) | 0;
        a = Math.min(a, X);
        b = Math.max(b, X);
        t = Math.min(t, Y);
        u = Math.max(u, Y);
      }
    const o = document.createElement('canvas');
    o.width = b - a + 1;
    o.height = u - t + 1;
    o.getContext('2d').drawImage(c, -a, -t);
    return o;
  }
  const gallery = (name, list, cols, h, s) => {
    const w = 484 / cols;
    const q = sheet(484, Math.ceil(list.length / cols) * h + 4);
    list.forEach(([k, n], i) => {
      const p = portrait(k, s);
      const x = Math.round(((i % cols) + 0.5) * w);
      const y = ((i / cols) | 0) * h;
      q.img(p, x - p.width / 2, y + h - 28 - p.height);
      q.text(n, x, y + h - 20, { align: 'center' });
    });
    guide(name, q);
  };
  gallery(
    'predators',
    [
      ['wolf', 'wolf'],
      ['bear', 'bear'],
      ['polar_bear', 'polar bear'],
      ['lion', 'lion'],
      ['crocodile', 'crocodile'],
      ['snake', 'snake'],
    ],
    3,
    138,
    44,
  );
  gallery(
    'faraway',
    [
      'caribou',
      'moose',
      'seal',
      'horse',
      'bison',
      'monkey',
      'zebra',
      'giraffe',
      'elephant',
      'camel',
      'llama',
      'flamingo',
    ].map(k => [k, k]),
    4,
    142,
    30,
  );
  {
    // one tree, as the game shows it at four times of the year
    const { setYear } = await mod('seasons');
    const trees = Object.entries({ spring: 0.12, summer: 0.36, fall: 0.62, winter: 0.86 }).map(([name, year]) => {
      setYear(year);
      return [name, shoot(over(box(-1, 0, -1, 1, 0, 1, 'grass'), tree(0, 0, 4)), { p: 1 })];
    });
    const tall = Math.max(...trees.map(([, p]) => p.height));
    const q = sheet(484, tall + 24);
    trees.forEach(([name, p], i) => {
      const x = Math.round(484 * ((i + 0.5) / 4));
      q.img(p, x - p.width / 2, tall - p.height);
      q.text(name, x, tall + 4, { align: 'center' });
    });
    setYear(null);
    guide('seasons', q);
  }
  gallery(
    'animals',
    [
      ['cow', 'cow'],
      ['sheep', 'sheep'],
      ['goat', 'goat'],
      ['chicken', 'hen'],
      ['deer', 'deer'],
      ['rabbit', 'rabbit'],
    ],
    3,
    136,
    44,
  );
  {
    // what grows wild, and the mushroom to leave alone
    const list = [
      ['berry_bush', 'berries'],
      ['raspberry_bush', 'raspberries'],
      ['blueberry_bush', 'blueberries'],
      ['nut_pile', 'nuts'],
      ['fallen_apple', 'apples'],
      ['wild_carrot', 'carrots'],
      ['wild_potato', 'potatoes'],
      ['mushroom_brown', 'mushrooms'],
      ['mushroom_red', 'never this'],
    ];
    const q = sheet(484, 220);
    list.forEach(([b, n], i) => {
      const p = shoot(
        [
          [0, 0, 0, 'grass'],
          [0, 1, 0, b],
        ],
        { p: 1.35 },
      );
      const bad = b === 'mushroom_red';
      const x = Math.round(((i % 5) + 0.5) * 96.8) + (i > 4 ? 48 : 0);
      const y = ((i / 5) | 0) * 112 + 6;
      q.img(p, x - p.width / 2, y + 76 - p.height);
      q.text(n, x, y + 84, { align: 'center', col: bad ? RED : INK });
      if (bad)
        for (let k = -15; k <= 15; k++)
          for (const s of [1, -1]) q.rect(x + 25 + k * 0.6 - 1.5, y + 30 + k * 0.6 * s - 1.5, 3, 3, RED);
    });
    guide('forage', q);
  }
  for (const n of [
    'flask_empty',
    'flask_dirty',
    'flask_clean',
    'meat_stew',
    'vegetable_soup',
    'cooked_meat',
    'bread',
    'salad',
    'iron_pickaxe',
    'iron_axe',
    'iron_shovel',
    'iron_hoe',
    'pliers',
  ])
    guide(`i-${n}`, { c: await art(n) });
  {
    const S = { y: '#e8b530', o: '#c98a1c', w: '#f6f8fa', g: '#a9b4bf', d: '#707b88', b: '#3f7fc4', k: '#59636f' };
    const sky = {
      sun: [
        '',
        '.......yy',
        '.......yy',
        '..yy........yy',
        '..yy.oooo...yy',
        '.....oyyyyo',
        '....oyyyyyyo',
        '.yy.oyyyyyyo.yy',
        '.yy.oyyyyyyo.yy',
        '....oyyyyyyo',
        '.....oyyyyo',
        '..yy..oooo..yy',
        '..yy........yy',
        '.......yy',
        '.......yy',
      ],
      cloud: [
        '',
        '',
        '',
        '.....dddd',
        '....dwwwwd',
        '...dwwwwwwddd',
        '..dwwwwwwwwwwd',
        '.ddwwwwwwwwwwwd',
        'dwwwwwwwwwwwwwd',
        'dwwwwwwwwwwgggd',
        'dgggggggggggggd',
        '.dddddddddddddd',
      ],
      wind: [
        '',
        '',
        '.........ddd',
        '........d...d',
        '............d',
        '.ddddddddddd',
        '',
        'dddddddddddddd',
        '..............d',
        '...........d..d',
        '............dd',
        '.ddddddd',
        '........d',
        '.....d..d',
        '......dd',
      ],
      fog: [
        '',
        '',
        '',
        '..gggggggggg',
        '',
        'dddddddddddddd',
        '',
        '..gggggggggggg',
        '',
        'dddddddddddd',
        '',
        '...gggggggggg',
        '',
        '.dddddddddd',
      ],
      rain: [
        '',
        '.....dddd',
        '....dggggd',
        '...dggggggddd',
        '..dggggggggggd',
        '.dggggggggggggd',
        '.dddddddddddddd',
        '',
        '...b...b...b',
        '...b...b...b',
        '.....b...b...b',
        '.....b...b...b',
        '..b....b...b',
        '..b....b...b',
      ],
      storm: [
        '.....kkkk',
        '....kddddk',
        '...kddddddkkk',
        '..kddddddddddk',
        '.kddddddddddddk',
        '.kkkkkkkkkkkkkk',
        '........yy',
        '.......yy',
        '..b...yy....b',
        '..b..yyyyy..b',
        '.......yy',
        '.b....yy...b',
        '.b...yy....b',
        '.....y',
      ],
    };
    for (const [n, rows] of Object.entries(sky)) {
      const c = document.createElement('canvas');
      c.width = c.height = 16;
      const g = c.getContext('2d');
      rows.forEach((r, y) =>
        [...r].forEach((v, x) => {
          if (S[v]) {
            g.fillStyle = S[v];
            g.fillRect(x, y, 1, 1);
          }
        }),
      );
      guide(`w-${n}`, { c });
    }
  }

  // ----- the start of Lab 1: what came off the plane, and the place they're in, out of the world itself -----
  {
    const list = [
      ['outpost:fabricator', 'Fabricator'],
      ['outpost:computer', 'flight computer'],
      ['outpost:screen', 'screen'],
      ['outpost:keyboard', 'keyboard'],
      ['power:generator', 'generator'],
      ['power:battery', 'battery'],
      ['outpost:beacon', 'beacon light'],
      ['power:daylight', 'daylight sensor'],
      ['power:cable', 'power cable'],
      ['power:soldering_iron', '2 soldering irons'],
      ['copper_ingot', 'scrapped parts'],
      ['ration', 'rations'],
      ['iron_axe', 'axe'],
      ['iron_pickaxe', 'pickaxe'],
      ['iron_shovel', 'shovel'],
      ['pliers', '3 pliers'],
    ];
    const q = sheet(484, 4 * 88 + 4);
    for (const [i, [n, t]] of list.entries()) {
      const x = Math.round(((i % 4) + 0.5) * 121);
      const y = ((i / 4) | 0) * 88;
      const p = i < 8 && n !== 'power:daylight' ? shoot([[0, 0, 0, n, /beacon/.test(n) ? N : E]], { p: 1.6 }) : await art(n, 48);
      q.img(p, x - p.width / 2, y + 66 - p.height);
      q.text(t, x, y + 74, { align: 'center' });
    }
    done('salvage', q);
  }
  {
    // the middle of the valley from the air, made four times too big and then smaller, so that it isn't all specks
    const p = shoot(D.site.air.map(([x, y, z, ...b]) => [x - 20, y - 40, z - 20, ...b]), { p: 1.16 });
    const w = Math.round(p.width / 4);
    const h = Math.round(p.height / 4);
    const q = sheet(484, h - 18);
    q.g.imageSmoothingEnabled = true;
    q.g.imageSmoothingQuality = 'high';
    // without what's under and behind it in the world it was put together in
    const x0 = Math.round(242 - w / 2);
    const at = (...b) => p.at(...b).map((v, i) => v / 4 + [x0, -26][i]);
    q.g.save();
    q.g.beginPath();
    for (const c of [at(-20, -40, 28), at(28, -40, 28), at(28, -40, -20)]) q.g.lineTo(...c);
    for (const c of [at(28, -19, -20), at(-20, -24, -20), at(-20, -19, 28)]) q.g.lineTo(...c);
    q.g.clip();
    q.g.drawImage(p, x0, -26, w, h);
    q.g.restore();
    done('lake', q);
  }
  /** A place, with a number at each thing in it and what they are underneath. marks: [name, x, y, z] */
  const tour = (file, p, marks, { cols = 2 } = {}) => {
    const rows = Math.ceil(marks.length / cols);
    const q = sheet(484, p.height + 22 + rows * 17);
    const x = Math.round(242 - p.width / 2);
    q.img(p, x, 8);
    marks.forEach(([t, ...pt], i) => {
      const tag = (X, Y) => {
        const w = i > 8 ? 9 : 7;
        q.rect(X - w - 1, Y - 8, 2 * w + 2, 16, '#fbf3de');
        q.rect(X - w, Y - 7, 2 * w, 14, RED);
        q.text(String(i + 1), X + 1, Y - 5, { col: '#fbf3de', align: 'center' });
      };
      const [u, v] = p.at(...pt);
      tag(x + u, 8 + v);
      const X = 16 + ((i / rows) | 0) * (468 / cols);
      const Y = p.height + 24 + (i % rows) * 17;
      tag(X, Y);
      q.text(t, X + 15, Y - 5);
    });
    done(file, q);
  };
  const off = (o0, list) => list.map(([t, x, y, z]) => [t, x - o0[0], y - o0[1], z - o0[2]]);
  tour(
    'house',
    shoot(D.site.outside, { p: 0.76, tilt: 28 }),
    off(
      [-9, 56, -34],
      [
        ['the front door', 0.5, 59.2, -19],
        ['the chest from the plane', 2.5, 58.6, -18],
        ['the rain barrel', 3.5, 58.2, -17],
        ['the beacon deck', 7, 62.3, -22],
        ['the loft, behind this window', 0.5, 64, -19],
        ['firewood and tools', -3, 58.8, -18],
      ],
    ),
  );
  // the front wall and all that's over your head taken away, so that nothing is hidden
  tour(
    'inside',
    shoot(
      D.site.inside.filter(([x, y, z]) => (z === 12 ? y < 1 || (x === 5 && y < 3) : y < 3 || z < 2)),
      { p: 1.25, yaw: 0, tilt: 58 },
    ),
    off(
      [-5, 57, -32],
      [
        ['front door', 0.5, 60.6, -19.5],
        ['ladder, and hatch to the cellar', 2.5, 58.6, -20.3],
        ['computer, screen and keyboard', 2.7, 59.3, -24.3],
        ['disk drive', 3.6, 59.5, -23.5],
        ['Fabricator', 3.6, 59.5, -22.5],
        ['chip tester', 3.6, 59.5, -21.5],
        ['your own chest, and a crate', 3.7, 58.8, -26],
        ['stools', -2.6, 58.8, -21],
        ['oven', -2.6, 58.5, -23.5],
        ['heating stove', -2.6, 58.5, -24.5],
        ['stove', -2.6, 58.5, -25.5],
        ['counter', -2.6, 58.5, -26.5],
        ['food chest', -2.6, 58.5, -27.5],
        ['table', 0, 58.9, -26.5],
        ['temperature dials and displays', 1, 59.5, -31],
        ['beacon and house light', 3.8, 59.5, -31],
      ],
    ),
  );
  tour(
    'cellar',
    shoot(
      D.site.cellar.filter(([x, y, z]) => z < 10 && !(x === 22 && y > 1 && z > 3 && z < 7)),
      { p: 0.88, yaw: 0, tilt: 58 },
    ),
    off(
      [-14, 49, -29],
      [
        ['generator', 5.5, 51.8, -27.5],
        ['breaker', 6.5, 51.8, -27.5],
        ['battery', 7.5, 51.8, -27.5],
        ['chest of coal and cable', 7.6, 51, -25.5],
        ['furnaces', 7.6, 51, -23.5],
        ['anvil and crafting table', 6.9, 51, -20.5],
        ['chest for what you make', 5, 51, -20.5],
        ['ladder', 2.5, 51.5, -20.5],
        ['house tank', -7.6, 51.5, -25.5],
        ['pump', -10.5, 51.4, -23.5],
      ],
    ),
  );
  {
    const { paint } = await mod('maps');
    const m = D.site.map;
    const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
    const ids = Uint16Array.from(m.ids, i => En.B[m.names[i]]);
    const { c } = paint({ ...m, ids: b64(ids), high: b64(Uint8Array.from(m.high)) }, 4, m.w / m.h);
    const q = sheet(484, c.height + 16);
    q.img(c, 242 - c.width / 2, 8);
    done('valley', q);
  }
  return out;
};
