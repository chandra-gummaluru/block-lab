// The books of a world, as they're read in the game: with one in your hand, or with the B key when you have one on
// you (where there are no bookshelves, B reads them all). The server sends a chapter only to someone who may read it
// (blocklab/books.py), so a sealed one is just its tab and the day it opens.
import { G } from './state.js';
import { ITEMS, hooks } from './engine.js';
import { net, send } from './net.js';
import { toast } from './ui.js';
import { bigWindow } from './mods.js';
import { makeBook } from './book.js';
import { usableSlots } from './inventory.js';

const esc = t => t.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

function inline(t) {
  return esc(t)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[^\w*])\*([^*\s][^*]*)\*/g, '$1<i>$2</i>');
}

/** The Markdown the books use: # headings, paragraphs, - lists, - [ ] checklists, 1. lists, | tables |,
 *  ![caption](picture.png), ``` code blocks ```, > notes, and `code`, *italics* and **bold** inside text. */
function markdown(src, asset) {
  const lines = src.replace(/\r/g, '').split('\n');
  const out = [];
  let i = 0;
  const para = [];
  const flush = () => {
    if (para.length) {
      out.push(`<p>${inline(para.join(' '))}</p>`);
      para.length = 0;
    }
  };
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) {
      flush();
      i++;
      continue;
    }
    let m;
    if (l.startsWith('```')) {
      flush();
      const code = [];
      i++;
      while (i < lines.length && !lines[i].startsWith('```')) code.push(lines[i++]);
      i++;
      out.push(`<pre class="bkCode">${esc(code.join('\n'))}</pre>`);
      continue;
    }
    if ((m = l.match(/^(#{1,4})\s+(.*)/))) {
      flush();
      const n = m[1].length;
      out.push(`<h${n + 1}>${inline(m[2])}</h${n + 1}>`);
      i++;
      continue;
    }
    if ((m = l.match(/^!\[([^\]]*)\]\(([^)]+)\)/))) {
      flush();
      out.push(
        `<figure><img src="${esc(asset(m[2]))}" alt="${esc(m[1])}">${m[1] ? `<figcaption>${inline(m[1])}</figcaption>` : ''}</figure>`,
      );
      i++;
      continue;
    }
    if (l.startsWith('|')) {
      flush();
      const rows = [];
      while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++]);
      const cells = r =>
        r
          .trim()
          .replace(/^\||\|$/g, '')
          .split('|')
          .map(c => c.trim());
      const head = cells(rows[0]);
      const body = rows.slice(rows[1] && /^\|[\s:|-]+\|?$/.test(rows[1]) ? 2 : 1).map(cells);
      // a cell can be a small picture
      const cell = c => {
        const p = c.match(/^!\[([^\]]*)\]\(([^)]+)\)$/);
        return p ? `<img src="${esc(asset(p[2]))}" alt="${esc(p[1])}">` : inline(c);
      };
      out.push(
        `<table><thead><tr>${head.map(c => `<th>${inline(c)}</th>`).join('')}</tr></thead><tbody>` +
          body.map(r => `<tr>${r.map(c => `<td>${cell(c)}</td>`).join('')}</tr>`).join('') +
          '</tbody></table>',
      );
      continue;
    }
    if (l.startsWith('>')) {
      flush();
      const note = [];
      while (i < lines.length && lines[i].startsWith('>')) note.push(lines[i++].replace(/^>\s?/, ''));
      out.push(`<div class="bkNote">${inline(note.join(' '))}</div>`);
      continue;
    }
    if (/^\s*(- |\d+\. )/.test(l)) {
      flush();
      const ordered = /^\s*\d+\./.test(l);
      const items = [];
      while (i < lines.length && (/^\s*(- |\d+\. )/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
        const x = lines[i++];
        if (/^\s*(- |\d+\. )/.test(x)) items.push(x.replace(/^\s*(- |\d+\. )/, ''));
        else items[items.length - 1] += ' ' + x.trim();
      }
      const check = items.every(x => x.startsWith('[ ] '));
      out.push(
        `<${ordered ? 'ol' : 'ul'}${check ? ' class="bkCheck"' : ''}>` +
          items
            .map(x =>
              check ? `<li><label><input type="checkbox"> ${inline(x.slice(4))}</label></li>` : `<li>${inline(x)}</li>`,
            )
            .join('') +
          `</${ordered ? 'ol' : 'ul'}>`,
      );
      continue;
    }
    para.push(l.trim());
    i++;
  }
  flush();
  return out.join('\n');
}

