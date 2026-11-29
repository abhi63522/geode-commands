"""Runs INSIDE one distro image. python3 harvest/scan.py NAME  ->  harvest/out/NAME.json"""
import json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse

LIMIT = 10 ** 6  # parsed output must never be cut (old bug: 2000-char cap)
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
    rows = []
    for line in open(path, encoding='utf-8'):
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        tier, name, args = int(parts[0]), parts[1], parts[2:]
        rows.append((tier, name, args))
    return rows


def scan_one(tier, spec, extra):
    builtin = spec.startswith('b:')
    names = spec[2:].split('|') if builtin else spec.split('|')
    res = {'name': names[0], 'tier': tier, 'kind': 'builtin' if builtin else 'cmd',
           'found': False, 'exe': '', 'version': '', 'help_args': '', 'usage': '',
           'summary': '', 'source': 'none', 'flags': []}
    if builtin:
        variants = [['bash', '-c', 'help ' + names[0]]]
        res['exe'] = 'bash'
        res['found'] = True
    else:
        exe = next((n for n in names if shutil.which(n)), None)
        if not exe:
            return res
        res['found'], res['exe'] = True, exe
        variants = [[exe] + extra] if extra else [[exe, '--help'], [exe, '-h']]
        code, out = run([exe, '--version'])
        res['version'] = parse.version_line(out) if code == 0 else ''
    best = None
    for v in variants:
        code, out = run(v)
        flags, src = parse.extract(out)
        if best is None or len(flags) > len(best[1]):
            best = (out, flags, src, v)
        if src == 'items':
            break
    out, flags, src, v = best
    res.update(flags=flags, source=src, help_args=' '.join(v[1:]) if not builtin else 'help',
               usage=parse.usage_line(out), summary=parse.summary(out))
    if builtin:  # 'help cd' = usage line, then one-line summary
        lines = [l for l in out.splitlines() if l.strip()]
        res['usage'] = lines[0][:200] if lines else ''
        res['summary'] = lines[1].strip()[:200] if len(lines) > 1 else ''
    res['dash_lines'] = sum(1 for l in out.splitlines() if re.match(r'\s+-', l))
    if len(flags) < 3:
        res['raw_head'] = '\n'.join(out.splitlines()[:14])[:1200]
    return res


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
    cmds = [scan_one(t, n, a) for t, n, a in read_list(listfile)]
    failed = os.path.join(outdir, name + '.pkgfail')
    pkgfail = open(failed).read().split() if os.path.exists(failed) else []
    data = {'distro': name, 'os': osname, 'time': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()),
            'pkgfail': pkgfail, 'commands': cmds}
    with open(os.path.join(outdir, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
    print('%s: %d commands, %d found, %d flags' % (name, len(cmds), sum(c['found'] for c in cmds),
                                                    sum(len(c['flags']) for c in cmds)))


if __name__ == '__main__':
    main()
