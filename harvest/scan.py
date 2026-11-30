"""Runs INSIDE one distro image. python3 harvest/scan.py NAME  ->  harvest/out/NAME.json (+ NAME.raw.json.gz)"""
import gzip, json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse

LIMIT = 10 ** 6  # parsed output must never be cut (old bug: 2000-char cap)
RAW_CAP = 20000  # raw help kept per command, so the parser can be debugged offline
ENV = dict(os.environ, LC_ALL='C', TERM='dumb', PAGER='cat', MANPAGER='cat',
           SYSTEMD_PAGER='', GIT_PAGER='cat', COLUMNS='200')


def run(args, timeout=15):
    try:
        p = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, env=ENV)
        return p.returncode, p.stdout.decode('utf-8', 'replace')[:LIMIT]
    except subprocess.TimeoutExpired:
        return 124, ''
    except Exception:
        return 127, ''


def read_list(path):
    """line: tier name[|alt] [help args] [+rows]
       name = b:cd (bash builtin)  |  sub:git:commit (a subcommand: runs 'git commit <help args>')"""
    rows = []
    for line in open(path, encoding='utf-8'):
        line = line.split('#', 1)[0].strip()
        if line:
            parts = line.split()
            rows.append((int(parts[0]), parts[1], parts[2:]))
    return rows


def scan_one(tier, spec, extra):
    rows_on = '+rows' in extra
    extra = [a for a in extra if a != '+rows']
    builtin, sub = spec.startswith('b:'), spec.startswith('sub:')
    if sub:
        _, tool, subname = spec.split(':', 2)
        names, shown = [tool], tool + ' ' + subname
    else:
        names = spec[2:].split('|') if builtin else spec.split('|')
        shown = names[0]
    res = {'name': shown, 'tier': tier, 'kind': 'builtin' if builtin else 'sub' if sub else 'cmd',
           'found': False, 'exe': '', 'version': '', 'help_args': '', 'usage': '',
           'summary': '', 'source': 'none', 'flags': [], 'subs': []}
    if sub:
        res['parent'] = names[0]
    if builtin:
        variants = [['bash', '-c', 'help ' + names[0]]]
        res['exe'], res['found'] = 'bash', True
    else:
        exe = next((n for n in names if shutil.which(n)), None)
        if not exe:
            return res, ''
        res['found'], res['exe'] = True, exe
        if sub:
            variants = [[exe, subname] + (extra or ['-h'])]
        else:
            variants = [[exe] + extra] if extra else [[exe, '--help'], [exe, '-h']]
            code, out = run([exe, '--version'])
            res['version'] = parse.version_line(out) if code == 0 else ''
    best, best_rows = None, ([], '')
    for v in variants:
        code, out = run(v)
        flags, src = parse.extract(out)
        if best is None or len(flags) > len(best[1]):
            best = (out, flags, src, v)
        if rows_on:
            r = parse.parse_rows(out)
            if len(r) > len(best_rows[0]):
                best_rows = (r, out)
        if src == 'items' and not rows_on:
            break
    out, flags, src, v = best
    res.update(flags=flags, source=src, help_args=' '.join(v[1:]) if not builtin else 'help',
               usage=parse.usage_line(out), summary=parse.summary(out), subs=best_rows[0])
    if builtin:  # 'help cd' = usage line, then one-line summary
        lines = [l for l in out.splitlines() if l.strip()]
        res['usage'] = lines[0][:200] if lines else ''
        res['summary'] = lines[1].strip()[:200] if len(lines) > 1 else ''
    res['dash_lines'] = sum(1 for l in out.splitlines() if re.match(r'\s*-', l))
    if len(flags) < 3:
        res['raw_head'] = '\n'.join(out.splitlines()[:14])[:1200]
    desc = sum(1 for f in flags if f['desc'])
    if len(flags) >= 5 and desc * 10 < len(flags) * 3:   # under 30% described: keep a sample to debug
        res['dash_sample'] = [l.replace('\t', '→')[:100] for l in out.splitlines() if re.match(r'\s*-', l)][:5]
    return res, out[:RAW_CAP]


def main():
    name = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'out')
    listfile = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, 'commands.txt')
    os.makedirs(outdir, exist_ok=True)
    osname = ''
    try:
        for l in open('/etc/os-release'):
            if l.startswith('PRETTY_NAME='):
                osname = l.split('=', 1)[1].strip().strip('"')
    except OSError:
        pass
    cmds, raw = [], {}
    for t, n, a in read_list(listfile):
        r, text = scan_one(t, n, a)
        cmds.append(r)
        if text:
            raw[r['name']] = text
    failed = os.path.join(outdir, name + '.pkgfail')
    pkgfail = open(failed).read().split() if os.path.exists(failed) else []
    data = {'distro': name, 'os': osname, 'time': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()),
            'pkgfail': pkgfail, 'commands': cmds}
    with open(os.path.join(outdir, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
    with gzip.open(os.path.join(outdir, name + '.raw.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump(raw, f, separators=(',', ':'))
    print('%s: %d commands, %d found, %d flags, %d subcommand rows' % (
        name, len(cmds), sum(c['found'] for c in cmds), sum(len(c['flags']) for c in cmds),
        sum(len(c['subs']) for c in cmds)))


if __name__ == '__main__':
    main()
