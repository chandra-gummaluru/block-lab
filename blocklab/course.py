"""A course's BlockLab server: who may sign in, which worlds there are, and whose copy of a world each person plays in.

One server runs one course. Everything lives in the course folder:

    course.json            settings: the course name, where the roster is, how to send email (see docs/COURSE.md)
    staff.json             staff accounts (passwords stored as scrypt hashes) and open invites
    sessions.json          who is signed in (tokens stored as hashes)
    worlds/<id>/world.json a world: its title and whether students can see it
    worlds/<id>/groups.json     which group each student is in ({"email": "group"}); staff edit it in the game
    worlds/<id>/template.json   the world every copy starts from (staff can edit it)
    worlds/<id>/copies/<group>.json   one group's own copy, made the first time someone in the group joins

Students sign in with an email on the roster and a one-time code sent to that email. Staff sign in with a password;
the server owner invites them. A world's groups map each student's email to a group; students in it play in
their group's copy, students not in it cannot join that world. Staff can enter any group's copy, or the template.
Anyone in a world's groups may sign in even if the roster file doesn't list them, so staff can add a student by hand.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import socket
import subprocess
import threading
import time
from datetime import date, datetime, timedelta
from email.message import EmailMessage

from . import emails
from pathlib import Path

EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
WORLD_ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
# What students may do in a world, and when. Staff are never limited.
BUILTIN_COMMANDS = {'who': 'list who is here', 'time': 'set the time of day', 'weather': 'set the weather', 'mode': 'switch creative/survival'}
DEFAULT_RULES = {'mode': None, 'build': True, 'chat': True, 'console': False, 'commands': ['who'], 'lab': 0,
                 'schedule': {'limit': False, 'sessions': [], 'from': '', 'until': ''}}
DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
TIME_RE = re.compile(r'^([01]?\d|2[0-3]):([0-5]\d)$')
COMMAND_RE = re.compile(r'^[a-z][a-z0-9_-]{0,30}$')


def _minutes(t):
    m = TIME_RE.match(str(t or '').strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _date(d):
    try: return date.fromisoformat(str(d)) if d else None
    except ValueError: return None


def clean_rules(new, old=None):
    """Check rules from the settings form. Raises CourseError with something readable."""
    if not isinstance(new, dict): raise CourseError('Bad world rules.')
    r = json.loads(json.dumps(old or DEFAULT_RULES))
    if 'mode' in new:
        if new['mode'] not in (None, 'creative', 'survival'): raise CourseError('Game mode is creative or survival.')
        r['mode'] = new['mode']
    for k in ('build', 'chat', 'console'):
        if k in new: r[k] = bool(new[k])
    if 'lab' in new:   # which lab's book students can read in this world (0: none yet)
        try: lab = int(new['lab'] or 0)
        except (TypeError, ValueError): raise CourseError('The current lab is a number from 0 to 9.')
        if not 0 <= lab <= 9: raise CourseError('The current lab is a number from 0 to 9.')
        r['lab'] = lab
    if 'commands' in new:
        cmds = [str(c).strip().lstrip('/').lower() for c in (new['commands'] or []) if str(c).strip()]
        bad = [c for c in cmds if not COMMAND_RE.match(c)]
        if bad: raise CourseError(f'"{bad[0]}" is not a command name.')
        r['commands'] = sorted(set(cmds))
    if 'schedule' in new:
        sc = new['schedule'] or {}
        sessions = []
        for i, x in enumerate(sc.get('sessions') or [], 1):
            days = sorted({int(d) for d in (x.get('days') or []) if str(d).isdigit() and 0 <= int(d) <= 6})
            a, b = _minutes(x.get('start')), _minutes(x.get('end'))
            if not days: raise CourseError(f'Session {i}: pick at least one day.')
            if a is None or b is None: raise CourseError(f'Session {i}: times look like 14:00.')
            if b <= a: raise CourseError(f'Session {i}: it has to end after it starts.')
            sessions.append({'days': days, 'start': f'{a // 60:02d}:{a % 60:02d}', 'end': f'{b // 60:02d}:{b % 60:02d}'})
        frm, until = str(sc.get('from') or ''), str(sc.get('until') or '')
        if frm and not _date(frm): raise CourseError('The "from" date looks like 2027-01-11.')
        if until and not _date(until): raise CourseError('The "until" date looks like 2027-04-09.')
        if frm and until and _date(until) < _date(frm): raise CourseError('The "until" date is before the "from" date.')
        limit = bool(sc.get('limit'))
        if limit and not sessions: raise CourseError('Add at least one session, or let students in any time.')
        r['schedule'] = {'limit': limit, 'sessions': sessions, 'from': frm, 'until': until}
    return r


def fmt_time(dt):
    return dt.strftime('%I:%M %p').lstrip('0')


GROUP_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$')


def parse_groups(data):
    """{email: group} from either {"email": "group"} or {"group": ["email", ...]}, plus the entries that made no sense."""
    if not isinstance(data, dict): raise CourseError('A groups file is a JSON object: {"email": "group"} or {"group": ["email", ...]}.')
    m, bad = {}, []
    def add(email, group):
        e, g = norm_email(email), str(group).strip()
        if EMAIL_RE.fullmatch(e) and GROUP_ID_RE.match(g): m[e] = g
        else: bad.append(f'{email}: {group}')
    for k, v in data.items():
        if isinstance(v, list):
            for e in v: add(e, k)
        elif isinstance(v, (str, int)) and not isinstance(v, bool): add(k, v)
        else: bad.append(str(k))
    return m, bad
CODE_LIFE, CODE_TRIES, CODE_GAP = 10 * 60, 5, 45          # one-time codes: valid 10 minutes, 5 tries, one email per 45 s
SESSION_LIFE = {'student': 14 * 86400, 'staff': 7 * 86400}
INVITE_LIFE = 7 * 86400


class CourseError(Exception):
    """Something the person should be told (wrong code, not on the roster, ...)."""


def norm_email(e):
    return str(e or '').strip().lower()


def group_file_name(group):
    """A group id as a safe file name."""
    return re.sub(r'[^A-Za-z0-9_-]', '_', str(group))[:60] or '_'


def _hash(s):
    return hashlib.sha256(s.encode()).hexdigest()


def hash_password(pw):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f'scrypt${salt.hex()}${h.hex()}'


def check_password(pw, stored):
    try:
        _, salt, h = stored.split('$')
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, AttributeError):
        return False


def read_json(path, default):
    try: return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError): return default


def write_json(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=1), encoding='utf-8')
    os.replace(tmp, path)


class Mailer:
    """Sends the one-time codes and staff invites. course.json "email": {"method": "console" | "sendmail" | "smtp", ...}.
    The SMTP password comes from the environment variable named by "password_env" (default BLOCKLAB_SMTP_PASSWORD) if
    it is set, otherwise from the course's email-password file (which the owner sets in the game)."""
    def __init__(self, cfg, log=print, password=lambda: ''):
        self.cfg, self.log, self.saved_password = cfg or {}, log, password

    def password(self):
        return os.environ.get(self.cfg.get('password_env', 'BLOCKLAB_SMTP_PASSWORD'), '') or self.saved_password()

    def send(self, to, subject, body, html=None):
        """Log it, and email it in the background so a slow mail server never holds up the game."""
        self.log(f'[email to {to}] {subject}\n    ' + body.strip().replace('\n', '\n    '))   # always in the console too, for testing
        if self.cfg.get('method', 'console') == 'console': return
        def background():
            try: self.deliver(to, subject, body, html)
            except Exception as e: self.log(f'[email] could not send to {to}: {describe_mail_error(e)}')
        threading.Thread(target=background, daemon=True).start()

    def deliver(self, to, subject, body, html=None):
        """Send now; raises if it fails."""
        method = self.cfg.get('method', 'console')
        if method == 'console': return
        msg = self.message(to, subject, body, html)
        if method == 'sendmail':
            subprocess.run([self.cfg.get('sendmail', '/usr/sbin/sendmail'), '-t', '-oi'], input=msg.as_bytes(), check=True, timeout=30)
        elif method == 'smtp':
            host, port = self.cfg.get('host') or 'localhost', int(self.cfg.get('port') or 587)
            cls = smtplib.SMTP_SSL if self.cfg.get('ssl') else smtplib.SMTP
            with cls(host, port, timeout=30) as s:
                if not self.cfg.get('ssl') and self.cfg.get('starttls', True): s.starttls()
                user = self.cfg.get('user')
                if user: s.login(user, self.password())
                s.send_message(msg)
        else:
            raise CourseError(f'Unknown email method "{method}" in course.json')

    def message(self, to, subject, body, html=None):
        """Plain text, plus the HTML version with the logo attached inline when there is one."""
        msg = EmailMessage(); msg['To'] = to; msg['Subject'] = subject
        msg['From'] = self.cfg.get('from') or f'BlockLab <blocklab@{socket.gethostname()}>'
        msg.set_content(body)
        if html:
            msg.add_alternative(html, subtype='html')
            if emails.LOGO.exists():
                msg.get_payload()[1].add_related(emails.LOGO.read_bytes(), 'image', 'png', cid='<logo>', filename='blocklab.png')
        return msg


