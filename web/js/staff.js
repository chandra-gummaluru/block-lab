// What course staff see when they've signed in: the worlds and the server's people and settings down the left, the
// one that's picked on the right.
import { $, showScreen, toast } from './ui.js';
import { G } from './state.js';
import { hooks } from './engine.js';
import { net, send } from './net.js';
import { COVERS, chapterView, leather } from './books.js';
import { makeBook } from './book.js';
import { bigWindow } from './mods.js';
import { button, craftPicker, el, enabledMods, field, newWorldSettings, pix, signOut } from './save.js';

const V = {
  page: null,
  id: null,
  tab: 'groups',
  drafts: {},
  server: null,
  groups: {},
  students: null,
  q: '',
  open: null,
  adding: false,
  invite: null,
  making: null,
  saving: null,
  sent: false,
  chapter: null,
};

const course = () => net.lobby.course;
const me = () => course().user;
const owner = () => me().role === 'owner';
const page = () => $('coursePage');
const note = text => el('p', { className: 'small', textContent: text });
const title = text => el('div', { className: 'inv-h', textContent: text });
const box = (name, ...kids) => el('div', { className: 'cform inset box' }, name ? title(name) : null, ...kids);
const nameOf = email => (V.students || []).find(s => s.email === email)?.name || '';
const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;

// ----- small parts -----
/** Two or more choices side by side, one of them raised. */
function pick(options, value, set) {
  const row = el('div', { className: 'pick' });
  for (const [v, label] of options) {
    const b = button(label, 'gtab', () => {
      row.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      set(v);
    });
    b.setAttribute('aria-pressed', String(v === value));
    row.append(b);
  }
  return row;
}

/** Something that's on or off, with a switch at the end of its line. */
function onOff(label, hint, on, set, locked) {
  const b = el('button', {
    className: 'onoff',
    type: 'button',
    disabled: !!locked,
    onclick: () => {
      on = !on;
      b.setAttribute('aria-checked', String(on));
      set(on);
    },
  });
  b.setAttribute('role', 'switch');
  b.setAttribute('aria-checked', String(!!on));
  b.setAttribute('aria-label', label);
  return el('div', { className: 'line' }, el('span', {}, label, hint ? el('small', { textContent: hint }) : null), b);
}

/** A button that asks once more before it does anything. */
function sure(label, act, ask = 'Sure?') {
  const b = button(label, '', () => {
    if (b.dataset.sure) act();
    else {
      b.dataset.sure = '1';
      b.textContent = ask;
    }
  });
  return b;
}

/** One of the course's sections, as a menu. none: what the choice of no section says. */
function sectionMenu(value, none, label, set) {
  const all = course().sections || [];
  const same = v => v.toLowerCase() === (value || '').toLowerCase();
  const list = !value || all.some(same) ? all : [...all, value];
  const s = el(
    'select',
    { className: 'secMenu', onchange: () => set(s.value) },
    el('option', { value: '', textContent: none }),
    ...list.map(v => el('option', { value: v, textContent: v, selected: !!value && same(v) })),
  );
  s.setAttribute('aria-label', label);
  return s;
}

const onEnter = (input, go) => {
  input.onkeydown = e => {
    if (e.key === 'Enter') go();
  };
  return input;
};

const search = (hint, draw) => {
  const i = el('input', {
    type: 'search',
    className: 'find',
    placeholder: hint,
    value: V.q,
    oninput: e => {
      V.q = e.target.value;
      draw();
    },
  });
  i.dataset.key = 'search';
  return i;
};

const upload = (label, accept, read) => {
  const f = el('input', {
    type: 'file',
    accept,
    className: 'hiddenFile',
    onchange: async () => {
      const x = f.files[0];
      f.value = '';
      if (x) read(await x.text(), x.name);
    },
  });
  return el('label', { className: 'filebtn' }, label, f);
};

function download(name, data) {
  const a = el('a', {
    href: URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })),
    download: name,
  });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// ----- times -----
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const myZone = () => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  } catch (e) {
    return '';
  }
};

/** Every time zone the browser knows, with the one in use and this computer's own first. */
function zoneSelect(value, onchange) {
  let all = [];
  try {
    all = Intl.supportedValuesOf('timeZone');
  } catch (e) {
    /* older browser: just the ones below */
  }
  const first = [...new Set([value, myZone(), 'UTC'])].filter(Boolean);
  const opt = z => el('option', { value: z, textContent: z.replace(/_/g, ' '), selected: z === value });
  const s = el(
    'select',
    { onchange: () => onchange(s.value) },
    ...first.map(opt),
    el('hr'),
    ...all.filter(z => !first.includes(z)).map(opt),
  );
  return s;
}

/** A moment as 'YYYY-MM-DDTHH:MM' on the clocks of a time zone. */
function wallTime(date, zone) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: zone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
    })
      .formatToParts(date)
      .map(x => [x.type, x.value]),
  );
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

