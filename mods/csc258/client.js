// The labs as something to work out (clues.py): the goals at the side of the screen, what things are (N), notes to read, the
// notebook (J) with what there is to answer and the notes they've read, and the locks on the cases.
import { chapterView } from '../../js/books.js';

const CSS = `
.clGoals{width:300px}.clGoals p{margin:0 0 9px;padding-left:22px;position:relative;line-height:1.3}.clGoals p:last-child{margin:0}
.clGoals p::before{content:"";position:absolute;left:2px;top:4px;width:9px;height:9px;box-shadow:0 0 0 2px currentColor;opacity:.75}
.clGoals p.ok{opacity:.55}.clGoals p.ok::before{background:#7fd087;color:#7fd087;opacity:1}
.clGoals small{display:block;opacity:.8;margin-top:2px}.clGoals p.key{padding:0;opacity:.7}.clGoals p.key::before{display:none}
.modWindow.clBook{width:min(940px,94vw);height:min(700px,92vh)}.clBook .modPanelBody{display:flex;padding:0;min-height:0;overflow:hidden}
.clSide{flex:0 0 250px;overflow-y:auto;padding:14px 12px;background:rgba(0,0,0,.22)}.clSide h4{margin:14px 0 5px;font-weight:normal;opacity:.75}.clSide h4:first-child{margin-top:0}
.clSide button{display:block;width:100%;text-align:left;margin:0 0 4px;padding:6px 9px;line-height:1.25;min-height:0}.clSide button[aria-current=true]{outline:2px solid #e3b448}
.clMain{flex:1;min-width:0;overflow-y:auto;padding:20px}
.clPaper{background:#efe4c4;color:#33261a;padding:24px 30px 28px;box-shadow:0 0 0 3px #a8966a,7px 7px 0 3px rgba(0,0,0,.3);font:22px/1.25 VT323,ui-monospace,monospace;text-shadow:none;max-width:640px;margin:0 auto}
.clPaper.tag{background:#e9edf2;color:#232b34;box-shadow:0 0 0 3px #7d8794,7px 7px 0 3px rgba(0,0,0,.3)}
.clPaper .of{opacity:.65;font-size:19px}.clPaper h2{font-size:28px;margin:0 0 12px;color:inherit;font-weight:normal}.clPaper p,.clPaper ul,.clPaper ol,.clPaper table{margin:0 0 12px}.clPaper ul,.clPaper ol{padding-left:24px}.clPaper li{margin-bottom:5px}
.clPaper code{background:rgba(0,0,0,.09);padding:0 4px;font:inherit;color:inherit}.clPaper table{border-collapse:collapse}.clPaper td,.clPaper th{border:1px solid rgba(0,0,0,.28);padding:3px 9px;text-align:left;vertical-align:top;font-weight:normal;color:inherit}.clPaper th{background:rgba(0,0,0,.07)}.clPaper th:empty{display:none}
.clPaper figure{margin:0 0 12px}.clPaper img{max-width:100%;image-rendering:pixelated}.clPaper figcaption{font-size:18px;opacity:.7}.clPaper i{opacity:.85}.clPaper p,.clPaper li,.clPaper td,.clPaper th,.clPaper b,.clPaper i,.clPaper div,.clPaper h2,.clPaper figcaption{font-family:inherit}
.clList{max-width:640px;margin:0 auto}.clList>div{margin:0 0 16px;padding:12px 14px;background:rgba(0,0,0,.2);line-height:1.35}.clList .ok{opacity:.6}.clList .ok::before{content:"✓ "}.clList small{display:block;opacity:.8;margin-top:3px}
.clList form{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:end;margin-top:10px}.clList label{display:block}.clList label span{display:block;margin-bottom:3px}.clList input{width:110px}.clList select{min-width:64px;font:inherit;padding:6px 8px;background:#1b1d23;color:inherit;border:0;box-shadow:0 0 0 2px #0c0b10}.clList .no{flex-basis:100%;color:#ffb3a1;margin:0}
.modWindow.clCase{width:min(560px,92vw);height:auto}.modWindow.clSheet{width:min(720px,94vw);height:auto;max-height:90vh}.clSheet .modPanelBody{padding:20px;overflow-y:auto}.clLock{text-align:center;padding:6px 0}.clLock .modButtons{justify-content:center}.clLock .card{max-width:420px;margin:0 auto 16px;padding:12px 16px;background:#efe4c4;color:#33261a;font:21px/1.25 VT323,ui-monospace,monospace;text-shadow:none;text-align:left}
.clKeys{display:flex;justify-content:center;gap:8px;margin:0 0 16px}.clKeys .gap{width:14px}
.clKeys button{width:42px;height:74px;padding:0;position:relative;min-height:0;font-size:20px;background:#2b2f36}.clKeys button::after{content:"";position:absolute;left:9px;right:9px;height:26px;bottom:7px;background:#9aa3ad;box-shadow:inset 0 -5px 0 rgba(0,0,0,.3)}.clKeys button[aria-pressed=true]::after{bottom:auto;top:7px;background:#e8c14a}
.clKeys input{width:42px;text-align:center;font-size:24px;padding:8px 0}
.clLock .say{min-height:1.4em;margin:12px 0 0}
@media(max-width:700px){.clSide{flex-basis:170px}.clGoals{width:220px}.clPaper{padding:16px}}`;