def describe_mail_error(e):
    """A short, readable reason an email could not be sent."""
    if isinstance(e, smtplib.SMTPAuthenticationError): return 'the mail server did not accept the username or password.'
    if isinstance(e, smtplib.SMTPNotSupportedError): return 'the mail server does not support that security setting (try another).'
    if isinstance(e, (socket.gaierror,)): return 'could not find that mail server. Check the server name.'
    if isinstance(e, (ConnectionRefusedError, TimeoutError, socket.timeout)): return 'could not connect to the mail server. Check the server name and port.'
    if isinstance(e, smtplib.SMTPRecipientsRefused): return 'the mail server refused that address.'
    if isinstance(e, smtplib.SMTPSenderRefused): return 'the mail server refused the From address. Many servers need it to be your account\'s own address.'
    if isinstance(e, FileNotFoundError): return 'this machine has no sendmail program. Use SMTP instead.'
    if isinstance(e, subprocess.CalledProcessError): return f'sendmail failed (exit code {e.returncode}).'
    if isinstance(e, smtplib.SMTPException) and getattr(e, 'smtp_error', None):
        err = e.smtp_error.decode(errors='replace') if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        return f'the mail server said: {err[:200]}'
    return f'{type(e).__name__}: {str(e)[:200]}'


class Course:
    def __init__(self, folder, log=print):
        self.dir = Path(folder).resolve()
        self.log = log
        if not (self.dir / 'course.json').exists():
            raise CourseError(f'{self.dir} is not a course folder (no course.json). Make one with: python -m blocklab --course {folder} --setup')
        self.cfg = read_json(self.dir / 'course.json', {})
        self.name = self.cfg.get('name') or self.dir.name
        self.mailer = Mailer(self.cfg.get('email'), log, self._email_password)
        self.codes = {}            # email -> {hash, expires, tries, sent}
        self._roster = (None, set())
        self._groups = {}          # world id -> (mtime, {email: group})
        self._everyone = None      # (when, every email in any world's groups)
        self.sessions = {k: v for k, v in read_json(self.dir / 'sessions.json', {}).items() if v.get('expires', 0) > time.time()}

    # ----- files -----
    @property
    def staff(self): return read_json(self.dir / 'staff.json', {'accounts': [], 'invites': []})
    def save_staff(self, s): write_json(self.dir / 'staff.json', s)
    def save_sessions(self): write_json(self.dir / 'sessions.json', self.sessions)

    def base_url(self):
        return self.cfg.get('url', '').rstrip('/')

    # ----- email settings (the owner edits these in the game) -----
    def _email_password(self):
        try: return (self.dir / 'email-password').read_text(encoding='utf-8').strip()
        except OSError: return ''

    def email_settings(self):
        e = self.cfg.get('email') or {}
        env = e.get('password_env', 'BLOCKLAB_SMTP_PASSWORD')
        return {'method': e.get('method', 'console'), 'from': e.get('from', ''), 'host': e.get('host', ''),
                'port': int(e.get('port') or 587), 'security': 'ssl' if e.get('ssl') else ('starttls' if e.get('starttls', True) else 'none'),
                'user': e.get('user', ''), 'passwordSaved': bool(self._email_password()),
                'passwordFromEnv': env if os.environ.get(env) else ''}

    def set_email(self, new):
        if not isinstance(new, dict): raise CourseError('Bad email settings.')
        e = dict(self.cfg.get('email') or {})
        method = str(new.get('method', e.get('method', 'console')))
        if method not in ('console', 'sendmail', 'smtp'): raise CourseError('Email method must be console, sendmail or smtp.')
        e['method'] = method
        for k in ('from', 'host', 'user'):
            if k in new: e[k] = str(new[k] or '').strip()[:200]
        if 'port' in new:
            try: port = int(new['port'])
            except (TypeError, ValueError): port = 0
            if not 0 < port < 65536: raise CourseError('The port is a number, usually 587 (STARTTLS) or 465 (SSL).')
            e['port'] = port
        if 'security' in new:
            sec = str(new['security'])
            if sec not in ('starttls', 'ssl', 'none'): raise CourseError('Security must be starttls, ssl or none.')
            e['ssl'], e['starttls'] = sec == 'ssl', sec == 'starttls'
        if method == 'smtp' and not e.get('host'): raise CourseError('Type the mail server, e.g. smtp.office365.com.')
        path = self.dir / 'email-password'
        if new.get('password'):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)      # readable by the server's account only
            with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write(str(new['password']))
            os.chmod(path, 0o600)
        elif new.get('clearPassword') and path.exists():
            path.unlink()
        self.cfg['email'] = e
        write_json(self.dir / 'course.json', self.cfg)
        self.mailer = Mailer(e, self.log, self._email_password)

    def test_email(self, to):
        """Send a test email now (blocks; run it off the event loop). Raises CourseError with a readable reason."""
        if self.mailer.cfg.get('method', 'console') == 'console':
            raise CourseError('Email is set to "console", so nothing is sent; codes only appear in the server\'s console. Choose SMTP or sendmail first.')
        try:
            self.mailer.deliver(to, *emails.test_email(self.name))
        except Exception as e:
            raise CourseError(f'Could not send: {describe_mail_error(e)}') from e

    # ----- the roster (a file on the server: emails anywhere in it; CSV or one per line both work) -----
    def roster(self):
        path = Path(os.path.expanduser(self.cfg.get('roster', ''))) if self.cfg.get('roster') else None
        if not path or not path.exists():
            if path: self.log(f'[course] roster file not found: {path}')
            return set()
        mtime = path.stat().st_mtime
        if self._roster[0] != mtime:
            text = path.read_text(encoding='utf-8', errors='replace')
            self._roster = (mtime, {norm_email(e) for e in EMAIL_RE.findall(text)})
            self.log(f'[course] roster: {len(self._roster[1])} emails from {path}')
        return self._roster[1]

    # ----- worlds -----
    def world_dir(self, wid): return self.dir / 'worlds' / wid
    def worlds(self):
        out = []
        for d in sorted((self.dir / 'worlds').glob('*/world.json')):
            w = read_json(d, {}); w['id'] = d.parent.name
            out.append(w)
        return out
    def world(self, wid):
        if not WORLD_ID_RE.match(str(wid or '')): raise CourseError('No such world')
        w = read_json(self.world_dir(wid) / 'world.json', None)
        if w is None: raise CourseError('No such world')
        w['id'] = wid
        return w
    def save_world(self, wid, w):
        write_json(self.world_dir(wid) / 'world.json', {k: v for k, v in w.items() if k != 'id'})
    def new_world_id(self, title):
        base = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:30] or 'world'
        wid, n = base, 2
        while self.world_dir(wid).exists(): wid, n = f'{base}-{n}', n + 1
        return wid

    # ----- what students may do in a world, and when -----
    def tz(self):
        """The course's time zone (course.json "timezone", default America/Toronto); the machine's own if that's unknown."""
        try:
            from zoneinfo import ZoneInfo
            return ZoneInfo(self.cfg.get('timezone') or 'America/Toronto')
        except Exception:
            return datetime.now().astimezone().tzinfo

    def tz_name(self):
        return self.cfg.get('timezone') or 'America/Toronto'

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

    def access(self, wid, now=None):
        """Whether students can be in a world now: {open, closes (epoch seconds or None), text}."""
        w = self.world(wid)
        if w.get('hidden'): return {'open': False, 'closes': None, 'text': 'Not open yet'}
        sc = self.rules(wid)['schedule']
        if not sc.get('limit'): return {'open': True, 'closes': None, 'text': ''}
        tz = self.tz()
        now = datetime.fromtimestamp(now if now is not None else time.time(), tz)
        frm, until = _date(sc.get('from')), _date(sc.get('until'))
        def in_range(d): return (not frm or d >= frm) and (not until or d <= until)
        def at(d, hhmm):
            m = _minutes(hhmm); return datetime(d.year, d.month, d.day, m // 60, m % 60, tzinfo=tz)
        today = now.date()
        if in_range(today):
            for x in sc['sessions']:
                if today.weekday() in x['days'] and at(today, x['start']) <= now < at(today, x['end']):
                    end = at(today, x['end'])
                    return {'open': True, 'closes': end.timestamp(), 'text': f'Open until {fmt_time(end)}'}
        nxt = None
        for k in range(0, 15):
            d = today + timedelta(days=k)
            if not in_range(d): continue
            for x in sc['sessions']:
                st = at(d, x['start'])
                if d.weekday() in x['days'] and st > now and (nxt is None or st < nxt): nxt = st
            if nxt: break
        if not nxt: return {'open': False, 'closes': None, 'text': 'Closed'}
        when = fmt_time(nxt) if nxt.date() == today else f"{DAY_NAMES[nxt.weekday()]} {nxt.strftime('%b')} {nxt.day}, {fmt_time(nxt)}"
        return {'open': False, 'closes': None, 'text': f'Opens {when}'}

    def schedule_text(self, wid):
        """For staff: "Tue, Thu 14:00–16:00 · Jan 11 – Apr 9", or "Any time"."""
        sc = self.rules(wid)['schedule']
        if not sc.get('limit'): return 'Any time'
        parts = [', '.join(DAY_NAMES[d] for d in x['days']) + f" {x['start']}–{x['end']}" for x in sc['sessions']]
        frm, until = _date(sc.get('from')), _date(sc.get('until'))
        if frm or until:
            f = lambda d: f"{d.strftime('%b')} {d.day}"
            parts.append(f'{f(frm) if frm else "now"} – {f(until) if until else "on"}')
        return ' · '.join(parts)

    def groups(self, wid):
        """{email: group id} for a world: its groups.json, or (older courses) the groups file its world.json points to."""
        w = self.world(wid)
        path = self.world_dir(wid) / 'groups.json'
        if not path.exists():
            path = w.get('groups')
            if not path: return {}
            path = Path(os.path.expanduser(path))
            if not path.is_absolute(): path = self.world_dir(wid) / path
        if not path.exists():
            self.log(f'[course] groups file for {wid} not found: {path}')
            return {}
        mtime = path.stat().st_mtime
        cached = self._groups.get(wid)
        if not cached or cached[0] != (str(path), mtime):
            data = read_json(path, None)
            m = {}
            if data is None: self.log(f'[course] groups file for {wid} is not valid JSON: {path}')
            else:
                try: m = parse_groups(data)[0]
                except CourseError as e: self.log(f'[course] groups file for {wid}: {e}')
            cached = ((str(path), mtime), m); self._groups[wid] = cached
        return cached[1]

    def save_groups(self, wid, m):
        w = self.world(wid)
        write_json(self.world_dir(wid) / 'groups.json', dict(sorted(m.items(), key=lambda kv: (kv[1], kv[0]))))
        if w.pop('groups', None) is not None: self.save_world(wid, w)   # groups now live in the world's own folder
        self._groups.pop(wid, None); self._everyone = None

    def set_group(self, wid, email, group):
        """Put a student in a group (moving them if they were in another). Returns their old group or None."""
        e, g = norm_email(email), str(group or '').strip()
        if not EMAIL_RE.fullmatch(e): raise CourseError('That does not look like an email address.')
        if not GROUP_ID_RE.match(g): raise CourseError('A group ID is letters, digits, - _ or . (up to 40), like g01.')
        m = dict(self.groups(wid)); old = m.get(e); m[e] = g
        self.save_groups(wid, m); return old

    def remove_from_groups(self, wid, email):
        m = dict(self.groups(wid))
        if m.pop(norm_email(email), None) is None: raise CourseError(f'{email} is not in a group in this world.')
        self.save_groups(wid, m)

    def import_groups(self, wid, data, replace=False):
        """Groups from an uploaded file. Adds to (or with replace, replaces) the world's groups. Returns (count, bad entries)."""
        new, bad = parse_groups(data)
        if not new: raise CourseError('No email-to-group entries in that file.' + (f' Not understood: {", ".join(bad[:3])}' if bad else ''))
        m = {} if replace else dict(self.groups(wid))
        m.update(new); self.save_groups(wid, m)
        return len(new), bad

    def may_sign_in(self, email):
        """Students on the roster file, and anyone staff have put in a world's groups."""
        email = norm_email(email)
        if email in self.roster(): return True
        if self._everyone is None or time.time() - self._everyone[0] > 30:
            everyone = set()
            for w in self.worlds():
                try: everyone.update(self.groups(w['id']))
                except CourseError: pass
            self._everyone = (time.time(), everyone)
        return email in self._everyone[1]

    def group_list(self, wid):
        """Every group in a world: id, members, whether its copy exists yet."""
        by = {}
        for e, g in self.groups(wid).items(): by.setdefault(g, []).append(e)
        copies = self.world_dir(wid) / 'copies'
        return [{'id': g, 'members': sorted(m), 'started': (copies / f'{group_file_name(g)}.json').exists()} for g, m in sorted(by.items())]

    # ----- one-time codes for students -----
    def send_code(self, email):
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email): raise CourseError('That does not look like an email address.')
        if not self.may_sign_in(email):
            self.log(f'[course] sign-in code asked for {email}: not on the roster or in any group')
            return   # the reply does not say whether the email is on the roster
        c = self.codes.get(email)
        if c and time.time() - c['sent'] < CODE_GAP: raise CourseError('A code was just sent. Wait a minute before asking for another.')
        code = f'{secrets.randbelow(10 ** 6):06d}'
        self.codes[email] = {'hash': _hash(email + code), 'expires': time.time() + CODE_LIFE, 'tries': 0, 'sent': time.time()}
        self.mailer.send(email, *emails.code_email(self.name, code, CODE_LIFE // 60))

    def check_code(self, email, code):
        email = norm_email(email); c = self.codes.get(email)
        if not c or c['expires'] < time.time(): raise CourseError('That code has expired. Ask for a new one.')
        c['tries'] += 1
        if c['tries'] > CODE_TRIES:
            self.codes.pop(email, None); raise CourseError('Too many tries. Ask for a new code.')
        if not hmac.compare_digest(c['hash'], _hash(email + str(code).strip())): raise CourseError('That code is not right.')
        self.codes.pop(email, None)
        if not self.may_sign_in(email): raise CourseError('You are not on the course roster.')
        return self.new_session(email, 'student', email.split('@')[0])

    # ----- staff -----
    def staff_account(self, email):
        email = norm_email(email)
        return next((a for a in self.staff['accounts'] if a['email'] == email), None)

    def staff_sign_in(self, email, password):
        a = self.staff_account(email)
        if not a or not check_password(str(password), a.get('pw', '')): raise CourseError('Wrong email or password.')
        return self.new_session(a['email'], 'owner' if a.get('role') == 'owner' else 'staff', a.get('name') or a['email'].split('@')[0])

    def add_staff(self, email, name, password, role='staff'):
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email): raise CourseError('That does not look like an email address.')
        if len(str(password)) < 8: raise CourseError('Use a password of at least 8 characters.')
        s = self.staff
        s['accounts'] = [a for a in s['accounts'] if a['email'] != email] + [{'email': email, 'name': str(name or '').strip()[:40] or email.split('@')[0], 'role': role, 'pw': hash_password(str(password))}]
        self.save_staff(s)

    def invite(self, email, by):
        """Make an invite (good for 7 days) and email its link. Returns the link."""
        email = norm_email(email)
        if not EMAIL_RE.fullmatch(email): raise CourseError('That does not look like an email address.')
        if self.staff_account(email): raise CourseError(f'{email} already has a staff account.')
        token = secrets.token_urlsafe(24)
        s = self.staff
        s['invites'] = [i for i in s.get('invites', []) if i['email'] != email and i['expires'] > time.time()]
        s['invites'].append({'email': email, 'hash': _hash(token), 'expires': time.time() + INVITE_LIFE, 'by': by})
        self.save_staff(s)
        link = f'{self.base_url() or "http://<this server>"}/?invite={token}'
        self.mailer.send(email, *emails.invite_email(self.name, by, link, INVITE_LIFE // 86400))
        return link

    def invite_info(self, token):
        h = _hash(str(token)); inv = next((i for i in self.staff.get('invites', []) if i['hash'] == h and i['expires'] > time.time()), None)
        if not inv: raise CourseError('This invite link has expired or was already used. Ask for a new one.')
        return inv

    def accept_invite(self, token, name, password):
        inv = self.invite_info(token)
        self.add_staff(inv['email'], name, password)
        s = self.staff; s['invites'] = [i for i in s['invites'] if i['hash'] != inv['hash']]; self.save_staff(s)
        self.log(f'[course] staff account made for {inv["email"]}')
        return self.staff_sign_in(inv['email'], password)

    def staff_list(self):
        s = self.staff
        return {'accounts': [{'email': a['email'], 'name': a.get('name', ''), 'role': a.get('role', 'staff')} for a in s['accounts']],
                'invites': [{'email': i['email'], 'expires': i['expires']} for i in s.get('invites', []) if i['expires'] > time.time()]}

    def remove_staff(self, email):
        email = norm_email(email); s = self.staff
        if any(a['email'] == email and a.get('role') == 'owner' for a in s['accounts']): raise CourseError('The server owner cannot be removed.')
        s['accounts'] = [a for a in s['accounts'] if a['email'] != email]
        s['invites'] = [i for i in s.get('invites', []) if i['email'] != email]
        self.save_staff(s)
        self.sessions = {k: v for k, v in self.sessions.items() if v['email'] != email}; self.save_sessions()

    # ----- sessions -----
    def new_session(self, email, role, name):
        token = secrets.token_urlsafe(32)
        self.sessions[_hash(token)] = {'email': email, 'role': role, 'name': name,
                                       'expires': time.time() + SESSION_LIFE['student' if role == 'student' else 'staff']}
        self.save_sessions()
        return token, self.sessions[_hash(token)]

    def session(self, token):
        s = self.sessions.get(_hash(str(token or '')))
        if not s or s['expires'] < time.time(): return None
        if s['role'] == 'student' and not self.may_sign_in(s['email']): return None       # dropped from the roster
        if s['role'] != 'student' and not self.staff_account(s['email']): return None      # staff account removed
        return s

    def sign_out(self, token):
        if self.sessions.pop(_hash(str(token or '')), None): self.save_sessions()


def setup(folder, *, name, owner_email, owner_name, password, roster='', url=''):
    """Make a course folder with its owner account (python -m blocklab --course DIR --setup)."""
    d = Path(folder)
    if (d / 'course.json').exists(): raise CourseError(f'{d} already has a course.json')
    write_json(d / 'course.json', {
        'name': name, 'roster': roster, 'url': url,
        'email': {'method': 'console', 'from': '', 'host': 'localhost', 'port': 587, 'starttls': True, 'user': '', 'password_env': 'BLOCKLAB_SMTP_PASSWORD'},
    })
    (d / 'worlds').mkdir(parents=True, exist_ok=True)
    c = Course(d)
    c.add_staff(owner_email, owner_name, password, role='owner')
    return c
