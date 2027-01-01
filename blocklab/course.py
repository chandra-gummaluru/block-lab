"""A course's BlockLab server: who may sign in, which worlds there are, and whose copy of a world each person plays in.

One server runs one course. Everything lives in the course folder:

    course.json            settings: the course name, where the roster is, how to send email (see docs/COURSE.md)
    staff.json             staff accounts (passwords stored as scrypt hashes) and open invites
    sessions.json          who is signed in (tokens stored as hashes)
    worlds/<id>/world.json a world: its title, whether students can see it, its time zone, and each group's section
    worlds/<id>/groups.json     which group each student is in ({"email": "group"}); staff edit it in the game
    worlds/<id>/template.json   the world every copy starts from (staff can edit it)
    worlds/<id>/copies/<group>.json   one group's own copy, made the first time someone in the group joins

Students sign in with an email on the roster and a one-time code sent to that email. Staff sign in with a password;
the server owner invites them. A world's groups map each student's email to a group; students in it play in
their group's copy, students not in it cannot join that world. Staff can enter any group's copy, or the template.
Anyone in a world's groups may sign in even if the roster file doesn't list them, so staff can add a student by hand.
"""

import csv
import hashlib
import hmac
import json
import os
import re
import shutil
import secrets
import smtplib
import socket
import subprocess
import threading
import time
from datetime import date, datetime, timedelta
from email.message import EmailMessage

from . import books, emails, mods
from pathlib import Path
from zoneinfo import ZoneInfo

EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
WORLD_ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
# What students may do in a world, and when. Staff are never limited.
BUILTIN_COMMANDS = {
    'who': 'list who is here',
    'time': 'set the time of day',
    'weather': 'set the weather',
    'season': 'set the season',
    'mode': 'switch creative/survival',
}
DEFAULT_RULES = {
    'mode': None,
    'commands': ['who'],
    'schedule': {'limit': False, 'sessions': [], 'from': '', 'until': ''},
    'uncraftable': None,  # what can't be made, by name (None: what the world itself says)
    'needs': None,  # how fast food, water and energy go down: 1 as usual (None: what the world itself says)
}
# What the whole server lets students do. Worlds: make some of their own (never change the course's). Groups: say who's in
# those. Chat and the commands each world allows aren't here: students always have them.
STUDENTS = {'worlds': False, 'tutorial': True, 'groups': False}
MAX_OWN_WORLDS, MAX_OWN_MEMBERS = 3, 30  # how many worlds a student can have, and how many people in one
DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
ITEM_RE = re.compile(r'^[a-z0-9_:-]{1,80}$')
TIME_RE = re.compile(r'^([01]?\d|2[0-3]):([0-5]\d)$')
COMMAND_RE = re.compile(r'^[a-z][a-z0-9_-]{0,30}$')
SECTION_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}$')
DEFAULT_TZ = 'America/Toronto'  # for courses that never chose a time zone
MAX_TEMPLATE_COMMANDS = 200  # how many commands run in the template are kept for copies that aren't open


def clean_section(s):
    """A course section, like PRA0101 ('' for none)."""
    s = str(s or '').strip()
    if s and not SECTION_RE.match(s):
        raise CourseError(
            f'"{s[:40]}" is not a section. Use letters, digits, spaces, - _ or . (up to 40), like PRA0101.'
        )
    return s


def same_section(a, b):
    return a.casefold() == b.casefold()


def _minutes(t):
    m = TIME_RE.match(str(t or '').strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _date(d):
    try:
        return date.fromisoformat(str(d)) if d else None
    except ValueError:
        return None


def clean_rules(new, old=None):
    """Check rules from the settings form. Raises CourseError with something readable."""
    if not isinstance(new, dict):
        raise CourseError('Bad world rules.')
    r = json.loads(json.dumps(old or DEFAULT_RULES))
    if 'mode' in new:
        if new['mode'] not in (None, 'creative', 'survival'):
            raise CourseError('Game mode is creative or survival.')
        r['mode'] = new['mode']
    if 'uncraftable' in new:
        items = new['uncraftable']
        if items is not None:
            items = sorted({str(i) for i in items if ITEM_RE.match(str(i))})[:2000]
        r['uncraftable'] = items
    if 'needs' in new:
        n = new['needs']
        if n is not None and (isinstance(n, bool) or not isinstance(n, (int, float)) or not 0.1 <= n <= 5):
            raise CourseError('How fast food, water and energy go down is a number from 0.1 to 5.')
        r['needs'] = n
    if 'commands' in new:
        cmds = [str(c).strip().lstrip('/').lower() for c in (new['commands'] or []) if str(c).strip()]
        bad = [c for c in cmds if not COMMAND_RE.match(c)]
        if bad:
            raise CourseError(f'"{bad[0]}" is not a command name.')
        r['commands'] = sorted(set(cmds))
    if 'schedule' in new:
        sc = new['schedule'] or {}
        sessions = []
        for i, x in enumerate(sc.get('sessions') or [], 1):
            days = sorted({int(d) for d in (x.get('days') or []) if str(d).isdigit() and 0 <= int(d) <= 6})
            a, b = _minutes(x.get('start')), _minutes(x.get('end'))
            if not days:
                raise CourseError(f'Session {i}: pick at least one day.')
            if a is None or b is None:
                raise CourseError(f'Session {i}: times look like 14:00.')
            if b <= a:
                raise CourseError(f'Session {i}: it has to end after it starts.')
            s = {'days': days, 'start': f'{a // 60:02d}:{a % 60:02d}', 'end': f'{b // 60:02d}:{b % 60:02d}'}
            section = clean_section(x.get('section'))
            # only groups in this section; without one, every group
            if section:
                s['section'] = section
            sessions.append(s)
        frm, until = str(sc.get('from') or ''), str(sc.get('until') or '')
        if frm and not _date(frm):
            raise CourseError('The "from" date looks like 2027-01-11.')
        if until and not _date(until):
            raise CourseError('The "until" date looks like 2027-04-09.')
        if frm and until and _date(until) < _date(frm):
            raise CourseError('The "until" date is before the "from" date.')
        limit = bool(sc.get('limit'))
        if limit and not sessions:
            raise CourseError('Add at least one session, or let students in any time.')
        r['schedule'] = {'limit': limit, 'sessions': sessions, 'from': frm, 'until': until}
    return r


EVENT_ACTIONS = ('commands', 'open', 'close', 'groups')
AT_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$')


def event_id(ev):
    """An event's id comes from what it is, so changing its time or what it does makes it a new event (it runs again)."""
    # not its name: renaming it doesn't make it run again
    what = [ev['at'], ev['action'], ev.get('commands', []), 0, '', ev.get('groups', {})]
    if ev.get('section'):
        what.append(ev['section'])
    if ev.get('sections'):
        what.append(ev['sections'])
    key = json.dumps(what, sort_keys=True)
    return hashlib.sha1(key.encode()).hexdigest()[:10]


def clean_events(new, old=()):
    """Check the scheduled changes from the settings form. Each: {at: 'YYYY-MM-DDTHH:MM', action, commands, lab,
    note}. action: 'commands' (chat commands run in the template and every group's copy, or with a section in the copies
    of its groups), 'open' (students can see the world), 'close' (they can't), 'groups' (switch to the teams of a later evaluation, from a teams file: {groups: {email: team}, label}).
    """
    if not isinstance(new, list):
        raise CourseError('Bad scheduled changes.')
    if len(new) > 200:
        raise CourseError('That\'s too many scheduled changes (200 at most).')
    done = {e.get('id'): e.get('done') for e in old if isinstance(e, dict)}
    out = []
    for i, e in enumerate(new, 1):
        if not isinstance(e, dict):
            raise CourseError(f'Scheduled change {i} is not right.')
        at = str(e.get('at') or '').strip()[:16]
        if not AT_RE.match(at):
            raise CourseError(f'Scheduled change {i}: pick a date and a time.')
        try:
            datetime.strptime(at, '%Y-%m-%dT%H:%M')
        except ValueError:
            raise CourseError(f'Scheduled change {i}: {at} is not a date and time.')
        # (from when books had dates of their own)
        if e.get('action') == 'lab':
            e = {**e, 'action': 'commands', 'commands': [f'/give everyone lab{int(e.get("lab") or 0)}']}
        action = e.get('action')
        if action not in EVENT_ACTIONS:
            raise CourseError(f'Scheduled change {i}: choose what it does.')
        ev = {'at': at, 'action': action, 'note': str(e.get('note') or '').strip()[:120]}
        if action == 'commands':
            raw = e.get('commands') or []
            if isinstance(raw, str):
                raw = raw.split('\n')
            cmds = []
            for c in raw:
                c = str(c).strip()
                if not c:
                    continue
                if not c.startswith('/'):
                    c = '/' + c
                if not COMMAND_RE.match(c[1:].split()[0].lower() if c[1:].split() else ''):
                    raise CourseError(f'Scheduled change {i}: "{c}" is not a command.')
                cmds.append(c[:300])
            if not cmds:
                raise CourseError(f'Scheduled change {i}: add at least one command, like /weather rain.')
            if len(cmds) > 20:
                raise CourseError(f'Scheduled change {i}: 20 commands at most.')
            ev['commands'] = cmds
            if clean_section(e.get('section')):
                ev['section'] = clean_section(e['section'])
        if action == 'groups':
            m, _ = parse_groups(e.get('groups') or {})
            if not m:
                raise CourseError(f'Scheduled change {i}: it has no teams.')
            ev['groups'] = m
            ev['label'] = str(e.get('label') or '').strip()[:60]
            sections = {
                str(g): clean_section(x) for g, x in (e.get('sections') or {}).items() if str(g) in m.values() and x
            }
            if sections:
                ev['sections'] = sections
        ev['id'] = event_id(ev)
        if done.get(ev['id']):
            ev['done'] = done[ev['id']]
        out.append(ev)
    return sorted(out, key=lambda x: x['at'])


def clean_books(new):
    """Check the Books tab's settings: {book: {'off': it isn't in this world, 'first': whether everybody gets it when they
    first come in}}.
    """
    if not isinstance(new, dict) or len(new) > 60 or not all(isinstance(b, dict) for b in new.values()):
        raise CourseError('Bad books.')
    return {str(k): {x: bool(b[x]) for x in ('off', 'first') if b.get(x) is not None} for k, b in new.items()}


def free_name(title, taken, otherwise):
    """A short name for a file, made from a title, that isn't taken."""
    base = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:30].strip('-') or otherwise
    name, n = base, 2
    while name in taken:
        name, n = f'{base}-{n}', n + 1
    return name


