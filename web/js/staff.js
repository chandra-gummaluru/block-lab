// What course staff see when they've signed in: the worlds and the server's people and settings down the left, the
// one that's picked on the right.
import { $, showScreen, toast } from './ui.js';
import { G } from './state.js';
import { hooks } from './engine.js';
import { net, send } from './net.js';
import { COVERS, chapterView, leather } from './books.js';
import { makeBook } from './book.js';
import { bigWindow } from './mods.js';
import { NEEDS, button, craftPicker, el, enabledMods, field, needsOf, newWorldSettings, pix, signOut } from './save.js';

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
  const did = net.lobby.did;
  if (did?.t === 'chapterSave') V.chapter = null;
  // a new book opens, for its title and chapters
  if (did?.t === 'bookSave' && V.newBook) {
    V.newBook = false;
    V.book = did.book;
  }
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
      done: '.......... .........o ........oo .......oo. oo....oo.. .oo..oo... ..oooo.... ...oo..... .......... ..........',
      pending:
        '...oooo... .oo....oo. .o..o...o. o...o....o o...o....o o...oooo.o o........o .o......o. .oo....oo. ...oooo...',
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
      books: Object.fromEntries((w.books || []).map(b => [b.id, { off: b.off, first: b.first }])),
    }),
  );

/** What's being changed about a world. Its books can change by themselves meanwhile (one added, one taken away), so those follow. */
function draft(w) {
  const f = fresh(w);
  const d = (V.drafts[w.id] ||= f);
  d.books = Object.fromEntries(
    Object.entries(f.books).map(([id, b]) => [id, { off: b.off, first: d.books[id]?.first ?? b.first }]),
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
  const looseRows = el('div', { className: 'rows' });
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
    looseRows.replaceChildren();
    const q = V.q.trim().toLowerCase();
    const has = (...t) => !q || t.some(x => (x || '').toLowerCase().includes(q));
    if (!groups || !everyone) return void rows.append(note('Loading…'));
    const loose = everyone.filter(s => !s.groups[w.id]);
    if (!groups.length)
      rows.append(
        note(
          everyone.length
            ? 'No groups yet. Add one, upload a file with all of them, or type a group beside each student below.'
            : 'No groups yet. Add one, or upload a file with all of them.',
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
    if (out.length) looseRows.append(title(`Not in a group (${loose.length})`));
    for (const s of out.slice(0, 100)) {
      const g = groupBox();
      g.dataset.key = `group ${s.email}`;
      // on to the next student
      const add = () => {
        if (!g.value.trim()) return;
        put(s.email, g.value.trim());
        const boxes = [...looseRows.querySelectorAll('.gid')];
        const next = boxes[boxes.indexOf(g) + 1];
        if (next) next.focus();
        else g.blur();
      };
      looseRows.append(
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
          button('Add', 'primary', add),
        ),
      );
    }
    if (out.length > 100) looseRows.append(note(`And ${out.length - 100} more. Search to find them.`));
  };
  V.list = list;
  list();
  // a new group, written out: its name, and who's in it
  const N = (V.newGroup ||= { id: '', members: '' });
  const id = el('input', {
    value: N.id,
    placeholder: 'g01',
    maxLength: 40,
    oninput: () => {
      N.id = id.value;
    },
  });
  id.dataset.key = 'new group';
  const members = el('textarea', {
    rows: 3,
    value: N.members,
    placeholder: 'ann.lee@mail.utoronto.ca\nbob.ng@mail.utoronto.ca',
    oninput: () => {
      N.members = members.value;
    },
  });
  members.dataset.key = 'new members';
  const add = () => {
    const g = id.value.trim();
    if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$/.test(g))
      return toast('Give the group a name of letters and digits, like g01.');
    const lines = members.value
      .split(/[\n,;]/)
      .map(x => x.trim())
      .filter(Boolean);
    if (!lines.length) return toast('Write at least one student.');
    const emails = [];
    for (const x of lines) {
      // an email, or the name of a student who's on the server
      const named = (everyone || []).filter(s => (s.name || '').toLowerCase() === x.toLowerCase());
      if (/^\S+@\S+\.\S+$/.test(x)) emails.push(x);
      else if (named.length === 1) emails.push(named[0].email);
      else
        return toast(
          `${x} isn't ${named.length ? 'the name of only one student' : 'a student here'}. Use their email.`,
        );
    }
    send({ t: 'groupsUpload', world: w.id, data: { [g]: emails } });
    V.newGroup = null;
    V.adding = false;
    draw();
  };
  const useFile = (data, replace) => {
    V.groupsFile = null;
    send({ t: 'groupsUpload', world: w.id, data, replace });
    draw();
  };
  const file = V.groupsFile?.world === w.id ? V.groupsFile : null;
  const buttons = file
    ? box(
        'Upload groups',
        note(`Add what's in ${file.name} to the groups there are now, or replace them all with it?`),
        el(
          'div',
          { className: 'btns' },
          button('Add', 'primary', () => useFile(file.data, false)),
          button('Replace them all', '', () => useFile(file.data, true)),
          button('Cancel', '', () => {
            V.groupsFile = null;
            draw();
          }),
        ),
      )
    : V.adding
      ? box(
          'Add a group',
          field('Name', id),
          field('Students, one on each line', members),
          el(
            'div',
            { className: 'btns' },
            button('Add', 'primary', add),
            button('Cancel', '', () => {
              V.adding = false;
              draw();
            }),
          ),
        )
      : el(
          'div',
          { className: 'cform' },
          el(
            'div',
            { className: 'btns' },
            button('+ Add', 'primary', () => {
              V.adding = true;
              draw();
            }),
            upload('Upload a groups file', '.json,application/json', (text, name) => {
              let data;
              try {
                data = JSON.parse(text);
              } catch (e) {
                return void toast(`${name} is not valid JSON.`);
              }
              // (a teams file always takes the place of what there is)
              if (!groups?.length || data?.format === 'blocklab-teams') return useFile(data, false);
              V.groupsFile = { world: w.id, name, data };
              draw();
            }),
            groups?.length
              ? button('Download', '', () =>
                  download(
                    `${w.id}-groups.json`,
                    Object.fromEntries(
                      groups.map(g => [g.id, g.section ? { section: g.section, members: g.members } : g.members]),
                    ),
                  ),
                )
              : null,
          ),
          note(
            'A groups file has every group and its students: {"g01": ["ann@school.edu", "bob@school.edu"], "g02": ["cat@school.edu"]}',
          ),
        );
  return [
    el('div', { className: 'tools cform' }, search('Search by group, section, name or email', list)),
    ids,
    rows,
    buttons,
    looseRows,
  ];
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
              button('+ Add', 'primary', () => {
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

/** Every book there is to give: { b, id (what /give calls it), title }. A lab manual is a book for each lab. */
const allBooks = w =>
  (w.books || [])
    .filter(b => !b.off && b.chapters.length)
    .flatMap(b =>
      b.volumes
        ? b.chapters.map(c => ({ b, id: c.id, title: c.title }))
        : [{ b, id: b.id.split(':').pop(), title: b.title }],
    );

/** The book a scheduled change gives to everyone, if that's all it does. */
const givenBy = (w, ev) => {
  const m =
    ev.action === 'commands' && ev.commands?.length === 1 && ev.commands[0].match(/^\/give (?:everyone|all) (\S+)$/);
  return m ? allBooks(w).find(x => x.id === m[1]) : null;
};

const giving = (x, at, section) => ({
  at,
  action: 'commands',
  note: '',
  commands: [`/give everyone ${x.id}`],
  ...(section ? { section } : {}),
});

const sayEvent = (w, ev) =>
  ev.note ||
  (givenBy(w, ev) ? `Give students ${givenBy(w, ev).title}` : '') ||
  (ev.action === 'groups'
    ? `Switch to the teams for ${ev.label || 'the next evaluation'}`
    : ev.action === 'commands'
      ? (ev.commands || []).join(', ') || 'Nothing yet'
      : WHAT[ev.action]);

function eventsBox(w, d) {
  const books = allBooks(w);
  const eventRow = ev => {
    const open = V.open === d.events.indexOf(ev);
    const gives = givenBy(w, ev);
    const redo = () => {
      delete ev.done;
      bar();
    };
    SIDE ||= pictures();
    const state = el('span', {
      className: ev.done ? 'evState done' : 'evState',
      title: ev.done ? 'Done' : 'Pending',
      innerHTML: SIDE[ev.done ? 'done' : 'pending'],
    });
    state.setAttribute('role', 'img');
    state.setAttribute('aria-label', state.title);
    const line = el(
      'div',
      { className: 'worldRow' },
      state,
      el('span', { className: 'evTime', textContent: sayTime(ev.at) }),
      el('span', { className: 'wname', textContent: sayEvent(w, ev) }),
      ev.section ? el('span', { className: 'dim', textContent: ev.section }) : null,
      button(open ? 'Close' : 'Edit', '', () => {
        V.open = open ? null : d.events.indexOf(ev);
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
    const is = gives ? 'book' : ev.action;
    const what = WHAT[is]
      ? el(
          'select',
          {
            onchange: () => {
              const v = what.value;
              ev.action = v === 'book' ? 'commands' : v;
              if (v === 'book') {
                // the first one that isn't on the list yet
                const out = d.events.map(e => givenBy(w, e)?.id);
                const x = books.find(k => !out.includes(k.id) && !d.books[k.b.id].first) || books[0];
                ev.commands = giving(x).commands;
              } else if (v === 'commands') ev.commands = [];
              redo();
              draw();
            },
          },
          ...Object.entries(WHAT)
            .filter(([k]) => k !== 'book' || books.length)
            .map(([v, t]) => el('option', { value: v, textContent: t, selected: v === is })),
        )
      : null;
    const which = gives
      ? el(
          'select',
          {
            onchange: () => {
              ev.commands = giving(books[which.value]).commands;
              redo();
              draw();
            },
          },
          ...books.map((x, i) => el('option', { value: i, textContent: x.title, selected: x.id === gives.id })),
        )
      : null;
    const sections = [...new Set([...(course().sections || []), ev.section])].filter(Boolean);
    const lines =
      ev.action === 'commands' && !gives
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
    // the books of the same set that come after it, and aren't on the list for these students
    const rest = gives?.b.volumes
      ? books
          .filter(x => x.b === gives.b)
          .slice(gives.b.chapters.findIndex(c => c.id === gives.id) + 1)
          .filter(x => !d.events.some(e => givenBy(w, e)?.id === x.id && (e.section || '') === (ev.section || '')))
      : [];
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
          what ? field('What happens', what) : null,
          which ? field('Book', which) : field('Name', name),
          ev.action === 'commands' && sections.length
            ? field(
                'Who',
                sectionMenu(ev.section, 'Every group', 'Who it is for', v => {
                  if (v) ev.section = v;
                  else delete ev.section;
                  redo();
                  draw();
                }),
              )
            : null,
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
          rest.length
            ? button('Give the rest a week apart', '', () => {
                rest.forEach((x, i) => d.events.push(giving(x, later(ev.at, 7 * (i + 1)), ev.section)));
                draw();
              })
            : null,
          button('Remove', '', () => {
            d.events.splice(d.events.indexOf(ev), 1);
            V.open = null;
            draw();
          }),
        ),
      ),
    );
  };
  const rows = [...d.events].sort((a, b) => (a.at || '').localeCompare(b.at || '')).map(eventRow);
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
      button('+ Add', 'primary', () => {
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

/** A time some days later (its hour stays the same). */
const later = (at, days) => {
  const t = new Date(`${at}:00Z`);
  t.setUTCDate(t.getUTCDate() + days);
  return t.toISOString().slice(0, 16);
};

function booksTab(w, d) {
  if (V.chapter) return [chapterBox(w)];
  const cover = c => {
    const x = el('span', { className: 'spine' });
    x.style.setProperty('--c', c);
    return x;
  };
  const remove = (b, c) =>
    sure(
      'Delete',
      () => send({ t: 'bookRemove', world: w.id, book: b.id, ...(c ? { chapter: c.id } : {}) }),
      'Delete it for everyone?',
    );
  const bookBox = b => {
    if (b.volumes)
      return b.chapters.map((c, n) =>
        el(
          'div',
          { className: 'worldRow chapterRow' },
          cover(COVERS[n % COVERS.length]),
          el('span', { className: 'wname', textContent: c.title }),
          button('Edit', '', () => openChapter(w, b, c.id)),
          remove(b, c),
        ),
      );
    // a book of one chapter that came with the game or a mod opens straight away; the others show their chapters
    const single = !b.own && b.chapters.length === 1;
    const open = !single && V.book === b.id;
    const line = el(
      'div',
      { className: 'worldRow chapterRow' },
      cover(b.color),
      el('span', { className: 'wname', textContent: b.title }),
      button(open ? 'Close' : 'Edit', '', () => {
        if (single) return openChapter(w, b, b.chapters[0].id);
        V.book = open ? null : b.id;
        draw();
      }),
      remove(b),
    );
    if (!open) return [line];
    if (!b.own)
      return [
        line,
        el(
          'div',
          { className: 'evEdit ownBook' },
          ...b.chapters.map(c =>
            el(
              'div',
              { className: 'worldRow chapterRow' },
              el('span', { className: 'wname', textContent: c.title }),
              button('Edit', '', () => openChapter(w, b, c.id)),
            ),
          ),
        ),
      ];
    const name = el('input', {
      value: b.title,
      maxLength: 60,
      onchange: () => {
        if (name.value.trim()) send({ t: 'bookSave', world: w.id, book: b.id, title: name.value });
      },
    });
    return [
      line,
      el(
        'div',
        { className: 'evEdit ownBook' },
        field('Title', name),
        ...b.chapters.map((c, n) =>
          el(
            'div',
            { className: 'worldRow chapterRow' },
            el('span', { className: 'wname', textContent: c.title }),
            Object.assign(
              button('↑', 'x', () => send({ t: 'chapterMove', world: w.id, book: b.id, chapter: c.id, by: -1 })),
              { title: 'Move up', disabled: !n },
            ),
            button('Edit', '', () => openChapter(w, b, c.id)),
          ),
        ),
        el(
          'div',
          { className: 'btns' },
          button('+ Add a chapter', 'primary', () => {
            V.chapter = { world: w.id, book: b.id, id: null, text: '', pictures: {} };
            draw();
          }),
        ),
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
      ),
    ];
  };
  const books = w.books || [];
  // whole books, and single volumes of a set
  const gone = books.flatMap(b =>
    b.off ? [{ b, title: b.title }] : (b.gone || []).map(c => ({ b, title: c.title, chapter: c.id })),
  );
  return [
    box(
      'Books',
      ...books.filter(b => !b.off).flatMap(bookBox),
      el(
        'div',
        { className: 'btns' },
        button('+ Add', 'primary', () => {
          V.newBook = true;
          send({ t: 'bookSave', world: w.id, title: 'New book' });
        }),
      ),
      note(
        "Students don't have a new book until you give it to them. To give one on a date you choose, add it on the Schedule tab. If someone loses one, join their world and type, for example, /give Ann lab 3.",
      ),
    ),
    gone.length
      ? box(
          'Deleted books',
          ...gone.map(({ b, title, chapter }) =>
            el(
              'div',
              { className: 'worldRow' },
              el('span', { className: 'wname', textContent: title }),
              button('Put back', '', () =>
                send({ t: 'bookRestore', world: w.id, book: b.id, ...(chapter ? { chapter } : {}) }),
              ),
            ),
          ),
        )
      : null,
  ].filter(Boolean);
}

function openChapter(w, b, id) {
  V.wanted = { world: w.id, book: b.id, id };
  send({ t: 'chapterGet', world: w.id, book: b.id, chapter: id });
}

/** Read a chapter the way students will. */
function preview(text, pictures, color = COVERS[0]) {
  if (!text.trim()) return;
  makeBook(bigWindow('', 'Book', 'bookWin')).show({ cover: leather(color), ...chapterView(text, pictures) });
}

/** A chapter being written: of the staff's own books, or this world's version of one that came with it. */
function chapterBox(w) {
  const c = V.chapter;
  const b = w.books.find(x => x.id === c.book);
  if (!b) {
    V.chapter = null;
    return note('');
  }
  // there's nothing to cancel until something's changed (to leave it as it is, they press the tab)
  const cancel = button('Cancel', '', () => {
    V.chapter = null;
    draw();
  });
  c.was ??= c.text;
  c.changed = () => cancel.classList.toggle('hidden', c.text === c.was);
  c.changed();
  const area = el('textarea', {
    rows: 18,
    className: 'writing',
    value: c.text,
    spellcheck: true,
    placeholder: '# Week 1: Getting Started\n\nWrite the chapter here.\n\n## A heading\n\n- a list\n- of things',
    oninput: () => {
      c.text = area.value;
      c.changed();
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
          c.changed();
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
    note(
      `The first line is the title. Pictures go in where the cursor is.${b.own ? '' : ' What you change is for this world only.'}`,
    ),
    el(
      'div',
      { className: 'btns' },
      button(b.own ? 'Save chapter' : 'Save', 'primary', () =>
        send({ t: 'chapterSave', world: w.id, book: b.id, chapter: c.id, text: c.text }),
      ),
      button('Preview', '', () => preview(c.text, c.pictures, b.color)),
      el('label', { className: 'filebtn' }, 'Upload text or pictures', file),
      cancel,
      c.id && b.own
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
    c.changed();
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
  // typed as a list, so that it can have any command a mod adds
  const known = (course().commands || []).filter(c => !c.mod || w.mods.includes(c.mod)).map(c => c.name);
  const unknown = note('');
  const check = () => {
    const odd = r.commands.filter(k => !known.includes(k)).map(k => '/' + k);
    unknown.textContent = odd.length
      ? `Not a command students can use in this world: ${odd.join(', ')}. Check the spelling, that its mod is on, and that it isn't only for staff.`
      : '';
  };
  const commands = el('textarea', {
    rows: Math.max(4, r.commands.length + 1),
    value: r.commands.map(k => '/' + k).join('\n'),
    placeholder: '/who\n/weather',
    spellcheck: false,
    oninput: () => {
      const names = commands.value
        .split(/[\n,]|\s(?=\/)/)
        .map(x => x.trim().replace(/^\/+/, '').toLowerCase())
        .filter(Boolean);
      set('commands', [...new Set(names)].sort());
      commands.rows = Math.max(4, commands.value.split('\n').length + 1);
    },
    // (once they're done typing, not at every letter)
    onchange: check,
  });
  commands.dataset.key = 'commands';
  check();
  const modeNote = note('');
  const say = () => {
    modeNote.textContent =
      r.mode === 'creative' ? 'They have every block, and can fly.' : 'They gather and make what they need.';
  };
  say();
  const needsNote = note('');
  const sayNeeds = () => {
    const mins = Math.round(13 / (r.needs ?? w.needs ?? 1));
    needsNote.textContent = `A full bar lasts about ${mins} minutes of walking. Groups that have started get this too, and it counts for staff.`;
  };
  sayNeeds();
  // the world comes with a list of its own, and staff can choose another
  const crafting = el('div');
  const drawCrafting = () => {
    const back = button('Back to the original list', '', () => {
      set('uncraftable', null);
      drawCrafting();
    });
    back.hidden = !r.uncraftable;
    crafting.replaceChildren(
      box(
        "Can't be made",
        note('Players can still find these or be given them. It counts for staff too.'),
        craftPicker(
          r.uncraftable || w.uncraftable,
          v => {
            const same = v.length === w.uncraftable.length && v.every(k => w.uncraftable.includes(k));
            set('uncraftable', same ? null : [...v].sort());
            back.hidden = same;
          },
          back,
        ),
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
          'How fast food, water and energy go down',
          pick(NEEDS, needsOf(r.needs ?? w.needs ?? 1), v => {
            set('needs', v === needsOf(w.needs ?? 1) ? null : v);
            sayNeeds();
          }),
          needsNote,
        ),
        crafting,
      ),
      el(
        'div',
        {},
        box(
          'Commands students can use',
          field('One on each line', commands),
          unknown,
          note("Commands from this world's mods work too. Type /help in the world to see them all."),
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
    w.by ? note(`Made by ${w.by}, a student.`) : null,
  );
  // the world every group starts from: go into it, or put a file in its place (which asks first when there's one already)
  const edit = button(w.made ? 'Edit template' : 'Create template', 'primary', () =>
    send({ t: 'join', world: w.id, group: '__template__' }),
  );
  const put = data => {
    V.newTemplate = null;
    send({ t: 'templateReplace', world: w.id, data });
  };
  const file = upload('Upload template', '.json,application/json', (text, name) => {
    let data = null;
    try {
      data = JSON.parse(text);
    } catch (e) {
      // (said below)
    }
    if (data?.format !== 'blocklab-world') return toast('That file is not a BlockLab world.');
    if (!w.made) return put(data);
    V.newTemplate = { world: w.id, name, data };
    draw();
  });
  const chosen = V.newTemplate?.world === w.id ? V.newTemplate : null;
  const template = box(
    'Template',
    note(
      "The world every group starts from. What you build in it reaches the groups that haven't started yet; commands like /weather run in every group's world.",
    ),
    chosen ? note(`Replace the template, and everything built in it, with ${chosen.name}?`) : null,
    chosen
      ? el(
          'div',
          { className: 'btns' },
          button('Replace', 'primary', () => put(chosen.data)),
          button('Cancel', '', () => {
            V.newTemplate = null;
            draw();
          }),
        )
      : el('div', { className: 'btns' }, edit, owner() ? file : null),
  );
  if (!owner()) return [about, template];
  // the mods in this world, and the ones on the server that could be
  const modRow = (m, b) =>
    el(
      'div',
      { className: 'line' },
      el('span', {}, m.name, m.description ? el('small', { textContent: m.description }) : null),
      b,
    );
  const has = w.mods.map(id => net.lobby.mods.find(m => m.id === id) || { id, name: id });
  const others = net.lobby.mods.filter(m => !w.mods.includes(m.id));
  const adding = V.addingMod === w.id;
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
      `It goes away for everyone, with ${w.started ? `the work of the ${plural(w.started, 'group')} that ${w.started === 1 ? 'has' : 'have'} started` : 'its template and groups'}. Students stay on the server.`,
    ),
    el('div', { className: 'addLine' }, field(`Type its name to delete it`, onEnter(sure2, remove)), gone),
  );
  return [
    el(
      'div',
      { className: 'cols' },
      el('div', {}, about, template),
      el(
        'div',
        {},
        box(
          'Mods',
          note(has.length ? 'Extra blocks, tools and machines in this world.' : 'This world has no mods.'),
          ...has.map(m =>
            modRow(
              m,
              sure('Remove', () => send({ t: 'worldMods', world: w.id, off: [m.id] }), 'Remove it, and what it added?'),
            ),
          ),
          el(
            'div',
            { className: 'btns' },
            button(adding ? 'Close' : '+ Add', adding ? '' : 'primary', () => {
              V.addingMod = adding ? null : w.id;
              draw();
            }),
          ),
          ...(adding
            ? [
                ...others.map(m =>
                  modRow(
                    m,
                    button('Add', 'primary', () => {
                      V.addingMod = null;
                      send({ t: 'worldMods', world: w.id, mods: [m.id] });
                    }),
                  ),
                ),
                note(
                  `${others.length ? '' : 'This world has every mod on the server. '}To put another one on this list, copy its folder into the server's mods folder and restart BlockLab.`,
                ),
              ]
            : []),
          note("Adding or removing one changes the template and every group's world, when nobody is playing."),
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
        button('Add', 'primary', addSection),
      ),
      note(
        "Then choose each student's section under Students. A group is in the section its students are in, and lab sessions can be for one section only. Removing a section takes its students out of it.",
      ),
    ),
    box(
      'Students',
      ...[
        ['worlds', 'Make new worlds', 'Up to three each, to share with classmates. They never change yours'],
        ['tutorial', 'Play the tutorial', "It's in their list of worlds"],
        ['groups', 'Manage groups in their own worlds', 'Who can join the worlds they made'],
      ].map(([k, label, hint]) =>
        onOff(label, hint, d.students[k], v => {
          d.students[k] = v;
          bar();
        }),
      ),
    ),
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
