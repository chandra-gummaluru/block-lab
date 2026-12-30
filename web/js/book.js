// A book to read: an open book with two facing pages that turn. Any mod can open one with api.book() (see mods.js).
// The text is laid out once in columns the size of a page; each page shows one column of it.
// Everything is drawn on a grid of PX-sized squares, like the rest of the game: no smooth shading, no round corners.
const PX = 3;

/** A small picture from rows of characters, as an image URL. */
function pix(rows, pal) {
  const w = Math.max(...rows.map(r => r.length));
  let out = '';
  rows.forEach((r, y) =>
    [...r].forEach((c, x) => {
      if (pal[c]) out += `<rect x="${x}" y="${y}" width="1" height="1" fill="${pal[c]}"/>`;
    }),
  );
  return `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w * PX}" height="${rows.length * PX}" viewBox="0 0 ${w} ${rows.length}" shape-rendering="crispEdges">${out}</svg>`)}")`;
}

/** A tile of n x n squares, each one of a few shades (the same every time). */
function grain(n, shades, seed) {
  const c = document.createElement('canvas');
  c.width = c.height = n;
  const g = c.getContext('2d');
  let a = seed;
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      a = (Math.imul(a ^ (a >>> 15), 2246822519) + 1013904223) | 0;
      const r = ((a >>> 8) % 1000) / 1000;
      let t = 0;
      for (const [col, p] of shades) {
        t += p;
        if (r < t) {
          g.fillStyle = col;
          g.fillRect(x, y, 1, 1);
          break;
        }
      }
    }
  return `url(${c.toDataURL()})`;
}

const ARROW = ['..#..', '.##..', '#####', '#####', '.##..', '..#..'];
const CROSS = ['#...#', '##.##', '.###.', '##.##', '#...#'];
const TICK = ['......#', '.....##', '#...##.', '##.##..', '.###...', '..#....'];
const LOCK = ['.###.', '#...#', '#...#', '#####', '##o##', '#####'];

const FLOURISH = [
  '......#......',
  '.....###.....',
  '#...#####...#',
  '###..###..###',
  '#...#####...#',
  '.....###.....',
  '......#......',
];

const flip = rows => rows.map(r => [...r].reverse().join(''));
// hard-edged strips of shade along a side
const bands = (side, list) =>
  `linear-gradient(to ${side},${list.map(([c, a, b]) => `${c} ${a * PX}px ${b * PX}px`).join(',')},transparent ${list.at(-1)[2] * PX}px)`;
const shade = a => `rgba(74,46,14,${a})`;