def fmt_time(dt):
    return dt.strftime('%I:%M %p').lstrip('0')


def parse_students(text):
    """{email: name} from a class list: a CSV (the names come from its name columns), or one student per line such as
    'Ann Lee, ann.lee@mail.utoronto.ca' or just the email. The name is '' where there isn't one."""
    out, names = {}, None
    for n, row in enumerate(csv.reader(str(text).lstrip('\ufeff').splitlines())):
        found = [e for cell in row for e in EMAIL_RE.findall(cell)]
        if not found:
            heads = [c.strip().lower() for c in row]
            if n == 0 and any('mail' in h for h in heads):
                pick = lambda *words: [i for i, h in enumerate(heads) if h.replace('_', ' ') in words]
                names = (
                    pick('name', 'full name', 'student name', 'student')
                    or pick('first name', 'given name', 'firstname', 'first', 'preferred name')[:1]
                    + pick('last name', 'surname', 'family name', 'lastname', 'last')[:1]
                )
            continue
        if names is not None:
            name = ' '.join(row[i].strip() for i in names if i < len(row))
        else:
            rest = ' '.join(row)
            for e in found:
                rest = rest.replace(e, ' ')
            name = ' '.join(w for w in re.sub(r'[<>"()\t;]', ' ', rest).split() if not re.search(r'\d', w))
        for e in found:
            out[norm_email(e)] = name[:60] if len(found) == 1 else ''
    return out


def parse_student_sections(text, known=()):
    """{email: section} from the same class list: its section column, or on a line without headings, something that's
    one of the known sections or looks like one (PRA0101, TUT 0201).
    """
    out, col, known = {}, None, {k.lower(): k for k in known}
    for n, row in enumerate(csv.reader(str(text).lstrip('\ufeff').splitlines())):
        found = [e for cell in row for e in EMAIL_RE.findall(cell)]
        if n == 0 and not found:
            heads = [c.strip().lower().replace('_', ' ') for c in row]
            col = next(
                (
                    heads.index(w)
                    for w in (
                        'section',
                        'lab section',
                        'practical',
                        'practical section',
                        'tutorial',
                        'tutorial section',
                        'pra',
                        'tut',
                    )
                    if w in heads
                ),
                None,
            )
            continue
        if len(found) != 1:
            continue
        cells = [row[col]] if col is not None and col < len(row) else row
        s = next(
            (
                c.strip()
                for c in cells
                if c.strip()
                and '@' not in c
                and (
                    col is not None
                    or c.strip().lower() in known
                    or re.fullmatch(r'(LEC|TUT|PRA|LAB)[ -]?\d+', c.strip(), re.I)
                )
            ),
            '',
        )
        if s and SECTION_RE.match(s):
            out[norm_email(found[0])] = known.get(s.lower(), s)
    return out


GROUP_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$')


def parse_groups(data):
    """{email: group} from {"email": "group"}, {"group": ["email", ...]} or {"group": {"section": "PRA0101",
    "members": ["email", ...]}}, plus the entries that made no sense.
    """
    if not isinstance(data, dict):
        raise CourseError('A groups file is a JSON object: {"email": "group"} or {"group": ["email", ...]}.')
    m, bad = {}, []

    def add(email, group):
        e, g = norm_email(email), str(group).strip()
        if EMAIL_RE.fullmatch(e) and GROUP_ID_RE.match(g):
            m[e] = g
        else:
            bad.append(f'{email}: {group}')

    for k, v in data.items():
        if isinstance(v, dict) and isinstance(v.get('members'), list):
            v = v['members']
        if isinstance(v, list):
            for e in v:
                add(e, k)
        elif isinstance(v, (str, int)) and not isinstance(v, bool):
            add(k, v)
        else:
            bad.append(str(k))
    return m, bad


def parse_sections(data):
    """{group: section} from a groups file, for the groups that give one."""
    if not isinstance(data, dict):
        return {}
    return {
        str(g).strip(): clean_section(v['section']) for g, v in data.items() if isinstance(v, dict) and v.get('section')
    }


CODE_LIFE, CODE_TRIES, CODE_GAP = 10 * 60, 5, 45  # one-time codes: valid 10 minutes, 5 tries, one email per 45 s
SESSION_LIFE = {'student': 14 * 86400, 'staff': 7 * 86400}
INVITE_LIFE = 7 * 86400


class CourseError(Exception):
    """Something the person should be told (wrong code, not on the roster, ...)."""


def norm_email(e):
    return str(e or '').strip().lower()


TEAMS_FORMAT = 'blocklab-teams'


def parse_teams_file(data, tz):
    """A teams file (docs/TEAMS.md): {"format": "blocklab-teams", "version": 1, "evaluations": [{"id", "title",
    "starts", "teams": [{"id", "section" (optional), "members": [email or {"email", ...}]}]}]}. Returns the
    evaluations, oldest first, each as {id, title, at ('YYYY-MM-DDTHH:MM' in the world's time zone, or ''), groups:
    {email: team id}, sections: {team id: section}}.
    """
    if not isinstance(data, dict) or data.get('format') != TEAMS_FORMAT:
        raise CourseError('That is not a teams file.')
    if int(data.get('version') or 1) != 1:
        raise CourseError('That teams file is a newer version than this server understands.')
    evs = data.get('evaluations')
    if not isinstance(evs, list) or not evs:
        raise CourseError('The teams file has no evaluations in it.')
    out = []
    for i, e in enumerate(evs, 1):
        if not isinstance(e, dict):
            raise CourseError(f'Evaluation {i} in the teams file is not right.')
        title = str(e.get('title') or e.get('id') or f'Evaluation {i}')[:60]
        at = str(e.get('starts') or '').strip()
        if at:
            try:
                d = datetime.fromisoformat(at.replace('Z', '+00:00'))
            except ValueError:
                raise CourseError(f'{title}: its start, "{at}", is not a date and time.')
            if d.tzinfo is not None:
                d = d.astimezone(tz)
            at = d.strftime('%Y-%m-%dT%H:%M')
        m, sections = {}, {}
        for t in e.get('teams') or []:
            tid = str((t or {}).get('id') or '').strip()
            if not GROUP_ID_RE.match(tid):
                raise CourseError(f'{title}: "{tid}" is not a team ID (letters, digits, - _ or ., like lab3-g07).')
            if t.get('section'):
                sections[tid] = clean_section(t['section'])
            for mem in t.get('members') or []:
                email = norm_email(mem.get('email') if isinstance(mem, dict) else mem)
                if EMAIL_RE.fullmatch(email):
                    m[email] = tid
        if not m:
            raise CourseError(f'{title} has no teams with members.')
        out.append({'id': str(e.get('id') or ''), 'title': title, 'at': at, 'groups': m, 'sections': sections})
    return sorted(out, key=lambda x: x['at'] or '')


def group_file_name(group):
    """A group id as a safe file name."""
    return re.sub(r'[^A-Za-z0-9_-]', '_', str(group))[:60] or '_'


def _hash(s):
    return hashlib.sha256(s.encode()).hexdigest()


def hash_password(pw):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f'scrypt${salt.hex()}${h.hex()}'


def check_password(pw, stored):
    try:
        _, salt, h = stored.split('$')
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, AttributeError):
        return False


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=1), encoding='utf-8')
    os.replace(tmp, path)