const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

export default function setup(api) {
  if (api.settings().story !== 'wired-to-survive-clues') return;
  if (!document.getElementById('clCss')) {
    const st = document.createElement('style');
    st.id = 'clCss';
    st.textContent = CSS;
    document.head.append(st);
  }

  // ----- the goals, at the side of the screen -----
  const panel = api.panel('Lab');
  panel.el.classList.add('clGoals');
  let hidden = false;
  let list = { lab: 0, labs: [], goals: [] };
  function draw() {
    if (!list.lab || hidden) return panel.hide();
    panel.setTitle(`Lab ${list.lab}: ${list.title}`);
    const open = list.goals.filter(g => !g.done);
    const done = list.goals.filter(g => g.done);
    panel.el.innerHTML =
      // what's behind them: only the last one, so that there's room for what's ahead
      done
        .slice(open.length ? -1 : -3)
        .map(g => `<p class="ok">${esc(g.text)}</p>`)
        .join('') +
      open
        .map(
          g =>
            `<p>${esc(g.text)}${g.note ? `<small>${esc(g.note)}</small>` : g.ask ? '<small>Write it in the notebook.</small>' : ''}</p>`,
        )
        .join('') +
      (open.length ? '' : '<p class="key">Everything is done.</p>') +
      '<p class="key">N: what you\'re looking at. J: notebook. L: hide this.</p>';
    panel.show();
  }
  api.net.on('goals', d => {
    list = d;
    draw();
    if (book?.win.open && book.at === null) api.net.send('notebook?');
  });
  api.net.on('ticked', d => api.toast(`Done: ${d.text}`, 5000));
  api.net.on('finished', d => {
    setTimeout(() => d.text && api.toast(d.text, 12000), 5200);
  });
  api.key('KeyL', () => ((hidden = !hidden), draw()), 'Labs: show or hide what there is to do');

  // ----- paper -----
  const paper = d => {
    const v = chapterView(`# \n${d.text}`, d.pictures || {});
    return `<article class="clPaper ${d.id ? '' : 'tag'}">${d.of ? `<div class="of">${esc(d.of)}</div>` : ''}<h2>${esc(d.title)}</h2>${v.html}</article>`;
  };

  // ----- the notebook: what there is to do, and every page they've found -----
  let book = null; // { win, at: the page it's open at, or null for the goals }
  function openBook(at) {
    if (book?.win.open) book.win.close();
    const win = api.window('Notebook', 'clBook');
    win.el.innerHTML = '<nav class="clSide"></nav><div class="clMain"></div>';
    book = { win, at };
    win.el.addEventListener('click', e => {
      const b = e.target.closest('button[data-page],button[data-lab],button[data-goals]');
      if (!b) return;
      if (b.dataset.page) api.net.send('page?', { id: b.dataset.page });
      else {
        book.at = null;
        api.net.send(b.dataset.lab ? 'lab' : 'notebook?', b.dataset.lab ? { lab: +b.dataset.lab } : null);
      }
    });
    win.el.closest('.modWindow').addEventListener('keydown', e => {
      if (e.code === 'KeyJ' && !/INPUT|SELECT/.test(e.target.tagName)) win.close();
    });
    api.net.send('notebook?');
  }
  api.key('KeyJ', () => openBook(null), 'Labs: the notebook');

  function side(d) {
    const el = book.win.el.querySelector('.clSide');
    const b = (attr, text, on) => `<button ${attr} aria-current="${on}">${esc(text)}</button>`;
    el.innerHTML =
      b('data-page="basics"', 'Where you are', book.at === 'basics') +
      b('data-goals="1"', 'What to do', book.at === null) +
      (d.labs.length > 1
        ? `<h4>Labs</h4>${d.labs.map(n => b(`data-lab="${n}"`, `Lab ${n}`, n === d.lab)).join('')}`
        : '') +
      d.book
        .map(
          l =>
            `<h4>Notes you've read${d.labs.length > 1 ? `, Lab ${l.lab}` : ''}</h4>` +
            l.notes.map(p => b(`data-page="${p.id}"`, p.title, p.id === book.at)).join(''),
        )
        .join('');
  }
  const main = () => book.win.el.querySelector('.clMain');
  function goals(d) {
    main().innerHTML = `<div class="clList">${
      d.goals
        .map(g => {
          const form = g.ask
            ? `<form data-goal="${g.id}">${g.ask
                .map(f =>
                  f.type === 'select'
                    ? `<label><span>${esc(f.label)}</span><select name="${f.name}">${f.options.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join('')}</select></label>`
                    : `<label><span>${esc(f.label)}</span><input name="${f.name}" type="number" step="any"></label>`,
                )
                .join('')}<button>Check</button></form>`
            : '';
          return `<div><span class="${g.done ? 'ok' : ''}">${esc(g.text)}</span>${g.note ? `<small>${esc(g.note)}</small>` : ''}${form}</div>`;
        })
        .join('') || "<div>There's nothing to do yet. Your lab book comes first.</div>"
    }</div>`;
    main()
      .querySelectorAll('form')
      .forEach(f => {
        f.onsubmit = e => {
          e.preventDefault();
          api.net.send('answer', { id: f.dataset.goal, values: Object.fromEntries(new FormData(f)) });
        };
      });
  }
  api.net.on('notebook', d => {
    if (!book?.win.open) return;
    side(d);
    // (not while somebody is writing in it)
    const busy = main().querySelector('input:focus,select:focus');
    if (book.at === null && !busy) goals(d);
  });
  // a note, or what something is: on its own, unless they turned to it in the notebook
  let sheet = null;
  api.net.on('page', d => {
    if (book?.win.open) {
      book.at = d.id;
      main().innerHTML = paper(d);
      main().scrollTop = 0;
      return api.net.send('notebook?');
    }
    if (sheet?.open) sheet.close();
    sheet = api.window(d.of || d.title, 'clSheet');
    sheet.el.innerHTML = paper(d);
    sheet.el.closest('.modWindow').addEventListener('keydown', e => e.code === 'KeyN' && sheet.close());
  });
  // the magnifying glass: what you click, whatever it is
  api.onBlock(({ x, y, z, item }) => {
    if (item !== 'csc258:glass') return false;
    api.net.send('about', { x, y, z, glass: true });
    return true;
  });
  api.net.on('what', d => api.toast(d.text, 4000));
  api.onName(t => api.net.send('about', { x: t.x, y: t.y, z: t.z }));
  api.net.on('answered', d => {
    const f = book?.win.open && main().querySelector(`form[data-goal="${d.id}"]`);
    if (f && d.ok) document.activeElement?.blur();
    if (!f || d.ok) return;
    f.querySelector('.no')?.remove();
    const p = document.createElement('p');
    p.className = 'no';
    p.textContent = "That isn't right. Go and have another look.";
    f.append(p);
  });

  // ----- a case's lock -----
  let lock = null;
  api.net.on('case', d => {
    const win = api.window(d.title, 'clCase');
    const n = d.size;
    const keys = Array.from(
      { length: n },
      (_, i) =>
        (d.kind === 'bits' && n === 8 && i === 4 ? '<span class="gap"></span>' : '') +
        (d.kind === 'bits'
          ? `<button type="button" aria-pressed="false" aria-label="Switch ${i + 1}"></button>`
          : `<input inputmode="numeric" maxlength="1" aria-label="Digit ${i + 1}">`),
    ).join('');
    win.el.innerHTML = `<div class="clLock"><div class="card">${esc(d.card)}</div><div class="clKeys">${keys}</div><div class="modButtons"><button type="button" class="go">Pull the handle</button></div><p class="say" role="status"></p></div>`;
    const box = win.el.querySelector('.clKeys');
    const all = [...box.querySelectorAll('button,input')];
    lock = { win, say: win.el.querySelector('.say'), go: win.el.querySelector('.go') };
    box.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (b) b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true');
    });
    box.addEventListener('input', e => {
      e.target.value = e.target.value.replace(/\D/g, '');
      if (e.target.value) all[all.indexOf(e.target) + 1]?.focus();
    });
    lock.go.onclick = () =>
      api.net.send('try', {
        at: d.at,
        code: all
          .map(k => (k.tagName === 'INPUT' ? k.value || '-' : +(k.getAttribute('aria-pressed') === 'true')))
          .join(''),
      });
    stuck(d.wait);
  });
  function stuck(seconds) {
    clearInterval(lock.timer);
    const me = lock;
    let left = seconds;
    const show = () => {
      me.go.disabled = left > 0;
      me.say.textContent = left > 0 ? `The handle is jammed. It will move again in ${left} seconds.` : '';
      if (left-- <= 0 || !me.win.open) clearInterval(me.timer);
    };
    show();
    if (seconds) lock.timer = setInterval(show, 1000);
  }
  api.net.on('tried', d => {
    if (!lock?.win.open) return;
    if (d.ok) {
      lock.win.close();
      api.toast("The case is open. Click it to see what's inside.", 5000);
    } else stuck(d.wait);
  });
}