const CSS = () => `
@font-face{font-family:VT323;font-display:block;src:url(${new URL('../vendor/fonts/vt323-latin-400-normal.woff2', import.meta.url)}) format('woff2')}
.modPanel.modWindow.bookWin{width:auto;height:auto;background:none;box-shadow:none;margin:0;overflow:visible;display:block;text-shadow:none}
.modPanel.modWindow.bookWin .modPanelHead{display:none}.modPanel.modWindow.bookWin .modPanelBody{padding:0;overflow:visible}
.bookWin button{background:none;box-shadow:none;text-shadow:none;filter:none;border:0;border-radius:0;margin:0;padding:0;color:inherit;font:inherit;cursor:pointer;min-height:0}
.bookWin button:hover,.bookWin button:active{background:none;box-shadow:none;filter:none}
.bookWin button:focus-visible{outline:3px solid #e3b448;outline-offset:0}
.book{--leather:#6b3a2a;--title:"Pixelify Sans",VT323,monospace;--body:VT323,"Pixelify Sans",monospace;position:relative;padding:15px 18px 21px;color:#33261a;perspective:2600px;image-rendering:pixelated;
  background:${bands('bottom', [['rgba(255,255,255,.16)', 0, 1]])},${grain(
    16,
    [
      ['rgba(0,0,0,.2)', 0.16],
      ['rgba(0,0,0,.1)', 0.24],
      ['rgba(255,255,255,.07)', 0.14],
    ],
    77,
  )} 0 0/${16 * PX}px,var(--leather);
  box-shadow:0 -3px 0 #17100b,0 3px 0 #17100b,-3px 0 0 #17100b,3px 0 0 #17100b,inset 0 -6px 0 rgba(0,0,0,.35),inset 6px 0 0 rgba(255,255,255,.06),inset -6px 0 0 rgba(0,0,0,.2),9px 9px 0 3px rgba(0,0,0,.35)}
.book::before,.book::after{content:"";position:absolute;pointer-events:none;width:18px;height:18px;background:${pix(['#.....', '##....', '###...', '####..', '#####.', '######'], { '#': '#d9a93c' })} no-repeat}
.book::before{left:0;bottom:0}.book::after{right:0;bottom:0;transform:scaleX(-1)}
.bookPages{position:relative;display:flex;transform-style:preserve-3d;box-shadow:0 3px 0 #b49b69,0 6px 0 #e0cf9f,0 9px 0 #a88e5c,-3px 3px 0 #d3c08e,3px 3px 0 #d3c08e,-3px 6px 0 #a88e5c,3px 6px 0 #a88e5c}
.bookPage{position:relative;overflow:hidden;background:${grain(
  32,
  [
    ['#e8dab0', 0.08],
    ['#ecdfba', 0.16],
    ['#f3e8c8', 0.1],
  ],
  5,
)} 0 0/${32 * PX}px,#efe3bf}
.bookPage::after{content:"";position:absolute;inset:0;pointer-events:none}
.bookPage.left::after{background:${bands('left', [
  [shade(0.5), 0, 1],
  [shade(0.34), 1, 3],
  [shade(0.2), 3, 6],
  [shade(0.09), 6, 11],
])},${bands('right', [[shade(0.16), 0, 1]])},${bands('top', [[shade(0.16), 0, 1]])}}
.bookPage.right::after{background:${bands('right', [
  [shade(0.5), 0, 1],
  [shade(0.34), 1, 3],
  [shade(0.2), 3, 6],
  [shade(0.09), 6, 11],
])},${bands('left', [[shade(0.16), 0, 1]])},${bands('top', [[shade(0.16), 0, 1]])}}
.bookClip{position:absolute;overflow:hidden;user-select:text;-webkit-user-select:text}
.bookNum{position:absolute;bottom:15px;left:0;right:0;text-align:center;font:20px/1 var(--body);color:#7d6236}
.bookHead{position:absolute;top:15px;left:0;right:0;text-align:center;font:18px/1 var(--body);color:#7d6236}
.bookWin button.bookTurn{position:absolute;bottom:24px;width:45px;height:42px;z-index:3;background:${pix(flip(ARROW), { '#': '#8a6a3c' })} center no-repeat}
.bookWin button.bookTurn.prev{left:21px;background-image:${pix(ARROW, { '#': '#8a6a3c' })}}.bookWin button.bookTurn.next{right:21px}.bookWin .bookTurn[hidden]{display:none}
.bookWin button.bookTurn.next:hover{background:${pix(flip(ARROW), { '#': '#3d2a12' })} center no-repeat}.bookWin button.bookTurn.prev:hover{background:${pix(ARROW, { '#': '#3d2a12' })} center no-repeat}
.bookLeaf{position:absolute;top:0;transform-style:preserve-3d;z-index:4}
.bookLeaf .bookPage{position:absolute;inset:0;backface-visibility:hidden;-webkit-backface-visibility:hidden}
.bookLeaf .back{transform:rotateY(180deg)}
.bookTabs{position:absolute;left:100%;top:36px;display:flex;flex-direction:column;gap:9px;z-index:-1}
.bookWin .bookTabs button,.bookWin .bookTabs button:hover{height:36px;padding:0 24px 0 12px;text-align:left;font:22px/33px var(--body);color:#fff8e6;background:var(--c);white-space:nowrap;text-shadow:${PX}px ${PX}px 0 rgba(0,0,0,.35);
  box-shadow:inset 6px 0 0 rgba(0,0,0,.3),inset 0 3px 0 rgba(255,255,255,.22),inset 0 -6px 0 rgba(0,0,0,.22);filter:brightness(.7);
  clip-path:polygon(0 0,100% 0,100% 3px,calc(100% - 3px) 3px,calc(100% - 3px) 9px,calc(100% - 6px) 9px,calc(100% - 6px) 15px,calc(100% - 9px) 15px,calc(100% - 9px) 21px,calc(100% - 6px) 21px,calc(100% - 6px) 27px,calc(100% - 3px) 27px,calc(100% - 3px) 33px,100% 33px,100% 100%,0 100%)}
.bookWin .bookTabs button:hover{filter:brightness(.9)}
.bookWin .bookTabs button.on{padding-left:24px;filter:none}
.bookWin button.bookX,.bookWin button.bookX:hover{position:absolute;right:-15px;top:-15px;width:36px;height:36px;z-index:6;background:${pix(CROSS, { '#': '#ffe9d2' })} center no-repeat,#b03a2c;box-shadow:0 0 0 3px #17100b,inset 3px 3px 0 rgba(255,255,255,.28),inset -3px -3px 0 rgba(0,0,0,.35)}
.bookWin button.bookX:hover{filter:brightness(1.2)}
.bookWin .bookTabs button.sealed{color:#d8ceb8}.bookWin .bookTabs button.sealed::after{content:"";display:inline-block;width:15px;height:18px;margin-left:9px;background:${pix(LOCK, { '#': '#d8ceb8', o: '#3d2a12' })} no-repeat}
.bookFront .bookLock{height:66px;margin:6% 0 18px;background:${pix(LOCK, { '#': '#8a6a3c', o: '#3d2a12' })} center/54px no-repeat;image-rendering:pixelated}
.bookShelf{position:absolute;left:18px;bottom:calc(100% + 3px);display:flex;gap:6px}.bookShelf:empty{display:none}
.bookWin .bookShelf button,.bookWin .bookShelf button:hover{height:33px;padding:0 12px;font:22px/33px var(--body);color:#fff8e6;background:var(--c);white-space:nowrap;box-shadow:0 0 0 3px #17100b,inset 0 3px 0 rgba(255,255,255,.16);filter:brightness(.75)}
.bookWin .bookShelf button:hover{filter:brightness(1)}.bookWin .bookShelf button.on{filter:brightness(1.25)}
.bookNote{position:absolute;top:calc(100% + 18px);left:50%;transform:translateX(-50%);width:max-content;max-width:92%;background:#f3e58f;color:#4a4018;padding:6px 15px;font:19px/1.1 var(--body);box-shadow:0 0 0 3px #17100b,inset 0 -3px 0 rgba(0,0,0,.14)}
.bookFlow{column-fill:auto;font:var(--size)/1.18 var(--body);color:#33261a;overflow-wrap:break-word;orphans:2;widows:2;font-synthesis:weight;font-variant-ligatures:none}
.bookFlow p{margin:0 0 .6em;color:inherit;text-shadow:none}
.bookFlow p:has(+ul),.bookFlow p:has(+ol),.bookFlow p:has(+table),.bookFlow p:has(+figure){break-after:avoid}
.bookFlow b{font-weight:700;color:#5c2015}.bookFlow i{font-style:normal;color:#8c3a28}
.bookFlow h3{clear:left;font:600 24px/1.1 var(--title);color:#7a2a1a;margin:.9em 0 .45em;padding-bottom:6px;border-bottom:3px solid #cdb27a;break-after:avoid;text-shadow:none}
.bookFlow h4,.bookFlow h5{font:600 20px/1.15 var(--title);color:#4c3420;margin:.8em 0 .25em;break-after:avoid;text-shadow:none}
.bookFlow ul,.bookFlow ol{margin:.2em 0 .7em;padding-left:27px}.bookFlow li{margin:.14em 0;break-inside:avoid}.bookFlow ol li::marker{color:#a03522}
.bookFlow ul{list-style:none;padding-left:0}.bookFlow ul:not(.bkCheck)>li{padding-left:24px;background:linear-gradient(#a03522,#a03522) 6px .42em/6px 6px no-repeat}
.bookFlow ul.bkCheck label{display:block;position:relative;padding-left:33px;min-height:23px;cursor:pointer}.bookFlow ul.bkCheck input{position:absolute;left:0;top:0}
.bookFlow input[type=checkbox]{appearance:none;width:21px;min-width:0;height:21px;min-height:0;box-sizing:border-box;align-self:start;margin:1px 0 0;padding:0;background:#f8f0d4;box-shadow:none;border:3px solid #6b4a26;border-radius:0;cursor:pointer}
.bookFlow input[type=checkbox]:checked::after{content:"";position:absolute;left:-3px;top:-6px;width:21px;height:18px;background:${pix(TICK, { '#': '#2450b8' })} no-repeat}
.bookFlow table{border-collapse:collapse;width:100%;margin:.3em 0 .8em;font-size:.92em;line-height:1.12}
.bookFlow table.tight{font-size:.8em}.bookFlow table.tight th{font-size:14px}.bookFlow table.tight :is(td,th){padding-right:6px}.bookFlow table.tight td{overflow-wrap:anywhere}.bookFlow table.tight code{white-space:nowrap;overflow-wrap:normal}
.bookFlow tr{break-inside:avoid}.bookFlow thead,.bookFlow thead tr{break-after:avoid}.bookFlow tbody tr:first-child{break-before:avoid}.bookFlow th,.bookFlow td{padding:5px 9px 5px 0;text-align:left;vertical-align:top;border-bottom:3px solid #dcc794}
.bookFlow th{font:600 16px/1.2 var(--title);color:#7a2a1a;border-bottom-color:#b0905a}
.bookFlow code{font:inherit;color:#234a8f;background:#e0d0a0;padding:0 3px}
.bookFlow pre{font:.9em/1.12 var(--body);background:#e4d5a8;border-left:6px solid #b0905a;padding:9px 12px;margin:.3em 0 .8em;white-space:pre-wrap;color:inherit}
.bookFlow figure{margin:.5em 0 .8em;text-align:center;break-inside:avoid}
.bookFlow figure img{box-sizing:content-box;max-width:none;background:#fffaf0;padding:0;border:3px solid #8a6a3c;box-shadow:3px 3px 0 #cdb27a}
.bookFlow figure img{cursor:zoom-in}
.bookLarge{position:fixed;inset:0;z-index:50;display:grid;place-items:center;background:rgba(10,8,14,.75);cursor:zoom-out}.bookLarge img{background:#fffaf0;border:6px solid #8a6a3c;box-shadow:0 0 0 3px #17100b,9px 9px 0 3px rgba(0,0,0,.4)}
.bookFlow td img{display:block;margin:1px 6px 3px 0}
.bookFlow figcaption{font-size:.9em;line-height:1.1;color:#6a5334;margin-top:8px}
.bookFlow .bkNote{border:3px solid #b5563f;border-left-width:9px;padding:6px 12px;margin:.3em 0 .8em;background:#ecd5ae;break-inside:avoid}
.bookFront{break-after:column;text-align:center;height:var(--h);display:flex;flex-direction:column}
.bookFront .over{font:26px/1 var(--body);color:#8a6a3c;margin-top:14%}
.bookFront h2{font:700 42px/1.05 var(--title);color:#7a2a1a;margin:.25em 0 .4em;text-shadow:3px 3px 0 #d8c08a}
.bookFront .rule{height:21px;background:${pix(FLOURISH, { '#': '#b0905a' })} center no-repeat;margin:0 0 9%}
.bookFront .toc{text-align:left;margin:0 6%;display:grid;gap:3px}
.bookWin .bookFront .toc button{display:flex;align-items:baseline;gap:9px;width:100%;text-align:left;font:var(--size)/1.25 var(--body);color:#4c3420}
.bookWin .bookFront.many .toc{gap:0;margin:0 3%}.bookWin .bookFront.many .toc button{font:var(--tocSize)/var(--tocLine) var(--body)}.bookFront.many .rule{height:9px;background:none;margin:0}.bookFront.many .over:empty{margin:0}.bookFront.many h2{margin:0 0 .15em}      /* a long list of contents still goes on the one page */
.bookWin .bookFront .toc button:hover{color:#b03a2c}
.bookFront .toc i{flex:1;height:3px;background:repeating-linear-gradient(90deg,#b79c6c 0 3px,transparent 3px 9px)}
.bookFirst>p:first-of-type::first-letter{float:left;font:700 54px/.76 var(--title);color:#a03522;padding:3px 9px 0 0}
@media (max-width:1100px){.bookTabs{left:18px;top:auto;bottom:100%;flex-direction:row;gap:6px}.bookWin .bookTabs button,.bookWin .bookTabs button:hover{padding:0 9px;clip-path:none}.bookWin .bookTabs button.on{padding:0 15px}.bookShelf{bottom:auto;top:calc(100% + 12px)}}
`;

