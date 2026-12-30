"""The emails a course server sends: sign-in codes, staff invites and the owner's test email.

Each one is (subject, plain text, HTML). The HTML uses tables and inline styles, which is what mail apps understand,
and shows the BlockLab logo from an image attached to the email (cid:logo), so nothing is loaded from the web.
"""

from html import escape
from pathlib import Path

LOGO = Path(__file__).parent / 'data' / 'email-logo.png'

SLATE = '#2b2a31'
SLATE_DARK = '#1d1c22'
GOLD = '#e3b448'
INK = '#24232a'
MUTED = '#6b6874'
PAPER = '#f4f2ee'
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MONO = "'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"


def split_name(course):
    """ "CSC258 Winter 2027" -> ("CSC258", "Winter 2027")."""
    code, _, term = (course or '').partition(' ')
    return code, term


def _page(course, preheader, body_html, footer):
    code, term = split_name(course)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light only"><title>{escape(course)} BlockLab</title></head>
<body style="margin:0;padding:0;background:{PAPER};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{PAPER};">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER};">
<tr><td align="center" style="padding:28px 12px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;border-collapse:separate;">
    <tr><td align="center" style="background:{SLATE_DARK};border:3px solid {GOLD};border-bottom:0;padding:26px 20px 18px;">
      <img src="cid:logo" width="224" height="56" alt="BlockLab" style="display:block;width:224px;height:56px;border:0;">
      <div style="font-family:{FONT};font-size:20px;font-weight:700;letter-spacing:1px;color:{GOLD};margin-top:14px;">{escape(code)}</div>
      {f'<div style="font-family:{FONT};font-size:14px;color:#d9d6cf;margin-top:2px;">{escape(term)}</div>' if term else ''}
    </td></tr>
    <tr><td style="background:#ffffff;border:3px solid {GOLD};border-top:0;padding:28px 30px 30px;font-family:{FONT};font-size:16px;line-height:1.55;color:{INK};">
      {body_html}
    </td></tr>
    <tr><td style="padding:16px 10px 0;font-family:{FONT};font-size:12px;line-height:1.5;color:{MUTED};text-align:center;">{footer}</td></tr>
  </table>
</td></tr></table></body></html>'''


def code_email(course, code, minutes=10):
    subject = f'{code} is your {course} BlockLab code'
    text = (
        f'Your {course} BlockLab sign-in code is\n\n    {code}\n\n'
        f'Type it on the sign-in screen. It works for {minutes} minutes.\n\n'
        f"If you didn't try to sign in, you can ignore this email.\n"
    )
    # one box (not one per digit) so copying it gives exactly the six digits
    digits = (
        f'<td style="background:{SLATE};border-bottom:4px solid #141318;padding:12px 10px 12px 22px;">'
        f'<span style="font-family:{MONO};font-size:34px;font-weight:700;letter-spacing:12px;color:{GOLD};">{escape(code)}</span></td>'
    )
    body = f'''<h1 style="margin:0 0 10px;font-size:22px;line-height:1.3;color:{INK};">Your sign-in code</h1>
      <p style="margin:0 0 22px;">Type this code on the BlockLab sign-in screen to get into {escape(course)}.</p>
      <table role="presentation" align="center" cellpadding="0" cellspacing="0" style="margin:0 auto 22px;"><tr>{digits}</tr></table>
      <p style="margin:0;color:{MUTED};font-size:14px;text-align:center;">It works for {minutes} minutes.</p>'''
    footer = f"You're getting this because someone asked to sign in to {escape(course)} BlockLab with this address. If that wasn't you, ignore it."
    return subject, text, _page(course, f'{code} is your sign-in code. It works for {minutes} minutes.', body, footer)


def invite_email(course, by, link, days=7):
    subject = f'{by} invited you to {course} BlockLab'
    text = (
        f'{by} invited you to be course staff on {course} BlockLab.\n\n'
        f'Set up your account here (the link works for {days} days):\n\n    {link}\n\n'
        f"As staff you can visit any group's world, build the lab templates and manage groups.\n"
    )
    body = f'''<h1 style="margin:0 0 10px;font-size:22px;line-height:1.3;color:{INK};">You're invited to join the course staff</h1>
      <p style="margin:0 0 22px;"><b>{escape(by)}</b> invited you to be staff on {escape(course)} BlockLab. As staff you can visit any group's world, build the lab templates and manage groups.</p>
      <table role="presentation" align="center" cellpadding="0" cellspacing="0" style="margin:0 auto 22px;"><tr>
        <td style="background:{GOLD};border-bottom:4px solid #a77d1f;">
          <a href="{escape(link, quote=True)}" style="display:inline-block;padding:13px 28px;font-family:{FONT};font-size:16px;font-weight:700;color:#1d1c22;text-decoration:none;">Set up my account</a>
        </td></tr></table>
      <p style="margin:0;color:{MUTED};font-size:14px;text-align:center;">The link works for {days} days.</p>
      <p style="margin:18px 0 0;color:{MUTED};font-size:12px;word-break:break-all;">If the button doesn't work, open this link:<br><a href="{escape(link, quote=True)}" style="color:{MUTED};">{escape(link)}</a></p>'''
    footer = f"You're getting this because {escape(by)} invited this address to {escape(course)} BlockLab. If you weren't expecting it, ignore it."
    return subject, text, _page(course, f'{by} invited you to be staff on {course} BlockLab.', body, footer)


def test_email(course):
    subject = f'{course} BlockLab: test email'
    text = (
        f'This is a test from {course} BlockLab. Email is working: sign-in codes and staff invites will reach people.\n'
    )
    body = f'''<h1 style="margin:0 0 10px;font-size:22px;line-height:1.3;color:{INK};">Email is working</h1>
      <p style="margin:0;">This is a test from {escape(course)} BlockLab. Sign-in codes and staff invites will reach people.</p>'''
    return (
        subject,
        text,
        _page(course, 'Email is working.', body, f'Sent from the {escape(course)} BlockLab email settings.'),
    )