const sayTime = at => {
  const d = new Date(`${at}:00Z`);
  return isNaN(d)
    ? 'No date yet'
    : d.toLocaleString([], { timeZone: 'UTC', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
};

// ----- the whole screen -----
/** Draw it all again, and show it if the menu is up. */
export function renderStaff() {
  // it's been saved: back to the list
  if (net.lobby.did?.t === 'chapterSave') V.chapter = null;
  delete net.lobby.did;
  const L = course();
  const worlds = L.worlds || [];
  // what isn't being changed follows the server
  if (V.server)
    V.server = {
      name: L.name,
      timezone: L.timezone,
      sections: [...(L.sections || [])],
      students: { ...L.students },
      email: emailNow(),
      ...V.server,
    };
  if (V.making && worlds.length > V.making.had) {
    const w = worlds.find(x => !V.making.ids.includes(x.id));
    V.making = null;
    if (w) go('world', w.id);
  }
  // it's been sent
  if (V.inviting && L.staff?.invites.some(i => i.email === V.inviting)) V.inviting = V.invite = null;
  const allowed = V.page === 'world' ? worlds.some(w => w.id === V.id) : V.page === 'students' || (owner() && V.page);
  if (!allowed) {
    if (worlds.length) go('world', worlds[0].id, 'groups');
    else V.page = owner() ? 'new' : 'none';
  }
  side();
  draw();
  if (G.state === 'title') showScreen('courseScreen');
}

export function forget() {
  Object.assign(V, {
    names: '',
    page: null,
    id: null,
    tab: 'groups',
    drafts: {},
    server: null,
    groups: {},
    students: null,
    q: '',
    open: null,
    adding: false,
    invite: null,
    making: null,
  });
}

function go(p, id = null, tab = V.tab) {
  // what was said about the last page doesn't follow you to this one
  Object.assign(V, { page: p, id, tab, q: '', open: null, adding: false, sent: false, chapter: null });
  page().scrollTop = 0;
  $('staffMsg').classList.remove('on');

  if (p === 'world') send({ t: 'groups', world: id });
  if (p === 'students' || p === 'world') send({ t: 'students' });
}

const show = (...a) => {
  go(...a);
  side();
  draw();
};

// the pictures in the side menu: outlines ten pixels square, in the colour of the words beside them (made the first
// time they're needed)
let SIDE;

const pictures = () =>
  Object.fromEntries(
    Object.entries({
      world:
        '....oo.... ..oo..oo.. oo......oo o.oo..oo.o o...oo...o o...oo...o o...oo...o oo..oo..oo ..oooooo.. ....oo....',
      add: '.......... ....oo.... ....oo.... ....oo.... .oooooooo. .oooooooo. ....oo.... ....oo.... ....oo.... ..........',
      staff:
        '.......... o...oo...o oo..oo..oo o.oo..oo.o o........o o........o o........o oooooooooo .......... oooooooooo',
      students:
        '...oooo... ..o....o.. ..o....o.. ..o....o.. ...oooo... .oooooooo. o........o o........o o........o oooooooooo',
      settings:
        '...oooo... .ooo..ooo. .o......o. oo..oo..oo o..o..o..o o..o..o..o oo..oo..oo .o......o. .ooo..ooo. ...oooo...',
      out: 'ooooooo... o.....o... o......o.. o......oo. o...oooooo o...oooooo o......oo. o......o.. o.....o... ooooooo...',
    }).map(([k, rows]) => [k, pix(rows.split(' '), { o: 'currentColor' })]),
  );

function side() {
  SIDE ||= pictures();
  const L = course();
  const s = $('courseSide');
  const sub = $('courseSub').cloneNode(true);
  sub.removeAttribute('id');
  sub.classList.remove('hidden');
  const withIcon = (b, icon, ...text) => {
    b.innerHTML = SIDE[icon];
    b.append(el('span', {}, ...text));
    return b;
  };
  const item = (icon, label, small, on, act) => {
    const b = withIcon(button('', 'sideItem', act), icon, label, small ? el('small', { textContent: small }) : null);
    if (on) b.setAttribute('aria-current', 'page');
    return b;
  };
  // something to do, not somewhere to be: a button like any other
  const act = (icon, label, go, cls = '') => withIcon(button('', `sideBtn ${cls}`, go), icon, label);
  const at = p => V.page === p;
  s.replaceChildren(
    document.querySelector('#title .pixlogo').cloneNode(true),
    sub,
    el('div', { className: 'sideWho', textContent: me().email }),
    el('div', { className: 'sideHead', textContent: 'Worlds' }),
    ...(L.worlds || []).map(w =>
      item('world', w.title, w.online ? `${w.online} playing` : '', at('world') && V.id === w.id, () =>
        show('world', w.id, 'groups'),
      ),
    ),
    item('world', 'Tutorial', '', false, () => hooks.startTutorial()),
    ...(owner() ? [act('add', 'New world', () => show('new'), 'primary')] : []),
    el('div', { className: 'sideHead', textContent: 'Server' }),
    ...(owner() ? [item('staff', 'Staff', '', at('staff'), () => show('staff'))] : []),
    item('students', 'Students', '', at('students'), () => show('students')),
    ...(owner() ? [item('settings', 'Settings', '', at('settings'), () => show('settings'))] : []),
    el('div', { className: 'sideGap' }),
    act('out', 'Sign out', signOut),
  );
}

/** Draw the page again. A box that's being typed in keeps its text, the cursor and its place, whatever arrives from the server meanwhile. */
function draw() {
  const a = document.activeElement;
  const key = page().contains(a) && a.dataset.key;
  const was = key && { value: a.value, from: a.selectionStart, to: a.selectionEnd };
  V.drawing = true;
  const top = page().scrollTop;
  const list = {
    world: worldPage,
    new: newWorldPage,
    staff: staffPage,
    students: studentsPage,
    settings: settingsPage,
    none: () => [head('Worlds'), note('No worlds yet. The server owner makes them.')],
  }[V.page]();
  // the title and a world's tabs stay put; the rest scrolls
  const fixed = list.filter(x => x.matches('.pageTop, .tabs'));
  $('pageFixed').replaceChildren(...fixed);
  page().replaceChildren(...list.filter(x => !fixed.includes(x)));
  page().scrollTop = top;
  bar();
  V.drawing = false;
  const now = key && [...page().querySelectorAll('[data-key]')].find(x => x.dataset.key === key);
  if (now) {
    if (key !== 'names' && key !== 'invite') now.value = was.value;
    now.focus({ preventScroll: true });
    try {
      now.setSelectionRange(was.from, was.to);
    } catch (e) {
      /* not a text box */
    }
  }
}

const head = (name, ...buttons) => el('div', { className: 'pageTop' }, el('h2', { textContent: name }), ...buttons);

// ----- a world -----
const world = () => course().worlds.find(w => w.id === V.id);

const fresh = w =>
  JSON.parse(
    JSON.stringify({
      title: w.title,
      hidden: w.hidden,
      timezone: w.timezone,
      rules: { ...w.rules, mode: w.rules.mode || 'survival', commands: [...w.rules.commands].sort() },
      events: w.events || [],
      books: Object.fromEntries(
        (w.books || []).map(b => [
          b.id,
          {
            off: b.off,
            ...(b.give ? { give: b.give } : {}),
            chapters: Object.fromEntries(
              b.chapters.map(c => [
                c.id,
                {
                  how: c.how,
                  title: c.title,
                  ...(c.at ? { at: c.at } : {}),
                  ...(c.sections ? { sections: c.sections } : {}),
                  ...(c.give ? { give: c.give } : {}),
                },
              ]),
            ),
          },
        ]),
      ),
    }),
  );

/** What's being changed about a world. Its books can change by themselves meanwhile (a chapter added, one taken away), so those follow. */
function draft(w) {
  const f = fresh(w);
  const d = (V.drafts[w.id] ||= f);
  d.books = Object.fromEntries(
    Object.entries(f.books).map(([id, b]) => [
      id,
      {
        off: b.off,
        ...(d.books[id]?.give || (!d.books[id] && b.give) ? { give: d.books[id]?.give || b.give } : {}),
        chapters: Object.fromEntries(
          Object.entries(b.chapters).map(([k, c]) => [
            k,
            d.books[id]?.chapters[k] ? { ...d.books[id].chapters[k], title: c.title } : c,
          ]),
        ),
      },
    ]),
  );
  return d;
}

const changed = w => !!V.drafts[w.id] && JSON.stringify(V.drafts[w.id]) !== JSON.stringify(fresh(w));

/** The bar along the bottom: only there while something has changed. */
function bar() {
  const w = V.page === 'world' && world();
  $('saveBar').classList.toggle(
    'hidden',
    !(w ? changed(w) : V.page === 'settings' && (courseChanged() || emailChanged())),
  );
}

document.getElementById('saveUndo').onclick = () => {
  if (V.page === 'settings') V.server = null;
  else delete V.drafts[V.id];
  V.open = null;
  draw();
};

document.getElementById('saveNow').onclick = () => {
  if (V.page === 'settings') {
    const { name, timezone, email } = V.server;
    if (courseChanged())
      send({ t: 'courseSet', name, timezone, sections: V.server.sections, students: V.server.students });
    if (emailChanged()) {
      const { password, ...rest } = email;
      send({ t: 'emailSet', settings: password ? email : rest });
    }
    return;
  }
  const w = world();
  const d = draft(w);
  V.saving = w.id;
  send({
    t: 'worldSet',
    world: w.id,
    title: d.title,
    hidden: d.hidden,
    timezone: d.timezone,
    rules: d.rules,
    events: d.events,
    books: d.books,
  });
};

function worldPage() {
  const w = world();
  const tabs = pick(
    [
      ['groups', 'Groups'],
      ['schedule', 'Schedule'],
      ['books', 'Books'],
      ['permissions', 'Permissions'],
      ['world', 'World'],
    ],
    V.tab,
    t => {
      V.tab = t;
      V.open = null;
      V.chapter = null;
      V.q = '';
      V.adding = false;
      page().scrollTop = 0;
      draw();
    },
  );
  tabs.classList.add('tabs');
  return [
    head(w.title),
    tabs,
    ...{ groups: groupsTab, schedule: scheduleTab, books: booksTab, permissions: permissionsTab, world: worldTab }[
      V.tab
    ](w, draft(w)),
  ];
}

function groupsTab(w) {
  const rows = el('div', { className: 'rows' });
  const groups = V.groups[w.id];
  const everyone = V.students;
  const ids = el('datalist', { id: 'groupIds' }, ...(groups || []).map(g => el('option', { value: g.id })));
  const put = (email, group) => send({ t: 'groupSet', world: w.id, email, group });
  const groupBox = () => {
    const i = el('input', { placeholder: 'Group, like g01', maxLength: 40, className: 'gid' });
    i.setAttribute('list', 'groupIds');
    i.setAttribute('aria-label', 'Group');
    return i;
  };
  const list = () => {
    rows.replaceChildren();
    const q = V.q.trim().toLowerCase();
    const has = (...t) => !q || t.some(x => (x || '').toLowerCase().includes(q));
    if (!groups || !everyone) return void rows.append(note('Loading…'));
    const loose = everyone.filter(s => !s.groups[w.id]);
    if (!groups.length)
      rows.append(
        note(
          everyone.length
            ? 'No groups yet. Give each student below a group: type a new one, like g01, to start it.'
            : 'No groups yet. Add your students first, under Server on the left.',
        ),
      );
    for (const g of groups.filter(g => has(g.id, g.section, ...g.members, ...g.members.map(nameOf))).slice(0, 300)) {
      const sec = (course().sections || []).length
        ? sectionMenu(g.own, g.section && !g.own ? g.section : 'No section', `Section of group ${g.id}`, v =>
            send({ t: 'groupSection', world: w.id, group: g.id, section: v }),
          )
        : null;
      if (sec) sec.title = g.section && !g.own ? 'All its students are in this section' : '';
      const reset =
        g.started && !g.online
          ? sure(
              'Reset',
              () => {
                send({ t: 'copyReset', world: w.id, group: g.id });
                send({ t: 'groups', world: w.id });
              },
              'Erase its world?',
            )
          : null;
      if (reset) reset.title = "Throw this group's world away. Next time they start again from the template.";
      rows.append(
        el(
          'div',
          { className: 'worldRow groupRow' },
          el(
            'div',
            { className: 'who' },
            el('b', { textContent: g.id }),
            ...g.members.map(m =>
              el(
                'span',
                { className: 'member', title: m },
                nameOf(m) || m,
                Object.assign(
                  button('×', '', () => send({ t: 'groupRemove', world: w.id, email: m })),
                  { title: `Take ${m} out of ${g.id}` },
                ),
              ),
            ),
          ),
          g.online ? el('span', { className: 'dim live', textContent: `${g.online} playing` }) : null,
          sec,
          reset,
          button('Enter', 'primary', () => send({ t: 'join', world: w.id, group: g.id })),
        ),
      );
    }
    const out = loose.filter(s => has(s.name, s.email));
    if (out.length) rows.append(title(`Not in a group (${loose.length})`));
    for (const s of out.slice(0, 100)) {
      const g = groupBox();
      g.dataset.key = `group ${s.email}`;
      // on to the next student
      const add = () => {
        if (!g.value.trim()) return;
        put(s.email, g.value.trim());
        const boxes = [...rows.querySelectorAll('.gid')];
        const next = boxes[boxes.indexOf(g) + 1];
        if (next) next.focus();
        else g.blur();
      };
      rows.append(
        el(
          'div',
          { className: 'worldRow' },
          el(
            'span',
            { className: 'wname' },
            s.name || s.email,
            s.name ? el('small', { className: 'when', textContent: s.email }) : null,
          ),
          onEnter(g, add),
          button('Add', '', add),
        ),
      );
    }
    if (out.length > 100) rows.append(note(`And ${out.length - 100} more. Search to find them.`));
  };
  V.list = list;
  list();
  const replace = el('input', { type: 'checkbox' });
  return [
    el(
      'div',
      { className: 'tools cform' },
      search('Search by group, section, name or email', list),
      button(V.adding ? 'Close' : 'Groups file', '', () => {
        V.adding = !V.adding;
        draw();
      }),
    ),
    ids,
    V.adding
      ? box(
          'Groups file',
          note(
            "Set all the groups at once from a file, or save them to use in another world. Students in it who aren't on the server yet are added. It looks like this, with or without a section:",
          ),
          el('pre', {
            className: 'sample',
            textContent:
              '{\n  "g01": ["ann@school.edu", "bob@school.edu"],\n  "g02": {"section": "PRA0101", "members": ["cat@school.edu"]}\n}',
          }),
          el(
            'label',
            { className: 'check' },
            replace,
            el('span', { textContent: 'Replace all the groups there are now' }),
          ),
          el(
            'div',
            { className: 'btns' },
            upload('Upload a file', '.json,application/json', (text, name) => {
              let data;
              try {
                data = JSON.parse(text);
              } catch (e) {
                return void toast(`${name} is not valid JSON.`);
              }
              send({ t: 'groupsUpload', world: w.id, data, replace: replace.checked });
            }),
            button('Download', '', () =>
              download(
                `${w.id}-groups.json`,
                Object.fromEntries(
                  (V.groups[w.id] || []).map(g => [
                    g.id,
                    g.section ? { section: g.section, members: g.members } : g.members,
                  ]),
                ),
              ),
            ),
          ),
        )
      : null,
    rows,
  ].filter(Boolean);
}

function scheduleTab(w, d) {
  const sc = d.rules.schedule;
  const known = w.sections || [];
  const same = (a, b) => (a || '').toLowerCase() === (b || '').toLowerCase();
  const warn = el('p', { className: 'small warn' });
  const check = () => {
    const used = sc.sessions.map(x => (x.section || '').trim()).filter(Boolean);
    const out = [];
    const none = [...new Set(used.filter(s => !known.some(k => same(k, s))))];
    if (none.length)
      out.push(`No group is in ${none.join(', ')} yet. Give your students their sections under Students.`);
    if (used.length && w.noSection)
      out.push(
        `${plural(w.noSection, 'group has', 'groups have')} no section, so ${w.noSection === 1 ? 'it' : 'they'} can only play in sessions for every section.`,
      );
    warn.textContent = out.join(' ');
  };
  check();
  const sessions = sc.sessions.map((x, n) => {
    const days = el(
      'div',
      { className: 'days' },
      ...DAYS.map((name, i) => {
        const b = button(name.slice(0, 2), 'toggle day', () => {
          x.days = x.days.includes(i) ? x.days.filter(k => k !== i) : [...x.days, i].sort();
          b.setAttribute('aria-pressed', String(x.days.includes(i)));
          bar();
        });
        b.title = name;
        b.setAttribute('aria-pressed', String(x.days.includes(i)));
        return b;
      }),
    );
    const time = (k, label) => {
      const i = el('input', {
        type: 'time',
        value: x[k],
        onchange: () => {
          x[k] = i.value;
          bar();
        },
      });
      i.setAttribute('aria-label', label);
      return i;
    };
    const sec = sectionMenu(x.section, 'Every section', 'Section', v => {
      if (v) x.section = v;
      else delete x.section;
      check();
      bar();
    });
    return el(
      'div',
      { className: 'session' },
      days,
      el(
        'span',
        { className: 'times' },
        time('start', 'Starts'),
        el('span', { className: 'dim', textContent: 'to' }),
        time('end', 'Ends'),
      ),
      sec,
      Object.assign(
        button('×', 'x', () => {
          sc.sessions.splice(n, 1);
          draw();
        }),
        { title: 'Remove this session' },
      ),
    );
  });
  const date = k => {
    const i = el('input', {
      type: 'date',
      value: sc[k] || '',
      onchange: () => {
        sc[k] = i.value;
        bar();
      },
    });
    return i;
  };
  const zone = field(
    'Time zone',
    zoneSelect(d.timezone, v => {
      d.timezone = v;
      bar();
    }),
  );
  return [
    box(
      'When students can play',
      pick(
        [
          [false, 'Any time'],
          [true, 'Only in lab sessions'],
        ],
        !!sc.limit,
        v => {
          sc.limit = v;
          if (v && !sc.sessions.length) sc.sessions.push({ days: [1], start: '14:00', end: '16:00' });
          draw();
        },
      ),
      ...(sc.limit
        ? [
            ...sessions,
            warn,
            el(
              'div',
              { className: 'btns' },
              button('+ Add a session', '', () => {
                const last = sc.sessions[sc.sessions.length - 1];
                sc.sessions.push(
                  last ? { ...last, days: [...last.days] } : { days: [1], start: '14:00', end: '16:00' },
                );
                draw();
              }),
            ),
            el('div', { className: 'side3' }, field('First day', date('from')), field('Last day', date('until')), zone),
            note(
              'A session with a section is only for its groups (add sections under Settings). Leave the days empty to repeat every week. Students are warned 5 minutes and 1 minute before a session ends, then sent back to the title screen with their work saved.',
            ),
          ]
        : [el('div', { className: 'side3' }, zone)]),
    ),
    eventsBox(w, d),
  ];
}

const WHAT = {
  book: 'Give students a book',
  commands: 'Run commands',
  open: 'Open the world to students',
  close: 'Close the world to students',
};

/** Every book there is to give: { b, cs (its chapters), title }. A lab manual is a book for each lab. */
const allBooks = w =>
  (w.books || [])
    .filter(b => !b.off && b.chapters.length)
    .flatMap(b =>
      b.volumes ? b.chapters.map(c => ({ b, cs: [c], title: c.title })) : [{ b, cs: b.chapters, title: b.title }],
    );

/** The books that are given on a date: [{ key, at, section, b, cs, title }], from the same settings as the Books tab. */
function bookDates(w, d) {
  const out = new Map();
  for (const { b, cs } of allBooks(w))
    for (const c of cs) {
      const x = d.books[b.id].chapters[c.id];
      const times = x.how === 'date' ? [['', x.at]] : x.how === 'sections' ? Object.entries(x.sections || {}) : [];
      for (const [section, at] of times) {
        if (!at) continue;
        const key = `${b.id}|${b.volumes ? c.id : at}|${section}`;
        if (!out.has(key)) out.set(key, { key, at, section, b, cs: [] });
        out.get(key).cs.push(c);
      }
    }
  for (const o of out.values())
    o.title =
      o.b.volumes || o.cs.length < o.b.chapters.length
        ? (o.b.volumes ? '' : `${o.b.title}: `) + o.cs.map(c => c.title).join(', ')
        : o.b.title;
  return [...out.values()];
}

/** Give a book on that date, to everyone or to one section. */
function giveBook(d, { b, cs }, at, section) {
  for (const c of cs) {
    const x = d.books[b.id].chapters[c.id];
    const had = x.how === 'sections' ? x.sections : {};
    delete x.at;
    delete x.sections;
    x.how = section ? 'sections' : 'date';
    if (section) x.sections = { ...had, [section]: at };
    else x.at = at;
  }
}

function dontGive(d, { b, cs, section }) {
  for (const c of cs) {
    const x = d.books[b.id].chapters[c.id];
    if (section) delete x.sections[section];
    if (section && Object.values(x.sections).some(Boolean)) continue;
    delete x.at;
    delete x.sections;
    x.how = 'closed';
  }
}

const GIVE = { shelf: 'On the bookshelf', hand: 'In their inventory' };

/** Where students get a book. (With no bookshelf in the world, it's in their inventory.) */
function giveMenu(w, d, b, c, label) {
  const at = b.volumes ? d.books[b.id].chapters[c.id] : d.books[b.id];
  const now = at.give || d.books[b.id].give || 'shelf';
  const m = el(
    'select',
    {
      className: 'giveMenu',
      onchange: () => {
        at.give = m.value;
        bar();
      },
    },
    ...Object.entries(GIVE).map(([k, t]) => el('option', { value: k, textContent: t, selected: k === now })),
  );
  m.setAttribute('aria-label', `Where students get ${label}`);
  return m;
}

const sayEvent = ev =>
  ev.note ||
  (ev.action === 'groups'
    ? `Switch to the teams for ${ev.label || 'the next evaluation'}`
    : ev.action === 'lab'
      ? `Open the book for Lab ${ev.lab}`
      : ev.action === 'commands'
        ? (ev.commands || []).join(', ') || 'Nothing yet'
        : WHAT[ev.action]);

function eventsBox(w, d) {
  const now = wallTime(new Date(), d.timezone);
  const whatMenu = (is, set) => {
    const m = el(
      'select',
      { onchange: () => set(m.value) },
      ...Object.entries(WHAT)
        .filter(([k]) => k !== 'book' || allBooks(w).length)
        .map(([v, t]) => el('option', { value: v, textContent: t, selected: v === is })),
    );
    return m;
  };
  const bookRow = o => {
    const open = V.open === o.key;
    const line = el(
      'div',
      { className: 'worldRow' },
      el('span', { className: 'evTime', textContent: sayTime(o.at) }),
      el('span', { className: 'wname', textContent: `Give ${o.section || 'students'} ${o.title}` }),
      o.at <= now ? el('span', { className: 'dim', textContent: 'done' }) : null,
      button(open ? 'Close' : 'Edit', '', () => {
        V.open = open ? null : o.key;
        draw();
      }),
    );
    if (!open) return line;
    const books = allBooks(w);
    const me = books.findIndex(x => x.b === o.b && x.cs.some(c => o.cs.includes(c)));
    const move = (book, at, section) => {
      if (!at) return;
      dontGive(d, o);
      giveBook(d, book, at, section);
      const k = bookDates(w, d).find(x => x.b === book.b && x.cs.includes(book.cs[0]) && x.section === section);
      V.open = k?.key;
      draw();
    };
    const at = el('input', {
      type: 'datetime-local',
      value: o.at,
      onchange: () => move(o, at.value.slice(0, 16), o.section),
    });
    const which = el(
      'select',
      { onchange: () => move(books[which.value], o.at, o.section) },
      ...books.map((x, i) => el('option', { value: i, textContent: x.title, selected: i === me })),
    );
    const sections = [...new Set([...(course().sections || []), o.section])].filter(Boolean);
    return el(
      'div',
      {},
      line,
      el(
        'div',
        { className: 'evEdit' },
        el(
          'div',
          { className: 'side3' },
          field('When', at),
          field(
            'What happens',
            whatMenu('book', v => {
              if (v === 'book') return;
              dontGive(d, o);
              d.events.push({ at: o.at, action: v, note: '', ...(v === 'commands' ? { commands: [] } : {}) });
              V.open = d.events.length - 1;
              draw();
            }),
          ),
          field('Book', which),
          sections.length
            ? field(
                'Who',
                sectionMenu(o.section, 'Everyone', 'Section', v => move(o, o.at, v || '')),
              )
            : null,
          w.shelves ? field('Where they get it', giveMenu(w, d, o.b, o.cs[0], o.title)) : null,
        ),
        el(
          'div',
          { className: 'btns' },
          button('Remove', '', () => {
            dontGive(d, o);
            V.open = null;
            draw();
          }),
        ),
      ),
    );
  };
  const eventRow = (ev, n) => {
    const redo = () => {
      delete ev.done;
      bar();
    };
    const open = V.open === n;
    const line = el(
      'div',
      { className: 'worldRow' },
      el('span', { className: 'evTime', textContent: sayTime(ev.at) }),
      el('span', { className: 'wname', textContent: sayEvent(ev) }),
      ev.done ? el('span', { className: 'dim', textContent: 'done' }) : null,
      button(open ? 'Close' : 'Edit', '', () => {
        V.open = open ? null : n;
        draw();
      }),
    );
    if (!open) return line;
    const at = el('input', {
      type: 'datetime-local',
      value: ev.at || '',
      onchange: () => {
        ev.at = at.value.slice(0, 16);
        redo();
      },
    });
    const name = el('input', {
      value: ev.note || '',
      maxLength: 120,
      placeholder: 'Winter starts',
      oninput: () => {
        ev.note = name.value;
        bar();
      },
    });
    const what = WHAT[ev.action]
      ? whatMenu(ev.action, v => {
          if (v === 'book') {
            // the first one that isn't out yet
            const books = allBooks(w);
            const x = books.find(k => k.cs.every(c => d.books[k.b.id].chapters[c.id].how === 'closed')) || books[0];
            d.events.splice(n, 1);
            giveBook(d, x, ev.at, '');
            V.open = bookDates(w, d).find(k => k.b === x.b && k.cs.includes(x.cs[0]))?.key;
            return draw();
          }
          ev.action = v;
          if (ev.action === 'commands') ev.commands ||= [];
          redo();
          draw();
        })
      : null;
    const lines =
      ev.action === 'commands'
        ? el('textarea', {
            rows: Math.max(3, (ev.commands || []).length + 1),
            value: (ev.commands || []).join('\n'),
            placeholder: '/weather storm\n/say Winter is here.',
            oninput: () => {
              ev.commands = lines.value
                .split('\n')
                .map(x => x.trim())
                .filter(Boolean);
              redo();
            },
          })
        : null;
    return el(
      'div',
      {},
      line,
      el(
        'div',
        { className: 'evEdit' },
        el(
          'div',
          { className: 'side3' },
          field('When', at),
          field('Name', name),
          what ? field('What happens', what) : null,
        ),
        lines ? field('Commands, one on each line', lines) : null,
        lines
          ? note(
              "They run in the template and in every group's world, as if staff had typed them. A world that nobody has open gets them the next time it's opened.",
            )
          : null,
        el(
          'div',
          { className: 'btns' },
          button('Remove', '', () => {
            d.events.splice(n, 1);
            V.open = null;
            draw();
          }),
        ),
      ),
    );
  };
  const rows = [
    ...d.events.map((ev, n) => [ev.at, () => eventRow(ev, n)]),
    ...bookDates(w, d).map(o => [o.at, () => bookRow(o)]),
  ]
    .sort((a, b) => (a[0] || '').localeCompare(b[0] || ''))
    .map(r => r[1]());
  return box(
    'Things that happen on their own',
    ...(rows.length
      ? rows
      : [
          note(
            'Nothing yet. You can give students a book, have the weather turn, show a message, or open and close the world, at a time you choose.',
          ),
        ]),
    el(
      'div',
      { className: 'btns' },
      button('+ Add', '', () => {
        d.events.push({
          at: wallTime(new Date(Date.now() + 864e5), d.timezone).slice(0, 11) + '09:00',
          action: 'commands',
          note: '',
          commands: [],
        });
        V.open = d.events.length - 1;
        draw();
      }),
    ),
  );
}

const HOW = { closed: 'Hidden', open: 'Visible', date: 'From a date', sections: 'By section' };

/** A time some days later (its hour stays the same). */
const later = (at, days) => {
  const t = new Date(`${at}:00Z`);
  t.setUTCDate(t.getUTCDate() + days);
  return t.toISOString().slice(0, 16);
};

function booksTab(w, d) {
  if (V.chapter) return [chapterBox(w)];
  const all = course().sections || [];
  const soon = () => wallTime(new Date(Date.now() + 864e5), d.timezone).slice(0, 11) + '09:00';
  const dateBox = (value, label, set) => {
    const i = el('input', {
      type: 'datetime-local',
      value: value || '',
      className: 'whenBox',
      onchange: () => {
        set(i.value.slice(0, 16));
        bar();
      },
    });
    i.setAttribute('aria-label', label);
    return i;
  };
  const cover = c => {
    const x = el('span', { className: 'spine' });
    x.style.setProperty('--c', c);
    return x;
  };
  const bookBox = b => {
    const s = d.books[b.id];
    // a book of its own on the list, or a chapter of the one above
    const alone = b.volumes || (!b.own && b.chapters.length === 1);
    const dated = c => c.how === 'date' || c.how === 'sections';
    const first = b.chapters.findIndex(c => dated(s.chapters[c.id]));
    const rows = b.chapters.flatMap((c, n) => {
      const x = s.chapters[c.id];
      const known = [...new Set([...all, ...Object.keys(x.sections || {})])];
      const choices = Object.entries(HOW).filter(([k]) => k !== 'sections' || known.length || x.how === k);
      const how = el(
        'select',
        {
          className: 'howMenu',
          onchange: () => {
            x.how = how.value;
            const at = x.at || Object.values(x.sections || {})[0] || soon();
            delete x.at;
            delete x.sections;
            if (x.how === 'date') x.at = at;
            if (x.how === 'sections') x.sections = Object.fromEntries(known.map(k => [k, at]));
            draw();
          },
        },
        ...choices.map(([k, t]) => el('option', { value: k, textContent: t, selected: k === x.how })),
      );
      how.setAttribute('aria-label', `When students see ${c.title}`);
      const mine = b.own
        ? [
            Object.assign(
              button('↑', 'x', () => send({ t: 'chapterMove', world: w.id, book: b.id, chapter: c.id, by: -1 })),
              { title: 'Move up', disabled: !n },
            ),
            button('Edit', '', () => openChapter(w, b, c.id)),
          ]
        : [button('Read', '', () => openChapter(w, b, c.id, true))];
      return [
        el(
          'div',
          { className: `worldRow chapterRow${alone ? '' : ' within'}` },
          alone ? cover(b.volumes ? COVERS[n % COVERS.length] : b.color) : null,
          el('span', { className: 'wname', textContent: c.title }),
          x.how === 'date'
            ? dateBox(x.at, `${c.title} opens`, v => {
                x.at = v;
              })
            : null,
          alone && w.shelves ? giveMenu(w, d, b, c, c.title) : null,
          how,
          ...mine,
        ),
        ...(x.how === 'sections'
          ? known.map(k =>
              el(
                'div',
                { className: 'worldRow sectionRow' },
                el('span', { className: 'wname', textContent: k }),
                dateBox(x.sections[k], `${c.title} opens for ${k}`, v => {
                  x.sections[k] = v;
                }),
              ),
            )
          : []),
      ];
    });
    const rest = b.chapters.slice(first + 1);
    const weekly =
      first >= 0 && rest.length
        ? button('Space the rest a week apart', '', () => {
            const from = s.chapters[b.chapters[first].id];
            rest.forEach((c, i) => {
              const x = s.chapters[c.id];
              const days = 7 * (i + 1);
              delete x.at;
              delete x.sections;
              x.how = from.how;
              if (from.at) x.at = later(from.at, days);
              if (from.sections)
                x.sections = Object.fromEntries(
                  Object.entries(from.sections)
                    .filter(([, v]) => v)
                    .map(([k, v]) => [k, later(v, days)]),
                );
            });
            draw();
          })
        : null;
    const lost =
      w.noSection && Object.values(s.chapters).some(c => c.how === 'sections')
        ? el('p', {
            className: 'small warn',
            textContent: `${plural(w.noSection, 'group has', 'groups have')} no section, so chapters that open by section stay closed to ${w.noSection === 1 ? 'it' : 'them'}.`,
          })
        : null;
    const open = V.book === b.id;
    const name = open
      ? el('input', {
          value: b.title,
          maxLength: 60,
          onchange: () => {
            if (name.value.trim()) send({ t: 'bookSave', world: w.id, book: b.id, title: name.value });
          },
        })
      : null;
    return el(
      'div',
      { className: `bookSet${b.own ? ' ownBook' : ''}` },
      alone
        ? null
        : el(
            'div',
            { className: 'worldRow chapterRow' },
            cover(b.color),
            el('span', { className: 'wname', textContent: b.title }),
            w.shelves ? giveMenu(w, d, b, null, b.title) : null,
            b.own
              ? button('+ Chapter', '', () => {
                  V.chapter = { world: w.id, book: b.id, id: null, text: '', pictures: {} };
                  draw();
                })
              : null,
            b.own
              ? button(open ? 'Close' : 'Edit', '', () => {
                  V.book = open ? null : b.id;
                  draw();
                })
              : null,
          ),
      open
        ? el(
            'div',
            { className: 'evEdit' },
            field('Title', name),
            el(
              'div',
              { className: 'field cfield' },
              el('span', { textContent: 'Cover' }),
              el(
                'div',
                { className: 'covers' },
                ...COVERS.map(c => {
                  const x = button('', 'cover', () =>
                    send({ t: 'bookSave', world: w.id, book: b.id, title: b.title, color: c }),
                  );
                  x.style.setProperty('--c', c);
                  x.setAttribute('aria-label', `Cover ${c}`);
                  x.setAttribute('aria-pressed', String(c === b.color));
                  return x;
                }),
              ),
            ),
            el(
              'div',
              { className: 'btns' },
              sure('Delete book', () => send({ t: 'bookRemove', world: w.id, book: b.id }), 'Delete it for everyone?'),
            ),
          )
        : null,
      ...rows,
      lost,
      weekly ? el('div', { className: 'btns' }, weekly) : null,
    );
  };
  const title_ = onEnter(el('input', { placeholder: 'Syllabus', maxLength: 60 }), () => add());
  const add = () => {
    if (title_.value.trim()) {
      send({ t: 'bookSave', world: w.id, title: title_.value });
      title_.value = '';
    }
  };
  title_.dataset.key = 'new book';
  const books = w.books || [];
  const gone = books.filter(b => b.off);
  return [
    box(
      'Books',
      ...books.filter(b => !b.off).map(bookBox),
      w.shelves
        ? null
        : note(
            "There's no bookshelf in this world, so students get these in their inventory, and the B key reads them. Put one up in the template and they can stand there.",
          ),
    ),
    box(
      'Write a book',
      el('div', { className: 'addLine' }, field('Title', title_), button('Add', 'primary', add)),
      note("Students don't see it until you make it visible."),
    ),
    gone.length
      ? box(
          'Deleted books',
          ...gone.map(b =>
            el(
              'div',
              { className: 'worldRow' },
              el('span', { className: 'wname', textContent: b.title }),
              button('Put back', '', () => send({ t: 'bookRestore', world: w.id, book: b.id })),
            ),
          ),
        )
      : null,
  ].filter(Boolean);
}

function openChapter(w, b, id, reading = false) {
  V.wanted = { world: w.id, book: b.id, id, reading };
  send({ t: 'chapterGet', world: w.id, book: b.id, chapter: id });
}

/** Read a chapter the way students will. */
function preview(text, pictures, color = COVERS[0]) {
  if (!text.trim()) return;
  makeBook(bigWindow('', 'Book', 'bookWin')).show({ cover: leather(color), ...chapterView(text, pictures) });
}

/** A chapter of the staff's own, being written. */
function chapterBox(w) {
  const c = V.chapter;
  const b = w.books.find(x => x.id === c.book);
  if (!b) {
    V.chapter = null;
    return note('');
  }
  const area = el('textarea', {
    rows: 18,
    className: 'writing',
    value: c.text,
    spellcheck: true,
    placeholder: '# Week 1: Getting Started\n\nWrite the chapter here.\n\n## A heading\n\n- a list\n- of things',
    oninput: () => {
      c.text = area.value;
    },
  });
  area.dataset.key = `chapter ${c.id}`;
  const file = el('input', {
    type: 'file',
    accept: '.md,.txt,image/*',
    multiple: true,
    className: 'hiddenFile',
    onchange: async () => {
      for (const f of file.files) {
        if (/\.(md|txt)$/i.test(f.name)) {
          c.text = await f.text();
          area.value = c.text;
          continue;
        }
        const url = await new Promise(ok => {
          const r = new FileReader();
          r.onload = () => ok(r.result);
          r.readAsDataURL(f);
        });
        send({ t: 'bookPicture', world: w.id, book: b.id, name: f.name, data: url.split(',')[1] });
        (V.sending ||= []).push(url);
      }
      file.value = '';
    },
  });
  return box(
    c.id ? b.chapters.find(x => x.id === c.id)?.title : `New chapter in ${b.title}`,
    area,
    note('The first line is the title. Pictures go in where the cursor is.'),
    el(
      'div',
      { className: 'btns' },
      button('Save chapter', 'primary', () =>
        send({ t: 'chapterSave', world: w.id, book: b.id, chapter: c.id, text: c.text }),
      ),
      button('Preview', '', () => preview(c.text, c.pictures, b.color)),
      el('label', { className: 'filebtn' }, 'Upload text or pictures', file),
      button('Cancel', '', () => {
        V.chapter = null;
        draw();
      }),
      c.id
        ? sure(
            'Remove',
            () => {
              V.chapter = null;
              send({ t: 'bookRemove', world: w.id, book: b.id, chapter: c.id });
            },
            'Remove this chapter?',
          )
        : null,
    ),
  );
}

/** A chapter arrived, or a picture was put away. */
export function bookEvent(msg) {
  if (msg.t === 'chapter') {
    const want = V.wanted;
    if (!want || want.id !== msg.chapter || want.book !== msg.book || want.world !== V.id) return;
    V.wanted = null;
    if (want.reading) return preview(msg.text, msg.pictures, world().books.find(b => b.id === msg.book)?.color);
    V.chapter = { world: msg.world, book: msg.book, id: msg.chapter, text: msg.text.trimEnd(), pictures: msg.pictures };
    page().scrollTop = 0;
    draw();
  } else {
    const url = (V.sending || []).shift();
    const c = V.chapter;
    if (!c || c.book !== msg.book) return;
    c.pictures[msg.name] = url;
    const area = page().querySelector('textarea');
    const i = area.selectionStart ?? c.text.length;
    const before = c.text.slice(0, i).trimEnd();
    c.text = `${before}${before ? '\n\n' : ''}![](${msg.name})\n\n${c.text.slice(i).trimStart()}`;
    area.value = c.text;
    const at = before.length + msg.name.length + 9;
    area.setSelectionRange(at, at);
  }
}

function permissionsTab(w, d) {
  const r = d.rules;
  const set = (k, v) => {
    r[k] = v;
    bar();
  };
  const S = course().students || {};
  const OFF = 'Turned off for the whole server, under Settings';
  const allowed = (k, label, hint) =>
    S[k] === false ? onOff(label, OFF, false, () => {}, true) : onOff(label, hint, r[k], v => set(k, v));
  const cmd = c =>
    S.commands === false
      ? onOff('/' + c.name, OFF, false, () => {}, true)
      : onOff('/' + c.name, c.help.charAt(0).toUpperCase() + c.help.slice(1), r.commands.includes(c.name), on =>
          set('commands', on ? [...r.commands, c.name].sort() : r.commands.filter(k => k !== c.name)),
        );
  const all = course().commands || [];
  const mods = net.lobby.mods.filter(m => w.mods.includes(m.id) && all.some(c => c.mod === m.id));
  const modeNote = note('');
  const say = () => {
    modeNote.textContent =
      r.mode === 'creative' ? 'They have every block, and can fly.' : 'They gather and make what they need.';
  };
  say();
  // the world comes with a list of its own, and staff can choose another
  const crafting = el('div');
  const drawCrafting = () => {
    const back = button('Back to the list it came with', '', () => {
      set('uncraftable', null);
      drawCrafting();
    });
    back.disabled = !r.uncraftable;
    crafting.replaceChildren(
      box(
        "Can't be crafted",
        note(
          'At a crafting table or any workstation. Players can still find these, be given them, or print the ones the Fabricator makes. It counts for staff too, and changes in every group as soon as you save.',
        ),
        craftPicker(r.uncraftable || w.uncraftable, v => {
          const same = v.length === w.uncraftable.length && v.every(k => w.uncraftable.includes(k));
          set('uncraftable', same ? null : [...v].sort());
          back.disabled = same;
        }),
        el('div', { className: 'btns' }, back),
      ),
    );
  };
  drawCrafting();
  return [
    el(
      'div',
      { className: 'cols' },
      el(
        'div',
        {},
        box(
          'Students play in',
          pick(
            [
              ['survival', 'Survival'],
              ['creative', 'Creative'],
            ],
            r.mode,
            v => {
              set('mode', v);
              say();
            },
          ),
          modeNote,
        ),
        box(
          'Students can',
          note('Staff can always do everything.'),
          onOff('Build and break blocks', 'Off: they can only look around', r.build, v => set('build', v)),
          allowed('chat', 'Chat', 'With the others in their world'),
          allowed('console', 'Use the script console', 'Opened with the ` key'),
        ),
        crafting,
      ),
      el(
        'div',
        {},
        box(
          'Commands students can use',
          el('div', { className: 'group', textContent: 'General' }),
          ...all.filter(c => !c.mod).map(cmd),
          ...mods.flatMap(m => [
            el('div', { className: 'group', textContent: m.name }),
            ...all.filter(c => c.mod === m.id).map(cmd),
          ]),
        ),
      ),
    ),
  ];
}

function worldTab(w, d) {
  if (V.deletingAt !== w.id) {
    V.deletingAt = w.id;
    V.deleting = '';
  }
  const name = el('input', {
    value: d.title,
    maxLength: 60,
    oninput: () => {
      d.title = name.value;
      bar();
    },
  });
  const about = box(
    '',
    field('Name', name),
    onOff('Students can see this world', "Turn it off while you're still building", !d.hidden, on => {
      d.hidden = !on;
      bar();
    }),
  );
  // the world every group starts from: go into it, or bring it up to date
  const edit = button('Edit template', 'primary', () => send({ t: 'join', world: w.id, group: '__template__' }));
  const template = (swaps = []) =>
    box(
      'Template',
      note(
        "The world every group starts from. What you build in it reaches the groups that haven't started yet; commands like /weather run in every group's world.",
      ),
      el('div', { className: 'btns' }, edit, ...swaps),
      w.update?.new
        ? note(
            "There's a newer version of this world. Updating replaces the template, with anything you built in it. The old one is kept.",
          )
        : null,
    );
  if (!owner()) return [about, template()];
  // a world made from one that comes with BlockLab can be brought up to date with it
  const swap = (label, site, ask) => sure(label, () => send({ t: 'templateReplace', world: w.id, site }), ask);
  const wanted = new Set();
  const on = button('Turn on', 'primary', () => send({ t: 'worldMods', world: w.id, mods: [...wanted] }));
  on.disabled = true;
  const more = net.lobby.mods.some(m => !w.mods.includes(m.id));
  // deleting asks for the world's name, because it takes away every group's work
  const sure2 = el('input', {
    placeholder: w.title,
    value: V.deleting || '',
    autocomplete: 'off',
    oninput: () => {
      V.deleting = sure2.value;
      gone.disabled = !match();
    },
  });
  const match = () => sure2.value.trim().toLowerCase() === w.title.trim().toLowerCase();
  sure2.dataset.key = 'delete name';
  const remove = () => {
    if (match()) {
      send({ t: 'worldDelete', world: w.id, name: sure2.value });
    }
  };
  const gone = button('Delete world', '', remove);
  gone.disabled = !match();
  const del = box(
    'Delete this world',
    note(
      `It goes away for everyone, with ${w.started ? `the work of the ${plural(w.started, 'group')} that ${w.started === 1 ? 'has' : 'have'} started` : 'its template and groups'}. Students stay on the server, and you can put the world back under Settings.`,
    ),
    el('div', { className: 'addLine' }, field(`Type its name to delete it`, onEnter(sure2, remove)), gone),
  );
  return [
    el(
      'div',
      { className: 'cols' },
      el(
        'div',
        {},
        about,
        template([
          ...(w.update?.new ? [swap('Update template', w.update.site, "Replace what's in it?")] : []),
          ...(w.canUndo ? [swap('Undo update', null, 'Put the old one back?')] : []),
        ]),
      ),
      el(
        'div',
        {},
        box(
          'Mods',
          note('Extra blocks, tools and machines. Once a mod is on it stays on, because things may be built with it.'),
          ...net.lobby.mods.map(m =>
            onOff(
              m.name,
              m.description,
              w.mods.includes(m.id),
              v => {
                v ? wanted.add(m.id) : wanted.delete(m.id);
                on.disabled = !wanted.size;
              },
              w.mods.includes(m.id),
            ),
          ),
          more ? el('div', { className: 'btns' }, on) : null,
          more
            ? note("It goes into the template and every group's world straight away, when nobody is playing.")
            : null,
        ),
        del,
      ),
    ),
  ];
}

function newWorldPage() {
  let type = 'normal';
  const name = el('input', { placeholder: 'Lab 1: Logic gates', maxLength: 60 });
  const ids = (course().worlds || []).map(w => w.id);
  const make = m => {
    V.making = { had: ids.length, ids };
    send({ t: 'worldCreate', title: name.value.trim(), timezone: myZone(), ...m });
  };
  return [
    head('New world'),
    box(
      '',
      field('Name', name),
      el(
        'div',
        { className: 'field cfield' },
        el('span', { textContent: 'Land' }),
        pick(
          [
            ['normal', 'Normal'],
            ['flat', 'Flat'],
            ['empty', 'Empty'],
          ],
          type,
          v => {
            type = v;
          },
        ),
      ),
      el(
        'div',
        { className: 'btns' },
        button('Create', 'primary', () =>
          make({ settings: { ...newWorldSettings, worldType: type }, mods: enabledMods() }),
        ),
        upload('From a world file', '.json,application/json', (text, file) => {
          try {
            const data = JSON.parse(text);
            if (!name.value.trim()) name.value = file.replace(/\.json$/, '');
            make({ data });
          } catch (e) {
            toast('That file is not a BlockLab world.');
          }
        }),
      ),
      note(
        "Students can't see a new world until you turn that on. Build its template first, then put your students in groups.",
      ),
    ),
  ];
}

// ----- the server -----
const ROLE = { owner: 'Owner', staff: 'Staff' };

/** Someone's role as a menu, and a button that takes them off. A new role waits for a yes before anything changes. mine: your own, which you can't change. */
function roleMenu(a, removeLabel, mine = false) {
  const span = el('span', { className: 'roleMenu' });
  const menu = () => {
    const s = el(
      'select',
      { disabled: mine, onchange: () => ask(s.value) },
      ...Object.entries(ROLE).map(([v, t]) => el('option', { value: v, textContent: t, selected: v === a.role })),
    );
    const remove = sure(removeLabel, () => send({ t: 'removeStaff', email: a.email }));
    remove.disabled = mine;
    s.title = remove.title = mine ? "You can't change your own role or remove yourself. Another owner can." : '';
    s.setAttribute('aria-label', `Role of ${a.name || a.email}`);
    span.replaceChildren(s, remove);
  };
  const ask = v => {
    const yes = button(`Make ${v}`, 'primary', () => send({ t: 'staffRole', email: a.email, role: v }));
    span.replaceChildren(yes, button('Keep as is', '', menu));
    yes.focus();
  };
  menu();
  return span;
}

function staffPage() {
  const s = course().staff;
  const d = (V.invite ||= { email: '', role: 'staff' });
  const row = (name, about, end, cls = '') =>
    el(
      'div',
      { className: `worldRow ${cls}` },
      el('span', { className: 'wname' }, name, el('small', { className: 'when', textContent: about })),
      end,
    );
  const invite = () => {
    if (d.email.trim()) {
      V.inviting = d.email.trim().toLowerCase();
      send({ t: 'invite', email: d.email.trim(), role: d.role });
    }
  };
  const email = onEnter(
    el('input', {
      type: 'email',
      placeholder: 'ta@school.edu',
      value: d.email,
      oninput: () => {
        d.email = email.value;
      },
    }),
    invite,
  );
  email.dataset.key = 'invite';
  const form = box(
    'Add someone',
    el(
      'div',
      { className: 'addLine' },
      field('Email', email),
      el(
        'div',
        { className: 'field cfield' },
        el('span', { textContent: 'Role' }),
        pick(Object.entries(ROLE).reverse(), d.role, v => {
          d.role = v;
        }),
      ),
      button('Send invite', 'primary', invite),
    ),
    note(
      "They get an email with a link to choose their name and password. Staff can enter every group's world, edit templates, and manage groups and students. Owners can also make worlds, change the settings here, and add or remove staff.",
    ),
  );
  return [
    head('Staff'),
    form,
    row(`${me().name || me().email} (you)`, me().email, roleMenu(me(), 'Remove', true)),
    ...(s?.accounts || [])
      .filter(a => a.email !== me().email)
      .map(a => row(a.name || a.email, a.email, roleMenu(a, 'Remove'))),
    ...(s?.invites || []).map(i =>
      row(
        i.email,
        `Invited · the link works until ${new Date(i.expires * 1000).toLocaleDateString()}`,
        roleMenu(i, 'Cancel invite'),
        'pending',
      ),
    ),
  ];
}

function studentsPage() {
  const rows = el('div', { className: 'rows' });
  const list = () => {
    const q = V.q.trim().toLowerCase();
    const all = V.students;
    const some = (all || []).filter(
      s => !q || s.name.toLowerCase().includes(q) || s.email.includes(q) || (s.section || '').toLowerCase().includes(q),
    );
    rows.replaceChildren();
    if (!all) return void rows.append(note('Loading…'));
    rows.append(
      note(
        !all.length
          ? 'No students yet. Add them above.'
          : some.length === all.length
            ? plural(all.length, 'student')
            : `${some.length} of ${plural(all.length, 'student')}`,
      ),
    );
    for (const s of some.slice(0, 300)) {
      const remove = sure('Remove', () => send({ t: 'studentRemove', email: s.email }));
      remove.title = "They can't sign in any more, and leave their groups. The groups' worlds stay as they are.";
      rows.append(
        el(
          'div',
          { className: 'worldRow' },
          el(
            'span',
            { className: 'wname' },
            s.name || s.email,
            s.name ? el('small', { className: 'when', textContent: s.email }) : null,
          ),
          (course().sections || []).length
            ? sectionMenu(s.section, 'No section', `Section of ${s.name || s.email}`, v =>
                send({ t: 'studentSection', email: s.email, section: v }),
              )
            : null,
          remove,
        ),
      );
    }
    if (some.length > 300) rows.append(note(`And ${some.length - 300} more. Search to find them.`));
  };
  V.list = list;
  list();
  const text = el('textarea', {
    rows: 3,
    value: V.names || '',
    placeholder: 'Ann Lee, ann.lee@mail.utoronto.ca\nBob Ng, bob.ng@mail.utoronto.ca',
    oninput: () => {
      V.names = text.value;
    },
  });
  const add = t => {
    if (t.trim()) {
      V.sent = true;
      send({ t: 'studentsAdd', text: t });
    }
  };
  text.dataset.key = 'names';
  return [
    head('Students'),
    box(
      'Add students',
      field('One on each line: name, email', text),
      el(
        'div',
        { className: 'btns' },
        button('Add', 'primary', () => add(text.value)),
        upload('Upload a class list', '.csv,.txt,text/csv,text/plain', add),
      ),
      note(
        'A class list is a CSV file with an email column, and a section column if you like. Students sign in with their email and a code sent to it. Put them in groups inside each world. To correct a name, add the same email again.' +
          ((course().sections || []).length || !owner()
            ? ''
            : " Add your sections under Settings, and you can choose each student's here."),
      ),
    ),
    el('div', { className: 'tools cform' }, search('Search by name, email or section', list)),
    rows,
  ];
}

const emailNow = () => {
  const e = course().email || {};
  return {
    method: e.method || 'console',
    from: e.from || '',
    host: e.host || '',
    port: String(e.port || 587),
    security: e.security || 'starttls',
    user: e.user || '',
    password: '',
  };
};

const serverDraft = () =>
  (V.server ||= {
    name: course().name,
    timezone: course().timezone,
    sections: [...(course().sections || [])],
    students: { ...course().students },
    email: emailNow(),
  });

const courseChanged = () =>
  !!V.server &&
  (V.server.name !== course().name ||
    V.server.timezone !== course().timezone ||
    JSON.stringify(V.server.sections) !== JSON.stringify(course().sections || []) ||
    JSON.stringify(V.server.students) !== JSON.stringify(course().students));

const emailChanged = () => !!V.server && JSON.stringify(V.server.email) !== JSON.stringify(emailNow());

function settingsPage() {
  const L = course();
  const d = serverDraft();
  const e = d.email;
  const text = (o, k, props) => {
    const i = el('input', {
      value: o[k],
      ...props,
      oninput: () => {
        o[k] = i.value;
        bar();
      },
    });
    i.dataset.key = `setting ${k}`;
    return i;
  };
  const choose = (k, opts, then) => {
    const x = el(
      'select',
      {
        onchange: () => {
          e[k] = x.value;
          bar();
          then?.();
        },
      },
      ...opts.map(([v, label]) => el('option', { value: v, textContent: label, selected: v === e[k] })),
    );
    return x;
  };
  const link = (label, act) =>
    el('a', {
      href: '#',
      textContent: label,
      onclick: ev => {
        ev.preventDefault();
        act();
      },
    });
  const smtp =
    e.method !== 'smtp'
      ? []
      : [
          el(
            'div',
            { className: 'side3' },
            field('Mail server', text(e, 'host', { placeholder: 'smtp.office365.com' })),
            field('Port', text(e, 'port', { inputMode: 'numeric' })),
            field(
              'Security',
              choose('security', [
                ['starttls', 'STARTTLS (usually port 587)'],
                ['ssl', 'SSL/TLS (usually port 465)'],
                ['none', 'None'],
              ]),
            ),
          ),
          el(
            'div',
            { className: 'side3' },
            field('Username', text(e, 'user', { placeholder: 'you@school.edu', autocomplete: 'off' })),
            field(
              'Password',
              text(e, 'password', {
                type: 'password',
                autocomplete: 'new-password',
                placeholder: L.email?.passwordFromEnv
                  ? `Set on the server ($${L.email.passwordFromEnv})`
                  : L.email?.passwordSaved
                    ? 'Saved. Leave blank to keep it'
                    : 'Password or app password',
              }),
            ),
          ),
          ...(L.email?.passwordSaved && !L.email.passwordFromEnv
            ? [
                el(
                  'div',
                  { className: 'small' },
                  link('Forget the saved password', () =>
                    send({ t: 'emailSet', settings: { method: L.email.method, clearPassword: true } }),
                  ),
                ),
              ]
            : []),
        ];
  const known = v => d.sections.some(x => x.toLowerCase() === v.toLowerCase());
  const sec = el('input', {
    placeholder: 'PRA0101',
    maxLength: 40,
    value: V.newSection || '',
    oninput: () => {
      V.newSection = sec.value;
    },
  });
  sec.dataset.key = 'new section';
  const addSection = () => {
    for (const v of sec.value
      .split(',')
      .map(x => x.trim())
      .filter(Boolean))
      if (!known(v)) d.sections.push(v);
    V.newSection = '';
    sec.value = '';
    draw();
  };
  return [
    head('Settings'),
    box(
      'Course',
      el(
        'div',
        { className: 'side3' },
        field('Name', text(d, 'name', { maxLength: 60, placeholder: 'CSC258 Winter 2027' })),
        field(
          'Time zone for new worlds',
          zoneSelect(d.timezone, v => {
            d.timezone = v;
            bar();
          }),
        ),
      ),
    ),
    box(
      'Sections',
      d.sections.length
        ? el(
            'div',
            { className: 'secList' },
            ...d.sections.map((v, i) =>
              el(
                'span',
                { className: 'secTag' },
                v,
                Object.assign(
                  button('×', '', () => {
                    d.sections.splice(i, 1);
                    draw();
                  }),
                  { title: `Remove ${v}` },
                ),
              ),
            ),
          )
        : null,
      el(
        'div',
        { className: 'addLine' },
        field('Add a section', onEnter(sec, addSection)),
        button('Add', '', addSection),
      ),
      note(
        "Then choose each student's section under Students. A group is in the section its students are in, and lab sessions can be for one section only. Removing a section takes its students out of it.",
      ),
    ),
    box(
      'Students',
      note(
        "What's off here is off in every world. What's on can still be turned off in one world, under its Permissions.",
      ),
      onOff('Make new worlds', 'Never: only owners can make, change or delete a world', false, () => {}, true),
      ...[
        ['tutorial', 'Play the tutorial', "It's in their list of worlds"],
        ['chat', 'Chat', 'With the others in their world'],
        ['console', 'Use the script console', "In worlds where it's turned on"],
        ['commands', 'Use chat commands', 'The ones each world allows'],
      ].map(([k, label, hint]) =>
        onOff(label, hint, d.students[k], v => {
          d.students[k] = v;
          bar();
        }),
      ),
    ),
    ...(L.deleted?.length
      ? [
          box(
            'Deleted worlds',
            note(
              'Putting one back brings back its groups and their work. It stays hidden from students until you show it.',
            ),
            ...L.deleted.map(x =>
              el(
                'div',
                { className: 'worldRow' },
                el(
                  'span',
                  { className: 'wname' },
                  x.title,
                  el('small', {
                    className: 'when',
                    textContent: `Deleted ${new Date(x.at * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })} · ${plural(x.groups, 'group')} had started`,
                  }),
                ),
                button('Put back', '', () => send({ t: 'worldRestore', key: x.key })),
              ),
            ),
          ),
        ]
      : []),
    box(
      'Email',
      note('How students get their sign-in codes and new staff get their invites.'),
      field(
        'Send by',
        choose(
          'method',
          [
            ['console', "Don't email (codes show in the server console)"],
            ['smtp', 'SMTP mail server'],
            ['sendmail', "This machine's sendmail"],
          ],
          draw,
        ),
      ),
      e.method === 'console'
        ? null
        : field('From', text(e, 'from', { placeholder: 'CSC258 BlockLab <you@school.edu>' })),
      ...smtp,
      el(
        'div',
        { className: 'btns' },
        button('Send me a test email', '', () => {
          if (emailChanged()) toast('Save your changes first, then send a test.');
          else send({ t: 'emailTest' });
        }),
      ),
    ),
  ];
}

// ----- what the server sends back -----
export function staffEvent(msg) {
  if (msg.t === 'groups') {
    V.groups[msg.world] = msg.groups;
    const w = course().worlds?.find(x => x.id === msg.world);
    if (w) {
      w.online = msg.groups.reduce((n, g) => n + g.online, 0);
      w.groups = msg.groups.length;
      w.started = msg.groups.filter(g => g.started).length;
      w.noSection = msg.groups.filter(g => !g.section).length;
      w.sections = [...new Set(msg.groups.map(g => g.section).filter(Boolean))].sort();
      side();
    }
  } else if (msg.t === 'students') {
    V.students = msg.students;
    if (V.sent) {
      V.sent = false;
      V.names = '';
    }
  } else if (msg.t === 'notice') {
    if (msg.message === 'Saved.' && V.saving) {
      delete V.drafts[V.saving];
      V.saving = V.open = null;
    }
    // the saved ones come next, with the lobby
    if (V.server && msg.message === 'Email settings saved.') delete V.server.email;
    if (V.server && msg.message === 'Course settings saved.') {
      delete V.server.name;
      delete V.server.timezone;
      delete V.server.sections;
      delete V.server.students;
    }
    return;
  }
  const here =
    V.page === 'students'
      ? msg.t === 'students'
      : V.page === 'world' && V.tab === 'groups' && (msg.t === 'students' || msg.world === V.id);
  if (here) draw();
}

/** Who's playing changes while staff watch: look again now and then. */
setInterval(() => {
  if (
    !$('courseScreen').classList.contains('hidden') &&
    V.page === 'world' &&
    V.tab === 'groups' &&
    document.visibilityState === 'visible' &&
    !page().querySelector('[data-sure]')
  )
    send({ t: 'groups', world: V.id });
}, 10000);