// covers, and chapters' tabs, one colour after another: maroon, pine, navy, ochre, plum, slate green, charcoal
// (books.py: COLORS)
export const COVERS = ['#6e2b2d', '#34503a', '#33435e', '#8a6a35', '#573a52', '#3d5a5c', '#4a4540'];

export const leather = c =>
  '#' +
  [1, 3, 5]
    .map(i =>
      Math.round(parseInt(c.slice(i, i + 2), 16) * 0.42 + 14)
        .toString(16)
        .padStart(2, '0'),
    )
    .join('');

/** What makeBook shows for a chapter: its title in two parts ("Lab 3" over "Monitoring the Weather") and its text. */
export function chapterView(text, pictures) {
  const [first, ...rest] = text.replace(/^\s+/, '').split('\n');
  const title = first.replace(/^#+\s*/, '');
  const m = title.match(/^(\w+ \d+):\s*(.+)$/);
  return { over: m ? m[1] : '', title: m ? m[2] : title, html: markdown(rest.join('\n'), f => pictures[f] || '') };
}

let book = null;
let at = {};
export const readBook = (id, chapter) =>
  send({ t: 'book?', ...(id ? { book: id } : {}), ...(chapter ? { chapter } : {}) });

export function showBook(d) {
  if (!d.books.length) {
    toast(d.message, 3000);
    if (book?.open) book.close();
    return;
  }
  if (!book?.open) {
    if (G.state !== 'playing') return;
    book = makeBook(bigWindow('', 'Book', 'bookWin'));
  }
  const n = d.chapters.findIndex(c => c.id === d.chapter);
  const c = d.chapters[n];
  const sealed = d.text === undefined;
  at = { book: d.book, chapter: d.chapter };
  const when = c.when ? `Opens ${c.when}` : 'Not open yet';
  // one volume of several, and what else they have with them
  const alone = d.apart && d.volumes;
  const mine = d.apart ? carried() : [];
  book.show({
    id: `${d.book}/${c.id}`,
    cover: leather(alone ? COVERS[n % COVERS.length] : d.color),
    ...(sealed ? { over: d.title, title: c.short, html: '', sealed: when } : chapterView(d.text, d.pictures)),
    tabs:
      d.chapters.length > 1 && !alone
        ? d.chapters.map((x, i) => ({
            label: x.short,
            color: COVERS[i % COVERS.length],
            on: i === n,
            sealed: !x.open,
            fn: () => readBook(d.book, x.id),
          }))
        : [],
    shelf: d.apart
      ? mine.length > 1
        ? mine.map(it => ({
            label: it.display.replace(/^(\w+ \d+):.*/, '$1'),
            color: leather(it.color),
            on: it.read[0] === d.book && (!it.read[1] || it.read[1] === d.chapter),
            fn: () => readBook(...it.read),
          }))
        : []
      : d.books.length > 1
        ? d.books.map(b => ({ label: b.title, color: leather(b.color), on: b.id === d.book, fn: () => readBook(b.id) }))
        : [],
    note: d.staff && !c.open ? `Students can't read this yet.${c.when ? ` ${when}.` : ''}` : '',
  });
}

/** Something opened or closed: whoever is reading sees it as it is now. */
export const bookChanged = () => {
  if (book?.open) readBook(at.book, at.chapter);
  else at = {};
};

/** A book to keep, put in the first slot that's free. (Without one, the B key still reads it.) */
export function takeBook(d) {
  if (!ITEMS.book || G.inv.some(s => s?.book === d.book)) return;
  const i = usableSlots().find(k => !G.inv[k]);
  if (i === undefined) return;
  G.inv[i] = { item: 'book', count: 1, book: d.book, title: d.title };
  G.invDirty = true;
}

hooks.readBook = readBook;

/** The books they have on them, each once. */
const carried = () =>
  [...new Set([G.inv[G.selected], ...G.inv, G.equip?.left].filter(s => s && ITEMS[s.item]?.read).map(s => s.item))].map(
    n => ITEMS[n],
  );

function pressB() {
  const mine = carried();
  const it =
    mine.find(m => m.name === G.inv[G.selected]?.item) ||
    mine.find(m => m.read[0] === at.book && (!m.read[1] || m.read[1] === at.chapter)) ||
    mine[0];
  if (it) readBook(...it.read);
  else send({ t: 'book?', key: true, ...at });
}

// where you were, or (when a chapter has opened since) the newest one
addEventListener('keydown', e => {
  if (e.code === 'KeyB' && G.state === 'playing' && !e.repeat && net.ws && hooks.may('book')) pressB();
});

/** Another world: its own books. */
export const otherBooks = () => {
  at = {};
};