class Mailer:
    """Sends the one-time codes and staff invites. course.json "email": {"method": "console" | "sendmail" | "smtp",
    ...}. The SMTP password comes from the environment variable named by "password_env" (default
    BLOCKLAB_SMTP_PASSWORD) if it is set, otherwise from the course's email-password file (which the owner sets in
    the game).
    """

    def __init__(self, cfg, log=print, password=lambda: ''):
        self.cfg, self.log, self.saved_password = cfg or {}, log, password

    def password(self):
        return os.environ.get(self.cfg.get('password_env', 'BLOCKLAB_SMTP_PASSWORD'), '') or self.saved_password()

    def send(self, to, subject, body, html=None):
        """Log it, and email it in the background so a slow mail server never holds up the game."""
        # always in the console too, for testing
        self.log(f'[email to {to}] {subject}\n    ' + body.strip().replace('\n', '\n    '))
        if self.cfg.get('method', 'console') == 'console':
            return

        def background():
            try:
                self.deliver(to, subject, body, html)
            except Exception as e:
                self.log(f'[email] could not send to {to}: {describe_mail_error(e)}')

        threading.Thread(target=background, daemon=True).start()

    def deliver(self, to, subject, body, html=None):
        """Send now; raises if it fails."""
        method = self.cfg.get('method', 'console')
        if method == 'console':
            return
        msg = self.message(to, subject, body, html)
        if method == 'sendmail':
            subprocess.run(
                [self.cfg.get('sendmail', '/usr/sbin/sendmail'), '-t', '-oi'],
                input=msg.as_bytes(),
                check=True,
                timeout=30,
            )
        elif method == 'smtp':
            host, port = self.cfg.get('host') or 'localhost', int(self.cfg.get('port') or 587)
            cls = smtplib.SMTP_SSL if self.cfg.get('ssl') else smtplib.SMTP
            with cls(host, port, timeout=30) as s:
                if not self.cfg.get('ssl') and self.cfg.get('starttls', True):
                    s.starttls()
                user = self.cfg.get('user')
                if user:
                    s.login(user, self.password())
                s.send_message(msg)
        else:
            raise CourseError(f'Unknown email method "{method}" in course.json')

    def message(self, to, subject, body, html=None):
        """Plain text, plus the HTML version with the logo attached inline when there is one."""
        msg = EmailMessage()
        msg['To'] = to
        msg['Subject'] = subject
        msg['From'] = self.cfg.get('from') or f'BlockLab <blocklab@{socket.gethostname()}>'
        msg.set_content(body)
        if html:
            msg.add_alternative(html, subtype='html')
            if emails.LOGO.exists():
                msg.get_payload()[1].add_related(
                    emails.LOGO.read_bytes(), 'image', 'png', cid='<logo>', filename='blocklab.png'
                )
        return msg


def describe_mail_error(e):
    """A short, readable reason an email could not be sent."""
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return 'the mail server did not accept the username or password.'
    if isinstance(e, smtplib.SMTPNotSupportedError):
        return 'the mail server does not support that security setting (try another).'
    if isinstance(e, (socket.gaierror,)):
        return 'could not find that mail server. Check the server name.'
    if isinstance(e, (ConnectionRefusedError, TimeoutError, socket.timeout)):
        return 'could not connect to the mail server. Check the server name and port.'
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return 'the mail server refused that address.'
    if isinstance(e, smtplib.SMTPSenderRefused):
        return 'the mail server refused the From address. Many servers need it to be your account\'s own address.'
    if isinstance(e, FileNotFoundError):
        return 'this machine has no sendmail program. Use SMTP instead.'
    if isinstance(e, subprocess.CalledProcessError):
        return f'sendmail failed (exit code {e.returncode}).'
    if isinstance(e, smtplib.SMTPException) and getattr(e, 'smtp_error', None):
        err = e.smtp_error.decode(errors='replace') if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        return f'the mail server said: {err[:200]}'
    return f'{type(e).__name__}: {str(e)[:200]}'


