"""Builds docs/ai-agents/laptop-claude-code-log.md from the Claude Code session files on the laptop.

For each request: what was asked, which files the agent changed, what it ran, and what it reported back.
Secrets and e-mail addresses are redacted. Usage: python make_ai_worklog.py <sessions dir> <output.md>
"""
import json, re, sys, glob, os
from datetime import datetime, timedelta

SRC, OUT = sys.argv[1], sys.argv[2]
REDACT = [
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----', re.S), '[private key removed]'),
    (re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'), '[email]'),
    (re.compile(r'\b(tskey-[\w-]+|ghp_\w+|github_pat_\w+|sk-[\w-]{20,}|AIza[\w-]{30,}|eyJ[\w-]{15,}\.eyJ[\w.-]+)'), '[token removed]'),
    (re.compile(r'(?i)\b(password|passwd|passcode|pwd|secret|token|api[_ -]?key)\b(\s*(?:is|=|:)\s*)(?![<\$\{\[])(\S{3,})'), r'\1\2[removed]'),
]


def clean(s, limit=None):
    for rx, rep in REDACT:
        s = rx.sub(rep, s)
    s = s.replace('\r', '').strip()
    if limit and len(s) > limit:
        s = s[:limit].rstrip() + ' [...]'
    return s


def when(ts):
    try:
        return datetime.fromisoformat(ts.replace('Z', '+00:00')) + timedelta(hours=5, minutes=30)
    except Exception:
        return None


def user_text(o):
    m = o.get('message') or {}
    c = m.get('content')
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        if any(b.get('type') == 'tool_result' for b in c if isinstance(b, dict)):
            return ''
        return '\n'.join(b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text')
    return ''


turns, seen = [], set()
for f in glob.glob(os.path.join(SRC, '*.jsonl')):
    cur = None
    for line in open(f, encoding='utf-8', errors='replace'):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get('isSidechain') or o.get('isMeta') or o.get('isCompactSummary'):
            continue
        uid = o.get('uuid')
        if uid:
            if uid in seen:  # resumed sessions repeat earlier lines
                continue
            seen.add(uid)
        t = o.get('type')
        if t == 'user':
            raw = user_text(o)
            raw = re.sub(r'<system-reminder.*?</system-reminder>', '', raw, flags=re.S)
            raw = re.sub(r'<pasted_content[^>]*>.*?</pasted_content[^>]*>', '[pasted text]', raw, flags=re.S).strip()
            if not raw:
                continue
            who = 'User'
            if 'cross-session-message' in raw or raw.startswith('Another Claude session'):
                who = 'Jetson agent (message)'
                inner = re.search(r'<cross-session-message[^>]*>(.*?)</cross-session-message>', raw, flags=re.S)
                raw = inner.group(1) if inner else raw
            elif raw.startswith('<') or raw.startswith('[SYSTEM') or raw.startswith('[Request interrupted') or raw.startswith('This session is being continued'):
                continue
            cur = {'t': when(o.get('timestamp', '')), 'who': who, 'ask': clean(raw, 700), 'files': [], 'ran': [], 'out': '', 'last': '', 'denied': 0}
            turns.append(cur)
        elif t == 'assistant' and cur is not None:
            for b in (o.get('message') or {}).get('content') or []:
                if b.get('type') == 'text' and b.get('text', '').strip():
                    cur['last'] = b['text']
                if b.get('type') != 'tool_use':
                    continue
                name, i = b.get('name', ''), b.get('input') or {}
                if name in ('Write', 'Edit') and i.get('file_path'):
                    p = i['file_path'].replace('\\', '/')
                    p = re.sub(r'^.*?/Desktop/sdv/', '', p)
                    p = re.sub(r'^.*?/scratchpad/', '(temporary) ', p)
                    p = re.sub(r'^.*?/\.claude/', '(agent memory) ', p)
                    tag = ('created ' if name == 'Write' else 'edited ') + p
                    if tag not in cur['files']:
                        cur['files'].append(tag)
                elif name in ('Bash', 'PowerShell') and i.get('description'):
                    cur['ran'].append(clean(i['description'], 160))
                elif name.endswith('SendMessage') or name == 'SendMessage':
                    cur['ran'].append('Sent a message to the Jetson agent: ' + clean(str(i.get('summary') or ''), 160))
                elif name.endswith('wrap_up') and i.get('recap'):
                    cur['out'] = clean(i['recap'], 600)

turns = [x for x in turns if x['t']]
turns.sort(key=lambda x: x['t'])
lines = ['# Claude Code on the laptop: request-by-request work log', '',
         'Generated from the session files by `tools/make_ai_worklog.py`. Times are IST. Secrets and e-mail addresses are redacted.',
         '"Changed" lists files the agent wrote or edited with its file tools; changes made through shell scripts appear under "Ran".',
         f'Requests recorded: {len(turns)}. Period: {turns[0]["t"]:%d %b %Y} to {turns[-1]["t"]:%d %b %Y}.', '']
day = None
for x in turns:
    if x['t'].date() != day:
        day = x['t'].date()
        lines += [f'## {day:%d %b %Y}', '']
    lines += [f'### {x["t"]:%H:%M} {x["who"]}', '', '> ' + x['ask'].replace('\n', '\n> '), '']
    if x['files']:
        lines += ['**Changed:** ' + '; '.join(x['files'][:40]) + (f' (+{len(x["files"]) - 40} more)' if len(x['files']) > 40 else ''), '']
    if x['ran']:
        lines += ['**Ran:**'] + [f'- {r}' for r in x['ran'][:25]] + ([f'- (+{len(x["ran"]) - 25} more steps)'] if len(x['ran']) > 25 else []) + ['']
    result = x['out'] or clean(x['last'], 600)
    if result:
        lines += ['**What happened:** ' + result, '']
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'w', encoding='utf-8').write('\n'.join(lines))
print('requests', len(turns), 'bytes', os.path.getsize(OUT))