const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const PAD = { x: 38, top: 44, bottom: 46 };
const GAP = 60;
const sizes = new Map(); // picture URL -> its [width, height]
const kept = new Map(); // book id -> the page it was left open at

const ticks = id => {
  try {
    return JSON.parse(localStorage.getItem(`blocklab.book.${id}`)) || {};
  } catch {
    return {};
  }
};

const saveTicks = (id, t) => {
  try {
    localStorage.setItem(`blocklab.book.${id}`, JSON.stringify(t));
  } catch {
    /* private window: they last until it closes */
  }
};

/** win: a window from mods.js. opts: { id, title, over (a line above the title), html, cover (the leather's colour),
 *  tabs: [{ label, color, on, sealed, fn }] (its chapters), shelf: the same for other books, sealed (when it opens, instead of a text), note (a slip of paper under the book) }. Returns { show(opts), get open() }. */
export function makeBook(win) {
  if (!document.getElementById('bookCss')) {
    const st = document.createElement('style');
    st.id = 'bookCss';
    st.textContent = CSS();
    document.head.appendChild(st);
  }
  let o = {};
  let at = 0;
  let pages = 1;
  let W = 0;
  let H = 0;
  let two = true;
  let turning = null;
  let marks = {};
  const root = document.createElement('div');
  root.className = 'book';
  root.innerHTML =
    '<div class="bookShelf"></div><div class="bookTabs"></div><div class="bookPages"></div><button class="bookTurn prev" aria-label="Previous page"></button><button class="bookTurn next" aria-label="Next page"></button><button class="bookX" aria-label="Close the book" title="Close (Esc)"></button><div class="bookNote" hidden></div>';
  win.el.replaceChildren(root);
  const q = s => root.querySelector(s);
  const box = win.el.closest('.modWindow');
  q('.bookX').onclick = () => win.close();

  const flowHTML = () =>
    `<div class="bookFront"><div class="over">${esc(o.over || '')}</div><h2>${esc(o.title)}</h2><div class="rule"></div>${o.sealed ? `<div class="bookLock"></div><p>${esc(o.sealed)}</p>` : ''}<div class="toc"></div></div>${o.sealed ? '' : `<div class="bookFirst">${o.html}</div>`}`;
  function flow() {
    const f = document.createElement('div');
    f.className = 'bookFlow';
    f.lang = 'en';
    f.innerHTML = flowHTML();
    fitPictures(f);
    f.querySelectorAll('table').forEach((t, k) => t.classList.toggle('tight', !!tight[k]));
    f.style.cssText = `--h:${H}px;--size:${textSize()}px;width:${W}px;height:${H}px;column-width:${W}px;column-gap:${GAP}px`;
    return f;
  }
  /** Letters whose squares land on the screen's own pixels are sharp: a size near 21 that does that here, if there is one. */
  const textSize = () => [2, 3, 4].map(k => (k * 16) / devicePixelRatio).find(v => v >= 19 && v <= 22) || 21;
  /** Pictures are pixel art too: whole multiples of their own size keep them sharp. One too large for the page is made to fit it. */
  function fitPictures(f) {
    for (const img of f.querySelectorAll('img')) {
      const n = sizes.get(img.getAttribute('src'));
      if (!n) continue;
      // a small one, in a table
      if (img.closest('td')) {
        const k = n[0] > 12 ? 2 : 3;
        img.style.cssText = `width:${n[0] * k}px;height:${n[1] * k}px;image-rendering:pixelated`;
        continue;
      }
      const most = Math.min((W - 6) / n[0], (H * 0.82) / n[1]);
      const k = [3, 2, 1].map(v => v / devicePixelRatio).find(v => v <= most && v >= most * 0.5);
      img.style.width = `${Math.floor(n[0] * (k || most))}px`;
      img.style.height = `${Math.floor(n[1] * (k || most))}px`;
      img.style.imageRendering = k ? 'pixelated' : 'auto';
    }
  }
  // many: how high a line of a long list of contents can be; tight: the tables too wide for a page at the usual size
  let toc = [];
  let many = 0;
  let tight = [];
  /** A picture on its own, as large as the window allows (whole multiples of its size, if any fit). Any key or click puts it back. */
  let large = null;
  function enlarge(m) {
    const [w, h] = sizes.get(m.getAttribute('src')) || [m.naturalWidth, m.naturalHeight];
    const most = Math.min((innerWidth - 60) / w, (innerHeight - 60) / h);
    const k = [4, 3, 2, 1].map(v => v / devicePixelRatio).find(v => v <= most && v >= most * 0.6);
    large = document.createElement('div');
    large.className = 'bookLarge';
    const i = new Image();
    i.src = m.src;
    i.alt = m.alt;
    i.style.cssText = `width:${Math.floor(w * (k || most))}px;image-rendering:${k ? 'pixelated' : 'auto'}`;
    large.appendChild(i);
    large.onclick = shrink;
    document.body.appendChild(large);
    box.focus();
  }
  function shrink() {
    large?.remove();
    large = null;
    box.focus();
  }
  box.addEventListener(
    'keydown',
    e => {
      if (large) {
        e.preventDefault();
        e.stopImmediatePropagation();
        shrink();
      }
    },
    true,
  );
  /** One page: column i of the text, with its number. */
  function page(i, side) {
    const p = document.createElement('div');
    p.className = `bookPage ${side}`;
    p.style.cssText = `width:${W + 2 * PAD.x}px;height:${H + PAD.top + PAD.bottom}px`;
    if (i >= pages) return p;
    const clip = document.createElement('div');
    clip.className = 'bookClip';
    clip.style.cssText = `left:${PAD.x}px;top:${PAD.top}px;width:${W}px;height:${H}px`;
    const f = flow();
    f.style.transform = `translateX(${-i * (W + GAP)}px)`;
    clip.appendChild(f);
    p.appendChild(clip);
    if (many) {
      const front = f.querySelector('.bookFront');
      front.classList.add('many');
      front.style.cssText = `--tocLine:${many}px;--tocSize:${Math.min(textSize(), many >= 21 ? 20 : many >= 17 ? 16 : many - 1)}px`;
    }
    f.querySelector('.toc').append(
      ...toc.map(([t, n]) => {
        const b = document.createElement('button');
        b.innerHTML = `<span>${esc(t)}</span><i></i><span>${n}</span>`;
        b.onclick = () => go(n);
        if (i) b.tabIndex = -1;
        return b;
      }),
    );
    f.querySelectorAll('input[type=checkbox]').forEach((c, k) => {
      c.checked = !!marks[k];
      c.onchange = () => {
        marks[k] = c.checked;
        saveTicks(o.id, marks);
      };
    });
    f.querySelectorAll('img').forEach(m => {
      if (m.closest('td')) return;
      m.title = 'Click to see it larger';
      m.onclick = () => enlarge(m);
    });
    // tabbing to something on another page mustn't shift this one
    clip.addEventListener('scroll', () => {
      clip.scrollLeft = clip.scrollTop = 0;
    });
    if (i)
      p.insertAdjacentHTML(
        'beforeend',
        `<div class="bookHead">${esc(side === 'left' ? o.over || o.title : o.title)}</div><div class="bookNum">${i}</div>`,
      );
    return p;
  }
  const spread = i => (two ? [page(i, 'left'), page(i + 1, 'right')] : [page(i, 'right')]);
  function draw() {
    q('.bookPages').replaceChildren(...spread(at));
    q('.prev').hidden = at <= 0;
    q('.next').hidden = at + (two ? 2 : 1) >= pages;
    if (o.id !== undefined) kept.set(o.id, at);
    // what was clicked may have gone with its page
    if (win.open && (!document.activeElement || document.activeElement === document.body)) box.focus();
  }
  /** Lay the text out for the size of the window, count its pages and find its chapters. */
  function layout() {
    two = innerWidth >= 900;
    const tall = Math.min(innerHeight - (o.note ? 150 : 80) - (o.shelf?.length ? 60 : 0), 800);
    const wide = Math.min(
      (innerWidth - (innerWidth > 1100 ? (o.tabs?.some(t => t.sealed) ? 270 : 230) : 70)) / (two ? 2 : 1),
      tall * 0.76,
    );
    W = Math.floor(wide - 2 * PAD.x);
    H = Math.floor(tall - PAD.top - PAD.bottom);
    root.classList.toggle('one', !two);
    const probe = document.createElement('div');
    probe.style.cssText = `position:absolute;visibility:hidden;left:0;top:0;width:${W}px;height:${H}px;overflow:hidden`;
    tight = [];
    const f = flow();
    probe.appendChild(f);
    root.appendChild(probe);
    tight = [...f.querySelectorAll('table')].map(t => {
      const wide = [...t.getClientRects()].some(r => r.width > W + 1);
      t.classList.toggle('tight', wide);
      return wide;
    });
    pages = Math.max(1, Math.round((f.scrollWidth + GAP) / (W + GAP)));
    const x0 = f.getBoundingClientRect().left;
    toc = [...f.querySelectorAll('.bookFirst h3')].map(h => [
      h.textContent,
      Math.round((h.getBoundingClientRect().left - x0) / (W + GAP)),
    ]);
    const front = f.querySelector('.bookFront');
    const room = () =>
      H - (front.querySelector('.toc').getBoundingClientRect().top - front.getBoundingClientRect().top);
    many = 0;
    if (toc.length * (textSize() * 1.25 + 3) > room()) {
      front.classList.add('many');
      many = Math.min(26, Math.floor(room() / toc.length));
    }
    probe.remove();
    at = Math.max(0, Math.min(at, pages - 1));
    if (two) at -= at % 2;
    draw();
  }
  function go(n) {
    if (two) n -= n % 2;
    if (n === at || n < 0 || n >= pages || turning) return;
    const fwd = n > at;
    const from = at;
    const holder = q('.bookPages');
    if (matchMedia('(prefers-reduced-motion:reduce)').matches || !holder.animate || !two) {
      at = n;
      draw();
      return;
    }
    // the leaf that turns: on its front the page you were on, on its back the one you're turning to
    const leaf = document.createElement('div');
    const full = W + 2 * PAD.x;
    leaf.className = 'bookLeaf';
    leaf.style.cssText = `width:${full}px;height:100%;left:${fwd ? full : 0}px;transform-origin:${fwd ? 'left' : 'right'} center`;
    const front = page(fwd ? from + 1 : from, fwd ? 'right' : 'left');
    const back = page(fwd ? n : n + 1, fwd ? 'left' : 'right');
    back.classList.add('back');
    leaf.append(front, back);
    holder.replaceChildren(page(fwd ? from : n, 'left'), page(fwd ? n + 1 : from + 1, 'right'), leaf);
    box.focus();
    turning = leaf.animate([{ transform: 'rotateY(0deg)' }, { transform: `rotateY(${fwd ? -180 : 180}deg)` }], {
      duration: 480,
      easing: 'steps(9)',
    });
    const done = () => {
      if (!turning) return;
      turning = null;
      at = n;
      draw();
    };
    turning.onfinish = done;
    turning.oncancel = done;
  }
  const turn = d => go(at + d * (two ? 2 : 1));
  q('.prev').onclick = () => {
    turn(-1);
    box.focus();
  };
  q('.next').onclick = () => {
    turn(1);
    box.focus();
  };
  box.addEventListener('keydown', e => {
    const d = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[e.key];
    if (d) {
      e.preventDefault();
      turn(d);
    } else if (e.key === 'Home') go(0);
    else if (e.key === 'End') go(pages - 1);
  });
  let wheelAt = 0;
  root.addEventListener(
    'wheel',
    e => {
      e.preventDefault();
      if (performance.now() - wheelAt < 350 || Math.abs(e.deltaY) < 4) return;
      wheelAt = performance.now();
      turn(Math.sign(e.deltaY));
    },
    { passive: false },
  );
  const resized = () => {
    if (!win.open) {
      removeEventListener('resize', resized);
      return;
    }
    layout();
  };
  addEventListener('resize', resized);

  return {
    get open() {
      return win.open;
    },
    close: () => win.close(),
    show(opts) {
      if (turning) {
        const t = turning;
        turning = null;
        t.cancel();
      }
      o = { title: '', html: '', ...opts };
      at = kept.get(o.id) || 0;
      marks = ticks(o.id);
      root.style.setProperty('--leather', o.cover || '#6b3a2a');
      const tab = t => {
        const b = document.createElement('button');
        b.textContent = t.label;
        b.style.setProperty('--c', t.color || '#8c3a28');
        b.classList.toggle('on', !!t.on);
        b.classList.toggle('sealed', !!t.sealed);
        if (t.on) b.setAttribute('aria-current', 'true');
        b.onclick = () => {
          t.fn();
          box.focus();
        };
        return b;
      };
      q('.bookTabs').replaceChildren(...(o.tabs || []).map(tab));
      q('.bookShelf').replaceChildren(...(o.shelf || []).map(tab));
      q('.bookNote').textContent = o.note || '';
      q('.bookNote').hidden = !o.note;
      layout();
      // once more when the letters and pictures have arrived: both change where the pages break
      const shown = o;
      const holder = document.createElement('div');
      holder.innerHTML = o.html;
      const imgs = [...holder.querySelectorAll('img')];
      const fresh = imgs.filter(i => !sizes.has(i.getAttribute('src')));
      const fonts = ['21px VT323', '600 21px "Pixelify Sans"', '700 21px "Pixelify Sans"'];
      if (fresh.length || !fonts.every(x => document.fonts.check(x)))
        Promise.allSettled([
          ...fresh.map(i => i.decode().then(() => sizes.set(i.getAttribute('src'), [i.naturalWidth, i.naturalHeight]))),
          ...fonts.map(x => document.fonts.load(x)),
        ]).then(() => {
          if (o === shown && win.open) {
            if (turning) {
              const t = turning;
              turning = null;
              t.cancel();
            }
            layout();
          }
        });
    },
  };
}