class Course:
    def __init__(self, folder, log=print):
        self.dir = Path(folder).resolve()
        self.log = log
        if not (self.dir / 'course.json').exists():
            raise CourseError(
                f'{self.dir} is not a course folder (no course.json). Make one with: python -m blocklab --course {folder} --setup'
            )
        self.cfg = read_json(self.dir / 'course.json', {})
        self.name = self.cfg.get('name') or self.dir.name
        self.mailer = Mailer(self.cfg.get('email'), log, self._email_password)
        self.codes = {}  # email -> {hash, expires, tries, sent}
        self._roster = (None, {})
        self._mods = {}  # world id -> (when its template changed, its mods)
        self._groups = {}  # world id -> (mtime, {email: group})
        self._everyone = None  # (when, every email in any world's groups)
        self.sessions = {
            k: v for k, v in read_json(self.dir / 'sessions.json', {}).items() if v.get('expires', 0) > time.time()
        }

    # ----- files -----
    @property
    def staff(self):
        return read_json(self.dir / 'staff.json', {'accounts': [], 'invites': []})

    def save_staff(self, s):
        write_json(self.dir / 'staff.json', s)

    def save_sessions(self):
        write_json(self.dir / 'sessions.json', self.sessions)

    def base_url(self):
        return self.cfg.get('url', '').rstrip('/')

    # ----- email settings (the owner edits these in the game) -----
    def _email_password(self):
        try:
            return (self.dir / 'email-password').read_text(encoding='utf-8').strip()
        except OSError:
            return ''

    def email_settings(self):
        e = self.cfg.get('email') or {}
        env = e.get('password_env', 'BLOCKLAB_SMTP_PASSWORD')
        return {
            'method': e.get('method', 'console'),
            'from': e.get('from', ''),
            'host': e.get('host', ''),
            'port': int(e.get('port') or 587),
            'security': 'ssl' if e.get('ssl') else ('starttls' if e.get('starttls', True) else 'none'),
            'user': e.get('user', ''),
            'passwordSaved': bool(self._email_password()),
            'passwordFromEnv': env if os.environ.get(env) else '',
        }

    def set_email(self, new):
        if not isinstance(new, dict):
            raise CourseError('Bad email settings.')
        e = dict(self.cfg.get('email') or {})
        method = str(new.get('method', e.get('method', 'console')))
        if method not in ('console', 'sendmail', 'smtp'):
            raise CourseError('Email method must be console, sendmail or smtp.')
        e['method'] = method
        for k in ('from', 'host', 'user'):
            if k in new:
                e[k] = str(new[k] or '').strip()[:200]
        if 'port' in new:
            try:
                port = int(new['port'])
            except (TypeError, ValueError):
                port = 0
            if not 0 < port < 65536:
                raise CourseError('The port is a number, usually 587 (STARTTLS) or 465 (SSL).')
            e['port'] = port
        if 'security' in new:
            sec = str(new['security'])
            if sec not in ('starttls', 'ssl', 'none'):
                raise CourseError('Security must be starttls, ssl or none.')
            e['ssl'], e['starttls'] = sec == 'ssl', sec == 'starttls'
        if method == 'smtp' and not e.get('host'):
            raise CourseError('Type the mail server, e.g. smtp.office365.com.')
        path = self.dir / 'email-password'
        if new.get('password'):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # readable by the server's account only
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(str(new['password']))
            os.chmod(path, 0o600)
        elif new.get('clearPassword') and path.exists():
            path.unlink()
        self.cfg['email'] = e
        write_json(self.dir / 'course.json', self.cfg)
        self.mailer = Mailer(e, self.log, self._email_password)

    def test_email(self, to):
        """Send a test email now (blocks; run it off the event loop). Raises CourseError with a readable reason."""
        if self.mailer.cfg.get('method', 'console') == 'console':
            raise CourseError(
                'Email is set to "console", so nothing is sent; codes only appear in the server\'s console. Choose SMTP or sendmail first.'
            )
        try:
            self.mailer.deliver(to, *emails.test_email(self.name))
        except Exception as e:
            raise CourseError(f'Could not send: {describe_mail_error(e)}') from e

    # ----- the roster (a file on the server: emails anywhere in it; CSV or one per line both work) -----
    def roster(self):
        """{email: name} from the roster file."""
        path = Path(os.path.expanduser(self.cfg.get('roster', ''))) if self.cfg.get('roster') else None
        if not path or not path.exists():
            if path:
                self.log(f'[course] roster file not found: {path}')
            return {}
        mtime = path.stat().st_mtime
        if self._roster[0] != mtime:
            text = path.read_text(encoding='utf-8', errors='replace')
            self._roster = (mtime, parse_students(text))
            self.log(f'[course] roster: {len(self._roster[1])} emails from {path}')
        return self._roster[1]

    # ----- the server's students: the roster file, changed by what staff add and remove here -----
    def _student_changes(self):
        return read_json(self.dir / 'students.json', {'added': {}, 'removed': []})

    def _save_students(self, ch):
        write_json(
            self.dir / 'students.json',
            {
                'added': dict(sorted(ch['added'].items())),
                'removed': sorted(set(ch['removed'])),
                'sections': dict(sorted(ch.get('sections', {}).items())),
            },
        )

    def student_name(self, email):
        """A student's name as others see it in a world: from the class list ("Lee, Ann" reads "Ann Lee"), or the
        start of their email.
        """
        name = self._student_changes()['added'].get(email) or self.roster().get(email) or email.split('@')[0]
        return ' '.join(' '.join(reversed(name.split(',', 1))).split())

    def students(self):
        """Everyone who can sign in as a student: [{email, name, section, groups: {world id: group}}], by name."""
        ch = self._student_changes()
        names = {**self.roster(), **{e: n for e, n in ch['added'].items() if n or e not in self.roster()}}
        groups = {}
        for w in self.worlds():
            for e, g in self.groups(w['id']).items():
                groups.setdefault(e, {})[w['id']] = g
                names.setdefault(e, '')
        gone = set(ch['removed'])
        return sorted(
            (
                {'email': e, 'name': n, 'section': ch.get('sections', {}).get(e, ''), 'groups': groups.get(e, {})}
                for e, n in names.items()
                if e not in gone
            ),
            key=lambda s: ((s['name'] or s['email']).lower(), s['email']),
        )

    def add_students(self, text):
        """Add students from a typed or uploaded list. Returns how many are new."""
        new = parse_students(text)
        if not new:
            raise CourseError(
                'There is no email address in that. Put one student per line, like: Ann Lee, ann.lee@mail.utoronto.ca'
            )
        if len(new) > 5000:
            raise CourseError('That is too many students at once (5000 at most).')
        before = {s['email'] for s in self.students()}
        ch = self._student_changes()
        for e, n in new.items():
            ch['added'][e] = n or ch['added'].get(e, '')
        ch['removed'] = [e for e in ch['removed'] if e not in new]
        ch.setdefault('sections', {}).update(parse_student_sections(text, self.course_sections()))
        self._save_students(ch)
        return len(set(new) - before)

    def remove_student(self, email):
        """They can't sign in any more, and leave their groups. The groups' worlds stay as they are."""
        e = norm_email(email)
        if e not in {s['email'] for s in self.students()}:
            raise CourseError(f'{email} is not one of the students.')
        ch = self._student_changes()
        ch['added'].pop(e, None)
        ch.get('sections', {}).pop(e, None)
        ch['removed'].append(e)
        self._save_students(ch)
        for w in self.worlds():
            m = dict(self.groups(w['id']))
            if m.pop(e, None) is not None:
                self.save_groups(w['id'], m)

    # ----- the course's sections: the ones in its settings, and which one each student is in -----
    def course_sections(self):
        """The sections there are, in the order they were added, and any others that students or groups are in."""
        out = list(self.cfg.get('sections') or [])
        used = [
            *self._student_changes().get('sections', {}).values(),
            *(s for w in self.worlds() for s in (w.get('sections') or {}).values()),
        ]
        for s in sorted(set(used)):
            if not any(same_section(s, x) for x in out):
                out.append(s)
        return out

    def set_course_sections(self, names):
        """Students and groups in a section that's taken off the list aren't in one any more."""
        new = []
        for s in names[:200]:
            s = clean_section(s)
            if s and not any(same_section(s, x) for x in new):
                new.append(s)
        there = lambda s: any(same_section(s, x) for x in new)
        ch = self._student_changes()
        ch['sections'] = {e: s for e, s in ch.get('sections', {}).items() if there(s)}
        self._save_students(ch)
        for w in self.worlds():
            own = self.own_sections(w['id'])
            if any(not there(s) for s in own.values()):
                self.save_sections(w['id'], {g: s for g, s in own.items() if there(s)})
        self.cfg['sections'] = new

    def set_student_section(self, email, section):
        e, s = norm_email(email), clean_section(section)
        if e not in {x['email'] for x in self.students()}:
            raise CourseError(f'{email} is not one of the students.')
        if s and not any(same_section(s, x) for x in self.course_sections()):
            raise CourseError(f'There is no section {s}. Add it under Settings first.')
        ch = self._student_changes()
        ch.setdefault('sections', {})
        ch['sections'].pop(e, None)
        if s:
            ch['sections'][e] = s
        self._save_students(ch)
        return s

    def _welcome_back(self, emails):
        """Putting removed students in a group makes them students again."""
        ch = self._student_changes()
        left = [e for e in ch['removed'] if e not in emails]
        if len(left) != len(ch['removed']):
            ch['removed'] = left
            self._save_students(ch)

    # ----- the course's name, and the time zone new worlds start with -----
    def student_settings(self):
        got = self.cfg.get('students') or {}
        return {k: bool(got.get(k, v)) for k, v in STUDENTS.items()}

    def student_rules(self, wid):
        """What students can do in a world: its own rules. They can always build and chat, and never use the script console."""
        r = self.rules(wid)
        r.update(build=True, chat=True, console=False)
        return r

    # ----- worlds students make for themselves -----
    def may_make_world(self, email):
        """Raises CourseError with the reason if a student can't make a(nother) world."""
        if not self.student_settings()['worlds']:
            raise CourseError('Only course staff can do that.')
        if sum(w.get('by') == email for w in self.worlds()) >= MAX_OWN_WORLDS:
            raise CourseError(f'You can have {MAX_OWN_WORLDS} worlds. Delete one to make another.')

    def own_world(self, wid, email):
        """A world this student made. Raises CourseError for any other."""
        w = self.world(wid)
        if not email or w.get('by') != email:
            raise CourseError('Only course staff can do that.')
        return w

    def own_group(self, wid, by, email, group):
        """A student puts someone in a group of the world they made: only people who are students here already."""
        self.own_world(wid, by)
        if not self.student_settings()['groups']:
            raise CourseError('Only course staff can do that.')
        email = norm_email(email)
        if not self.may_sign_in(email):
            raise CourseError(f'{email[:80] or "That"} isn\'t a student here. Use the email they sign in with.')
        have = self.groups(wid)
        if email not in have and len(have) >= MAX_OWN_MEMBERS:
            raise CourseError(f'That\'s as many people as one of your worlds can have ({MAX_OWN_MEMBERS}).')
        return self.set_group(wid, email, group)

    def set_info(self, name=None, timezone=None, sections=None, students=None):
        if name is not None:
            name = ' '.join(str(name).split())[:60]
            if not name:
                raise CourseError('Give the course a name, like CSC258 Winter 2027.')
            self.cfg['name'] = self.name = name
        if timezone is not None:
            self.cfg['timezone'] = self.clean_tz(timezone)
        if isinstance(sections, list):
            self.set_course_sections(sections)
        if isinstance(students, dict):
            self.cfg['students'] = {
                **self.student_settings(),
                **{k: bool(v) for k, v in students.items() if k in STUDENTS},
            }
        write_json(self.dir / 'course.json', self.cfg)

    # ----- worlds -----
    def world_dir(self, wid):
        return self.dir / 'worlds' / wid

    def worlds(self):
        out = []
        for d in sorted((self.dir / 'worlds').glob('*/world.json')):
            w = read_json(d, {})
            w['id'] = d.parent.name
            out.append(w)
        return out

    def world(self, wid):
        if not WORLD_ID_RE.match(str(wid or '')):
            raise CourseError('No such world')
        w = read_json(self.world_dir(wid) / 'world.json', None)
        if w is None:
            raise CourseError('No such world')
        w['id'] = wid
        return w

    def delete_world(self, wid):
        """Take a world off the server: its template, its groups and every group's copy go into deleted-worlds, whole,
        so nothing is lost: moved back into worlds, the folder is the world again.
        """
        w = self.world(wid)
        ch, names = self._student_changes(), self.roster()  # students we only know from its groups stay students
        for e in self.groups(wid):
            if e not in names:
                ch['added'].setdefault(e, '')
        self._save_students(ch)
        w['deleted'] = time.time()
        self.save_world(wid, w)
        to = self.dir / 'deleted-worlds' / f'{wid}-{time.strftime("%Y%m%d-%H%M%S")}'
        n = 1
        while to.exists():
            n += 1
            to = to.with_name(f'{to.name}-{n}')
        to.parent.mkdir(exist_ok=True)
        shutil.move(str(self.world_dir(wid)), str(to))
        self._groups.pop(wid, None)
        self._everyone = None
        return w.get('title', wid)

    def world_mods(self, wid):
        """The ids of the mods turned on in a world (besides what every world has)."""
        return self._template_facts(wid)[1]

    def world_story(self, wid):
        """Which story a world's labs tell, or None."""
        return self._template_facts(wid)[3]

    def world_land(self, wid):
        """The landscape laid over a world's terrain (see land.py), or None."""
        return self._template_facts(wid)[2]

    def world_uncraftable(self, wid):
        """What a world itself says can't be made in it."""
        return self._template_facts(wid)[4]

    def world_needs(self, wid):
        """How fast a world itself says food, water and energy go down."""
        return self._template_facts(wid)[7]

    def world_locks(self, wid):
        """What's locked in its template (see locks.py)."""
        return self._template_facts(wid)[6]

    def _template_facts(self, wid):
        """(when its template changed, its mods, its land, its story, what can't be made, whether anybody has started on it, what's locked, how fast needs go down). Read again only when the file changes."""
        f = self.world_dir(wid) / 'template.json'
        try:
            when = f.stat().st_mtime
        except OSError:
            return (0, [], None, None, [], False, {}, 1)
        got = self._mods.get(wid)
        if not got or got[0] != when:
            data = read_json(f, {})
            on, settings = mods.settle((m['id'] for m in data.get('mods', [])), data.get('settings') or {})
            got = self._mods[wid] = (
                when,
                on,
                settings.get('land'),
                settings.get('story'),
                settings.get('uncraftable') or [],
                any(data.get(k) for k in ('edits', 'players', 'boxes', 'signs', 'conduits')),
                data.get('locks') or {},
                settings.get('needs') or 1,
            )
        return got

    def turn_on_mods(self, wid, new_mods):
        """Turn on mods ({id: version}) in a world's template and every group's copy. None of them may be open.
        Returns the ones that were new.
        """
        self.world(wid)
        d = self.world_dir(wid)
        new = [m for m in new_mods if m not in self.world_mods(wid)]
        for f in (d / 'template.json', *sorted((d / 'copies').glob('*.json'))):
            data = read_json(f, None)
            if not isinstance(data, dict):
                continue
            have = {m['id'] for m in data.get('mods', [])}
            data['mods'] = data.get('mods', []) + [
                {'id': m, 'version': v} for m, v in new_mods.items() if m not in have
            ]
            tmp = f.with_suffix('.tmp')
            tmp.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8')
            os.replace(tmp, f)
        self._mods.pop(wid, None)
        return new

    def turn_off_mods(self, wid, ids):
        """Turn off mods in a world's template and every group's copy. None of them may be open. What a mod added is gone
        the next time a file is opened and saved, so the files are kept first, as they were, in before-mods/<date>/.
        Returns the ones that were on.
        """
        self.world(wid)
        d = self.world_dir(wid)
        old = [m for m in self.world_mods(wid) if m in ids]
        keep, n = d / 'before-mods' / time.strftime('%Y%m%d-%H%M%S'), 1
        while keep.exists():
            n += 1
            keep = keep.with_name(f'{time.strftime("%Y%m%d-%H%M%S")}-{n}')
        change = []
        for f in (d / 'template.json', *sorted((d / 'copies').glob('*.json'))):
            data = read_json(f, None)
            if isinstance(data, dict) and any(m['id'] in ids for m in data.get('mods', [])):
                to = keep / f.relative_to(d)
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, to)
                change.append((f, data))
        # (only once every one of them is kept)
        for f, data in change:
            data['mods'] = [m for m in data['mods'] if m['id'] not in ids]
            tmp = f.with_suffix('.tmp')
            tmp.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8')
            os.replace(tmp, f)
        self._mods.pop(wid, None)
        return old

    def turn_on_land(self, wid, land, copies=False):
        """Lay a landscape over a world's template, and with copies=True over the copies of groups that have started
        too. None of those may be open. Everything built in them stays. Returns how many files it changed.
        """
        self.world(wid)
        d = self.world_dir(wid)
        n = 0
        for f in (d / 'template.json', *(sorted((d / 'copies').glob('*.json')) if copies else ())):
            data = read_json(f, None)
            if not isinstance(data, dict) or (data.get('settings') or {}).get('land') == land:
                continue
            n += 1
            data['settings'] = {**(data.get('settings') or {}), 'land': land}
            tmp = f.with_suffix('.tmp')
            tmp.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8')
            os.replace(tmp, f)
        self._mods.pop(wid, None)
        return n

    # ----- swapping a template for a world file -----
    def template_made(self, wid):
        """Whether anybody has started on a world's template: it has been in, or something is built in it. A new world's
        is only bare land.
        """
        return bool(self.world(wid).get('made')) or self._template_facts(wid)[5]

    def start_template(self, wid):
        w = self.world(wid)
        if not w.get('made'):
            w['made'] = True
            self.save_world(wid, w)

    def replace_template(self, wid, new):
        """Put a world file (what's in one) in place of a world's template. The template may not be open. The old one is
        kept in old-templates/, with the date. Groups that have started keep their copies. The date the story starts,
        how many people there are and what has been given out carry over, because staff set those in the template.
        """
        self.world(wid)
        d = self.world_dir(wid)
        now = d / 'template.json'
        if not isinstance(new, dict) or new.get('format') != 'blocklab-world':
            raise CourseError('That is not a BlockLab world file.')
        new = json.loads(json.dumps(new))
        old = read_json(now, {})
        new.pop('title', None)
        had = (old.get('modData') or {}).get('outpost') or {}
        for k in ('epoch', 'people'):
            if k in had:
                new.setdefault('modData', {}).setdefault('outpost', {})[k] = had[k]
        new['eventsDone'] = old.get('eventsDone', [])
        # what has been given out
        if 'books' in old:
            new['books'] = old['books']
        if now.exists():
            keep = d / 'old-templates'
            keep.mkdir(exist_ok=True)
            stamp, n = time.strftime('%Y%m%d-%H%M%S'), 1
            while (keep / f'{stamp}{"" if n == 1 else f"-{n}"}.json').exists():
                n += 1
            shutil.copyfile(now, keep / f'{stamp}{"" if n == 1 else f"-{n}"}.json')
        tmp = d / 'template.tmp'
        tmp.write_text(json.dumps(new, separators=(',', ':')), encoding='utf-8')
        os.replace(tmp, now)
        self._mods.pop(wid, None)
        self.start_template(wid)

    def save_world(self, wid, w):
        write_json(self.world_dir(wid) / 'world.json', {k: v for k, v in w.items() if k != 'id'})

    def new_world_id(self, title):
        base = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:30] or 'world'
        wid, n = base, 2
        while self.world_dir(wid).exists():
            wid, n = f'{base}-{n}', n + 1
        return wid

    # ----- books: what's in them, and who gets them -----
    def own_books(self, wid):
        return self.world_dir(wid) / 'books'

    def shelf(self, wid, found):
        """A world's books. found: the mods on disk, {id: (folder, manifest)}."""
        return books.shelf(
            found,
            [*mods.ORDER, *self.world_mods(wid)],
            self.own_books(wid),
            self.world_story(wid),
            self.book_edits(wid),
        )

    def book_edits(self, wid):
        """Where a world keeps what staff changed in the books that came with it."""
        return self.world_dir(wid) / 'book-edits'

    def came_with(self, wid, bid, found):
        """(a book that came with a world, the folder for this world's version of it)."""
        b = next((b for b in self.shelf(wid, found) if b.id == bid and not b.own), None)
        if not b:
            raise CourseError('That book isn\'t here any more.')
        return b, books.edits_of(self.book_edits(wid), b.id)

    def book_settings(self, wid):
        return self.world(wid).get('books') or {}

    def set_books(self, wid, new):
        w = self.world(wid)
        w['books'] = {**self.book_settings(wid), **clean_books(new)}
        self.save_world(wid, w)

    def settle_books(self, wid, found):
        """A world from when each chapter had a date to open on: those become /give on the Schedule."""
        w = self.world(wid)
        cfg = w.get('books') or {}
        old = w.get('events') or []
        if not any(isinstance(b, dict) and 'chapters' in b for b in cfg.values()):
            if any(e.get('action') == 'lab' for e in old):
                self.set_events(wid, old)
            return
        now = datetime.now(self.tz(wid)).strftime('%Y-%m-%dT%H:%M')
        new, keep = [], {}
        for b in self.shelf(wid, found):
            c = cfg.get(b.id) or {}
            times = {}  # (when, section) -> chapters
            for k, x in (c.get('chapters') or {}).items():
                if k not in b.files:
                    continue
                how = x.get('how')
                for sec, at in {'open': [('', now)], 'date': [('', x.get('at'))]}.get(
                    how, list((x.get('sections') or {}).items()) if how == 'sections' else []
                ):
                    if at:
                        times.setdefault((at, sec), []).append(k)
                if b.always and how == 'closed':
                    keep[b.id] = {'first': False}
            if c.get('off'):
                keep[b.id] = {'off': True}
            elif not b.always:
                # (a book that's one volume is given once)
                firsts = {}
                for (at, sec), ks in sorted(times.items()):
                    for k in ks if b.volumes else [b.id.split(':')[-1]]:
                        firsts.setdefault((k, sec), at)
                new += [
                    {'at': at, 'action': 'commands', 'commands': [f'/give everyone {k}'], 'section': sec}
                    for (k, sec), at in firsts.items()
                ]
        w['books'] = keep
        self.save_world(wid, w)
        self.set_events(wid, [*old, *new])

    def book_list(self, wid, mods):
        """Everything about a world's books, for staff."""
        cfg, out = self.book_settings(wid), []
        for b in self.shelf(wid, mods):
            c = cfg.get(b.id) or {}
            out.append(
                {
                    'id': b.id,
                    'title': b.title,
                    'color': b.color,
                    'own': b.own,
                    'off': bool(c.get('off')),
                    'first': bool(c.get('first', b.always)),
                    'volumes': b.volumes,
                    'chapters': b.chapters(),
                    'gone': [{'id': k, 'title': books.heading(f) or k} for k, f in b.gone.items()],
                }
            )
        return out

    def own_book(self, wid, bid):
        """(its folder, what its book.json says) for a book staff added."""
        d = self.own_books(wid) / str(bid)
        if not WORLD_ID_RE.match(str(bid or '')) or not (d / 'book.json').is_file():
            raise CourseError('That book isn\'t here any more.')
        return d, read_json(d / 'book.json', {})

    def save_book(self, wid, bid=None, title='', color=None):
        """Add a book to a world (bid None), or change its title or colour. Returns its id."""
        self.world(wid)
        title = ' '.join(str(title or '').split())[:60]
        if not title:
            raise CourseError('Give the book a title.')
        if bid is None:
            have = {p.name for p in self.own_books(wid).glob('*')}
            if len(have) >= 40:
                raise CourseError('That\'s as many books as a world can have.')
            bid = free_name(title, have, 'book')
            meta = {'order': []}
        else:
            _, meta = self.own_book(wid, bid)
        meta['title'] = title
        if color in books.COLORS:
            meta['color'] = color
        write_json(self.own_books(wid) / bid / 'book.json', meta)
        return bid

    def chapter_text(self, text):
        """(a chapter as it's kept, its title)."""
        text = str(text or '').replace('\r\n', '\n').strip()
        title = books.title_of(text)
        if not title:
            raise CourseError('Write something first. The first line is the chapter\'s title.')
        if len(text) > 400_000:
            raise CourseError('That chapter is too long.')
        return text + '\n', title

    def save_chapter(self, wid, bid, chapter, text, found):
        """Write a chapter (None: a new one, at the end, in a book staff added). Its first line is its title. One in a
        book that came with the world is changed in this world only. Returns its id.
        """
        text, title = self.chapter_text(text)
        if ':' in str(bid):
            b, d = self.came_with(wid, bid, found)
            if chapter not in b.files:
                raise CourseError('That chapter isn\'t here any more.')
            d.mkdir(parents=True, exist_ok=True)
            (d / f'{chapter}.md').write_text(text, encoding='utf-8')
            return chapter
        d, meta = self.own_book(wid, bid)
        have = [k for k in meta.get('order', []) if (d / f'{k}.md').is_file()]
        if chapter is None:
            if len(have) >= 60:
                raise CourseError('That\'s as many chapters as a book can have.')
            chapter = free_name(title, {f.stem for f in d.glob('*.md')}, 'chapter')
            have.append(chapter)
        elif chapter not in have:
            raise CourseError('That chapter isn\'t here any more.')
        (d / f'{chapter}.md').write_text(text, encoding='utf-8')
        write_json(d / 'book.json', {**meta, 'order': have})
        return chapter

    def put_away(self, wid, f, book, chapter):
        keep = self.world_dir(wid) / 'removed-chapters'
        keep.mkdir(exist_ok=True)
        stamp, n = f'{time.strftime("%Y%m%d-%H%M%S")}-{book}-{chapter}', 1
        while (keep / f'{stamp}{"" if n == 1 else f"-{n}"}.md').exists():
            n += 1
        shutil.move(str(f), str(keep / f'{stamp}{"" if n == 1 else f"-{n}"}.md'))

    def delete_volume(self, wid, bid, chapter, found, gone=True):
        """Take one volume of a set that came with the world away from it, or (gone=False) put it back."""
        b, d = self.came_with(wid, bid, found)
        if not b.volumes or chapter not in (b.files if gone else b.gone):
            raise CourseError('That book isn\'t here any more.')
        now = [*b.gone, chapter] if gone else [k for k in b.gone if k != chapter]
        d.mkdir(parents=True, exist_ok=True)
        write_json(d / 'edits.json', {'gone': now})

    def move_chapter(self, wid, bid, chapter, by):
        d, meta = self.own_book(wid, bid)
        order = list(meta.get('order', []))
        if chapter not in order:
            return
        i = order.index(chapter)
        j = max(0, min(len(order) - 1, i + (1 if by > 0 else -1)))
        order[i], order[j] = order[j], order[i]
        write_json(d / 'book.json', {**meta, 'order': order})

    def save_picture(self, wid, bid, name, data, found):
        """A picture for a book. Returns the name chapters use for it."""
        d = (self.came_with(wid, bid, found) if ':' in str(bid) else self.own_book(wid, bid)[::-1])[1]
        name = re.sub(r'[^A-Za-z0-9_.-]+', '-', Path(str(name)).name).strip('-.')[-80:]
        if not books.NAME_RE.match(name) or '..' in name or Path(name).suffix.lower() not in books.PICTURES:
            raise CourseError(f'{str(name)[:60]} isn\'t a picture. Use PNG, JPEG, GIF or WebP.')
        if len(data) > 5_000_000:
            raise CourseError(f'{name} is too large. Pictures can be up to 5 MB.')
        if sum(f.stat().st_size for f in d.glob('*')) > 60_000_000:
            raise CourseError('That book\'s pictures take up too much room.')
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(data)
        return name

    def delete_book(self, wid, bid, mods, gone=True):
        """Take a book away from a world, or (gone=False) put it back. Its chapters, and when they open, are kept."""
        if bid not in {b.id for b in self.shelf(wid, mods)}:
            raise CourseError('That book isn\'t here any more.')
        was = {k: v for k, v in (self.book_settings(wid).get(bid) or {}).items() if k != 'off'}
        self.set_books(wid, {bid: {**was, **({'off': True} if gone else {})}})

    def remove_chapter(self, wid, bid, chapter):
        """Take a chapter out of a book staff added. It's kept, in removed-chapters/."""
        d, meta = self.own_book(wid, bid)
        f = d / f'{chapter}.md'
        if chapter not in meta.get('order', []) or not f.is_file():
            raise CourseError('That chapter isn\'t here any more.')
        self.put_away(wid, f, bid, chapter)
        write_json(d / 'book.json', {**meta, 'order': [k for k in meta['order'] if k != chapter]})

    # ----- scheduled changes: things that happen to a world at a date and time -----
    def events(self, wid):
        return self.world(wid).get('events') or []

    def set_events(self, wid, new):
        w = self.world(wid)
        w['events'] = clean_events(new, w.get('events') or [])
        self.save_world(wid, w)
        return w['events']

    def event_time(self, wid, ev):
        """When an event happens, as epoch seconds (its time is in the world's time zone)."""
        d = datetime.strptime(ev['at'], '%Y-%m-%dT%H:%M').replace(tzinfo=self.tz(wid))
        return d.timestamp()

    def due_events(self, wid, now=None):
        """Events whose time has come, oldest first."""
        now = time.time() if now is None else now
        out = [e for e in self.events(wid) if self.event_time(wid, e) <= now]
        return sorted(out, key=lambda e: (e['at'], e['id']))

    def mark_done(self, wid, eid, when=None):
        w = self.world(wid)
        for e in w.get('events') or []:
            if e['id'] == eid and not e.get('done'):
                e['done'] = int(when or time.time())
        self.save_world(wid, w)

    # ----- commands staff ran in the template, for every group's copy -----
    def template_commands(self, wid):
        """[{id, at (epoch seconds), command, pos, by}], oldest first. Each copy runs the ones it hasn't had yet."""
        return self.world(wid).get('templateCommands') or []

    def add_template_command(self, wid, command, pos, by):
        w = self.world(wid)
        entry = {
            'id': 't' + secrets.token_hex(6),
            'at': time.time(),
            'command': command,
            'pos': [round(float(v), 2) for v in pos],
            'by': by,
        }
        w['templateCommands'] = [*(w.get('templateCommands') or []), entry][-MAX_TEMPLATE_COMMANDS:]
        self.save_world(wid, w)
        return entry

    # ----- what students may do in a world, and when -----
    def tz(self, wid=None):
        """A world's time zone (staff choose it in its settings), or the course's; the machine's own if that's
        unknown.
        """
        try:
            return ZoneInfo(self.tz_name(wid))
        except Exception:
            return datetime.now().astimezone().tzinfo

    def tz_name(self, wid=None):
        return (self.world(wid).get('timezone') if wid else None) or self.cfg.get('timezone') or DEFAULT_TZ

    @staticmethod
    def clean_tz(name):
        name = str(name or '').strip()
        try:
            ZoneInfo(name)
        except Exception:
            raise CourseError(f'"{name[:60]}" is not a time zone this server knows. They look like America/Toronto.')
        return name

    def rules(self, wid):
        r = json.loads(json.dumps(DEFAULT_RULES))
        saved = self.world(wid).get('rules') or {}
        r.update({k: v for k, v in saved.items() if k in r})
        return r

    def set_rules(self, wid, new):
        w = self.world(wid)
        w['rules'] = clean_rules(new, self.rules(wid))
        self.save_world(wid, w)
        return w['rules']

    def access(self, wid, now=None, section=None):
        """Whether students can be in a world now: {open, closes (epoch seconds or None), text}. With a section (''
        for a group that has none), only the sessions for that section and the ones for everyone count; None counts
        them all.
        """
        w = self.world(wid)
        if w.get('hidden'):
            return {'open': False, 'closes': None, 'text': 'Not open yet'}
        sc = self.rules(wid)['schedule']
        if not sc.get('limit'):
            return {'open': True, 'closes': None, 'text': ''}
        sessions = [
            x for x in sc['sessions'] if section is None or not x.get('section') or same_section(x['section'], section)
        ]
        if not sessions:
            return {
                'open': False,
                'closes': None,
                'text': f'No lab sessions for section {section}' if section else 'Your group has no section yet',
            }
        tz = self.tz(wid)
        now = datetime.fromtimestamp(now if now is not None else time.time(), tz)
        frm, until = _date(sc.get('from')), _date(sc.get('until'))

        def in_range(d):
            return (not frm or d >= frm) and (not until or d <= until)

        def at(d, hhmm):
            m = _minutes(hhmm)
            return datetime(d.year, d.month, d.day, m // 60, m % 60, tzinfo=tz)

        today = now.date()
        if in_range(today):
            ends = [
                at(today, x['end'])
                for x in sessions
                if today.weekday() in x['days'] and at(today, x['start']) <= now < at(today, x['end'])
            ]
            if ends:
                end = max(ends)
                return {'open': True, 'closes': end.timestamp(), 'text': f'Open until {fmt_time(end)}'}
        nxt = None
        for k in range(0, 15):
            d = today + timedelta(days=k)
            if not in_range(d):
                continue
            for x in sessions:
                st = at(d, x['start'])
                if d.weekday() in x['days'] and st > now and (nxt is None or st < nxt):
                    nxt = st
            if nxt:
                break
        if not nxt:
            return {'open': False, 'closes': None, 'text': 'Closed'}
        when = (
            fmt_time(nxt)
            if nxt.date() == today
            else f"{DAY_NAMES[nxt.weekday()]} {nxt.strftime('%b')} {nxt.day}, {fmt_time(nxt)}"
        )
        return {'open': False, 'closes': None, 'text': f'Opens {when}'}

    def schedule_text(self, wid):
        """For staff: "Tue, Thu 14:00–16:00 · Jan 11 – Apr 9", or "Any time"."""
        sc = self.rules(wid)['schedule']
        if not sc.get('limit'):
            return 'Any time'
        parts = [
            ', '.join(DAY_NAMES[d] for d in x['days'])
            + f" {x['start']}–{x['end']}"
            + (f" ({x['section']})" if x.get('section') else '')
            for x in sc['sessions']
        ]
        frm, until = _date(sc.get('from')), _date(sc.get('until'))
        if frm or until:
            f = lambda d: f"{d.strftime('%b')} {d.day}"
            parts.append(f'{f(frm) if frm else "now"} – {f(until) if until else "on"}')
        return ' · '.join(parts)

    def groups(self, wid):
        """{email: group id} for a world: its groups.json, or (older courses) the groups file its world.json points
        to.
        """
        w = self.world(wid)
        path = self.world_dir(wid) / 'groups.json'
        if not path.exists():
            path = w.get('groups')
            if not path:
                return {}
            path = Path(os.path.expanduser(path))
            if not path.is_absolute():
                path = self.world_dir(wid) / path
        if not path.exists():
            self.log(f'[course] groups file for {wid} not found: {path}')
            return {}
        mtime = path.stat().st_mtime
        cached = self._groups.get(wid)
        if not cached or cached[0] != (str(path), mtime):
            data = read_json(path, None)
            m = {}
            if data is None:
                self.log(f'[course] groups file for {wid} is not valid JSON: {path}')
            else:
                try:
                    m = parse_groups(data)[0]
                except CourseError as e:
                    self.log(f'[course] groups file for {wid}: {e}')
            cached = ((str(path), mtime), m)
            self._groups[wid] = cached
        return cached[1]

    def save_groups(self, wid, m):
        w = self.world(wid)
        write_json(self.world_dir(wid) / 'groups.json', dict(sorted(m.items(), key=lambda kv: (kv[1], kv[0]))))
        # groups now live in the world's own folder
        if w.pop('groups', None) is not None:
            self.save_world(wid, w)
        self._groups.pop(wid, None)
        self._everyone = None

    # ----- sections: which section of the course each group is in -----
    def sections(self, wid):
        """{group: section}: the one it was given, or else the one its students are all in."""
        theirs, by = self._student_changes().get('sections', {}), {}
        for e, g in self.groups(wid).items():
            if theirs.get(e):
                by.setdefault(g, set()).add(theirs[e])
        return {**{g: next(iter(s)) for g, s in by.items() if len(s) == 1}, **self.own_sections(wid)}

    def own_sections(self, wid):
        """{group: section} for the groups that were given one themselves."""
        return self.world(wid).get('sections') or {}

    def save_sections(self, wid, sections):
        """Keeps only the groups that exist."""
        there = set(self.groups(wid).values())
        w = self.world(wid)
        w['sections'] = {g: s for g, s in sorted(sections.items()) if s and g in there}
        self.save_world(wid, w)

    def set_section(self, wid, group, section):
        group = str(group or '')
        if group not in self.groups(wid).values():
            raise CourseError(f'No group "{group}" in this world.')
        section = clean_section(section)
        self.save_sections(wid, {**self.own_sections(wid), group: section})
        return section

    def set_group(self, wid, email, group):
        """Put a student in a group (moving them if they were in another). Returns their old group or None."""
        e, g = norm_email(email), str(group or '').strip()
        if not EMAIL_RE.fullmatch(e):
            raise CourseError('That does not look like an email address.')
        if not GROUP_ID_RE.match(g):
            raise CourseError('A group ID is letters, digits, - _ or . (up to 40), like g01.')
        m = dict(self.groups(wid))
        old = m.get(e)
        m[e] = g
        self.save_groups(wid, m)
        self._welcome_back({e})
        return old

    def remove_from_groups(self, wid, email):
        m = dict(self.groups(wid))
        if m.pop(norm_email(email), None) is None:
            raise CourseError(f'{email} is not in a group in this world.')
        self.save_groups(wid, m)

    def import_groups(self, wid, data, replace=False):
        """Groups from an uploaded file. Adds to (or with replace, replaces) the world's groups. Returns (count, bad
        entries).
        """
        new, bad = parse_groups(data)
        if not new:
            raise CourseError(
                'No email-to-group entries in that file.' + (f' Not understood: {", ".join(bad[:3])}' if bad else '')
            )
        sections = {**({} if replace else self.own_sections(wid)), **parse_sections(data)}
        m = {} if replace else dict(self.groups(wid))
        m.update(new)
        self.save_groups(wid, m)
        self.save_sections(wid, sections)
        self._welcome_back(set(new))
        return len(new), bad

    def copy_name(self, wid, group):
        """The file (in copies/) of a group's copy of a world. A team that carried on from an earlier team keeps its
        copy.
        """
        return (self.world(wid).get('copyOf') or {}).get(group) or group_file_name(group)

    def switch_groups(self, wid, new, sections=None):
        """Change a world's groups to new ({email: group}), keeping each copy (and section, unless sections gives the
        new group one) with the new group that has most of its members. Returns {old group: new group} for the
        copies that carried on.
        """
        old = self.groups(wid)
        old_by, new_by = {}, {}
        for e, g in old.items():
            old_by.setdefault(g, set()).add(e)
        for e, g in new.items():
            new_by.setdefault(g, set()).add(e)
        pairs = sorted(
            ((len(nm & om), ng, og) for ng, nm in new_by.items() for og, om in old_by.items() if nm & om),
            key=lambda x: (-x[0], x[1], x[2]),
        )
        carried, used_new, used_old = {}, set(), set()
        for n, ng, og in pairs:
            if ng in used_new or og in used_old:
                continue
            carried[og] = ng
            used_new.add(ng)
            used_old.add(og)
        w = self.world(wid)
        cmap = w.get('copyOf') or {}
        names = {og: cmap.get(og) or group_file_name(og) for og in old_by}
        new_map = {ng: names[og] for og, ng in carried.items()}
        taken = set(new_map.values())
        for ng in new_by:
            if ng in new_map:
                continue
            name, k = group_file_name(ng), 2
            while name in taken:
                name, k = f'{group_file_name(ng)}-{k}', k + 1
            new_map[ng] = name
            taken.add(name)
        w['copyOf'] = {g: n for g, n in new_map.items() if n != group_file_name(g)}
        self.save_world(wid, w)
        old_sections = self.own_sections(wid)
        self.save_groups(wid, new)
        self.save_sections(
            wid, {**{ng: old_sections[og] for og, ng in carried.items() if og in old_sections}, **(sections or {})}
        )
        return carried

    def import_teams(self, wid, data, now=None):
        """A teams file: the teams of the evaluation going on now become the world's groups, and each later
        evaluation's teams become a scheduled change at its start. Returns (title of the teams used now, [later
        titles]).
        """
        tz = self.tz(wid)
        evs = parse_teams_file(data, tz)
        now = time.time() if now is None else now

        def started(e):
            if not e['at']:
                return True
            return datetime.strptime(e['at'], '%Y-%m-%dT%H:%M').replace(tzinfo=tz).timestamp() <= now

        past = [e for e in evs if started(e)]
        current = past[-1] if past else evs[0]
        later = [e for e in evs if e is not current and not started(e)]
        carried = self.switch_groups(wid, current['groups'], current['sections'])
        w = self.world(wid)
        keep = [e for e in (w.get('events') or []) if e.get('action') != 'groups']
        self.set_events(
            wid,
            keep
            + [
                {
                    'at': e['at'],
                    'action': 'groups',
                    'groups': e['groups'],
                    'sections': e['sections'],
                    'label': e['title'],
                }
                for e in later
            ],
        )
        return current['title'], [e['title'] for e in later], carried

    def may_sign_in(self, email):
        """The server's students: on the roster file or added by staff, or in a world's groups, and not removed."""
        email = norm_email(email)
        ch = self._student_changes()
        if email in ch['removed']:
            return False
        if email in ch['added'] or email in self.roster():
            return True
        if self._everyone is None or time.time() - self._everyone[0] > 30:
            everyone = set()
            for w in self.worlds():
                try:
                    everyone.update(self.groups(w['id']))
                except CourseError:
                    pass
            self._everyone = (time.time(), everyone)
        return email in self._everyone[1]

    def group_list(self, wid):
        """Every group in a world: id, section, members, whether its copy exists yet."""
        by = {}
        for e, g in self.groups(wid).items():
            by.setdefault(g, []).append(e)
        copies = self.world_dir(wid) / 'copies'
        sections = self.sections(wid)
        own = self.own_sections(wid)
        return [
            {
                'id': g,
                'section': sections.get(g, ''),
                'own': own.get(g, ''),
                'members': sorted(m),
                'started': (copies / f'{self.copy_name(wid, g)}.json').exists(),
            }
            for g, m in sorted(by.items())
        ]

    # ----- one-time codes for students -----
    def send_code(self, email):
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email):
            raise CourseError('That does not look like an email address.')
        if not self.may_sign_in(email):
            self.log(f'[course] sign-in code asked for {email}: not on the roster or in any group')
            return  # the reply does not say whether the email is on the roster
        c = self.codes.get(email)
        if c and time.time() - c['sent'] < CODE_GAP:
            raise CourseError('A code was just sent. Try again in a minute.')
        code = f'{secrets.randbelow(10**6):06d}'
        self.codes[email] = {
            'hash': _hash(email + code),
            'expires': time.time() + CODE_LIFE,
            'tries': 0,
            'sent': time.time(),
        }
        self.mailer.send(email, *emails.code_email(self.name, code, CODE_LIFE // 60))

    def check_code(self, email, code):
        email = norm_email(email)
        c = self.codes.get(email)
        if not c or c['expires'] < time.time():
            raise CourseError('That code has expired. Ask for a new one.')
        c['tries'] += 1
        if c['tries'] > CODE_TRIES:
            self.codes.pop(email, None)
            raise CourseError('Too many tries. Ask for a new code.')
        if not hmac.compare_digest(c['hash'], _hash(email + str(code).strip())):
            raise CourseError('That code is not right.')
        self.codes.pop(email, None)
        if not self.may_sign_in(email):
            raise CourseError('You are not on the course roster.')
        return self.new_session(email, 'student', email.split('@')[0])

    # ----- staff -----
    def staff_account(self, email):
        email = norm_email(email)
        return next((a for a in self.staff['accounts'] if a['email'] == email), None)

    def staff_sign_in(self, email, password):
        a = self.staff_account(email)
        if not a or not check_password(str(password), a.get('pw', '')):
            raise CourseError('Wrong email or password.')
        return self.new_session(
            a['email'], 'owner' if a.get('role') == 'owner' else 'staff', a.get('name') or a['email'].split('@')[0]
        )

    def add_staff(self, email, name, password, role='staff'):
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email):
            raise CourseError('That does not look like an email address.')
        if len(str(password)) < 8:
            raise CourseError('Use a password of at least 8 characters.')
        s = self.staff
        s['accounts'] = [a for a in s['accounts'] if a['email'] != email] + [
            {
                'email': email,
                'name': str(name or '').strip()[:40] or email.split('@')[0],
                'role': role,
                'pw': hash_password(str(password)),
            }
        ]
        self.save_staff(s)

    def invite(self, email, by, role='staff'):
        """Make an invite (good for 7 days) and email its link. Returns the link."""
        if role not in ('staff', 'owner'):
            raise CourseError('There is no such role.')
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email):
            raise CourseError('That does not look like an email address.')
        if self.staff_account(email):
            raise CourseError(f'{email} already has a staff account.')
        token = secrets.token_urlsafe(24)
        s = self.staff
        s['invites'] = [i for i in s.get('invites', []) if i['email'] != email and i['expires'] > time.time()]
        s['invites'].append(
            {'email': email, 'hash': _hash(token), 'expires': time.time() + INVITE_LIFE, 'by': by, 'role': role}
        )
        self.save_staff(s)
        link = f'{self.base_url() or "http://<this server>"}/?invite={token}'
        self.mailer.send(email, *emails.invite_email(self.name, by, link, INVITE_LIFE // 86400))
        return link

    def invite_info(self, token):
        h = _hash(str(token))
        inv = next((i for i in self.staff.get('invites', []) if i['hash'] == h and i['expires'] > time.time()), None)
        if not inv:
            raise CourseError('This invite link has expired or was already used. Ask for a new one.')
        return inv

    def accept_invite(self, token, name, password):
        inv = self.invite_info(token)
        self.add_staff(inv['email'], name, password, inv.get('role', 'staff'))
        s = self.staff
        s['invites'] = [i for i in s['invites'] if i['hash'] != inv['hash']]
        self.save_staff(s)
        self.log(f'[course] staff account made for {inv["email"]}')
        return self.staff_sign_in(inv['email'], password)

    def staff_list(self):
        s = self.staff
        return {
            'accounts': [
                {'email': a['email'], 'name': a.get('name', ''), 'role': a.get('role', 'staff')} for a in s['accounts']
            ],
            'invites': [
                {'email': i['email'], 'expires': i['expires'], 'role': i.get('role', 'staff')}
                for i in s.get('invites', [])
                if i['expires'] > time.time()
            ],
        }

    def set_role(self, email, role, by):
        """Make someone an owner or ordinary staff. Nobody can change their own role, so there is always an owner
        left.
        """
        email = norm_email(email)
        s = self.staff
        if role not in ('staff', 'owner'):
            raise CourseError('There is no such role.')
        if email == norm_email(by):
            raise CourseError('You cannot change your own role. Ask another owner.')
        # or the role an invite is for
        a = next((a for a in (*s['accounts'], *s.get('invites', [])) if a['email'] == email), None)
        if not a:
            raise CourseError(f'{email} has no staff account.')
        a['role'] = role
        self.save_staff(s)

    def remove_staff(self, email, by=''):
        email = norm_email(email)
        s = self.staff
        if email == norm_email(by):
            raise CourseError('You cannot remove your own account. Ask another owner.')
        s['accounts'] = [a for a in s['accounts'] if a['email'] != email]
        s['invites'] = [i for i in s.get('invites', []) if i['email'] != email]
        self.save_staff(s)
        self.sessions = {k: v for k, v in self.sessions.items() if v['email'] != email}
        self.save_sessions()

    # ----- sessions -----
    def new_session(self, email, role, name):
        token = secrets.token_urlsafe(32)
        self.sessions[_hash(token)] = {
            'email': email,
            'role': role,
            'name': name,
            'expires': time.time() + SESSION_LIFE['student' if role == 'student' else 'staff'],
        }
        self.save_sessions()
        return token, self.sessions[_hash(token)]

    def session(self, token):
        s = self.sessions.get(_hash(str(token or '')))
        if not s or s['expires'] < time.time():
            return None
        # dropped from the roster
        if s['role'] == 'student' and not self.may_sign_in(s['email']):
            return None
        if s['role'] != 'student':
            a = self.staff_account(s['email'])
            # staff account removed
            if not a:
                return None
            s['role'] = 'owner' if a.get('role') == 'owner' else 'staff'  # it may have changed since they signed in
        return s

    def sign_out(self, token):
        if self.sessions.pop(_hash(str(token or '')), None):
            self.save_sessions()


def setup(folder, *, name, owner_email, owner_name, password, roster='', url=''):
    """Make a course folder with its owner account (python -m blocklab --course DIR --setup)."""
    d = Path(folder)
    if (d / 'course.json').exists():
        raise CourseError(f'{d} already has a course.json')
    write_json(
        d / 'course.json',
        {
            'name': name,
            'roster': roster,
            'url': url,
            'email': {
                'method': 'console',
                'from': '',
                'host': 'localhost',
                'port': 587,
                'starttls': True,
                'user': '',
                'password_env': 'BLOCKLAB_SMTP_PASSWORD',
            },
        },
    )
    (d / 'worlds').mkdir(parents=True, exist_ok=True)
    c = Course(d)
    c.add_staff(owner_email, owner_name, password, role='owner')
    return c
