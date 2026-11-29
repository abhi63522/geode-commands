"""Runs on the host after all distros finished: merges harvest/out/*.json into harvest/data/ + HARVEST.md."""
import glob, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out')
DATA = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'data')
REPORT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, 'HARVEST.md')
SHOW = ['ubuntu2204', 'ubuntu2404', 'debian', 'fedora', 'arch']      # display order
PREF = ['fedora', 'arch', 'debian', 'ubuntu2404', 'ubuntu2204']      # newest tool wording first


def tail(path, n=8):
    try:
        return ''.join(open(path, errors='replace').readlines()[-n:]).rstrip()
    except OSError:
        return '(no log)'


def main():
    dist = {}
    for p in sorted(glob.glob(os.path.join(OUT, '*.json'))):
        d = json.load(open(p, encoding='utf-8'))
        dist[d['distro']] = d
    if not dist:
        print('no scan results found in', OUT)
        sys.exit(1)
    order = [d for d in SHOW if d in dist] + sorted(set(dist) - set(SHOW))
    pref = [d for d in PREF if d in dist] + sorted(set(dist) - set(PREF))
    first = dist[order[0]]['commands']
    rows = {d: {c['name']: c for c in dist[d]['commands']} for d in order}
    cmds = []
    for idx, c0 in enumerate(first):
        name = c0['name']
        have = [d for d in pref if rows[d].get(name, {}).get('found')]
        flags = {}
        for d in have:
            for f in rows[d][name]['flags']:
                key = next((n for n in f['names'] if n.startswith('--')), f['names'][0])
                e = flags.get(key)
                if not e:
                    flags[key] = {'n': list(f['names']), 'a': f['arg'], 'd': f['desc'], 'on': [d]}
                else:
                    e['n'] += [x for x in f['names'] if x not in e['n']]
                    e['a'] = e['a'] or f['arg']
                    e['d'] = e['d'] or f['desc']
                    e['on'].append(d)
        for e in flags.values():
            e['on'] = [d for d in order if d in e['on']]
        pick = lambda k: next((rows[d][name][k] for d in have if rows[d][name].get(k)), '')
        srcs = [rows[d][name]['source'] for d in have]
        cmds.append({
            'name': name, 'tier': c0['tier'], 'order': idx, 'kind': c0['kind'],
            'summary': pick('summary'), 'usage': pick('usage'),
            'found_on': [d for d in order if d in have],
            'missing_on': [d for d in order if d not in have],
            'versions': {d: rows[d][name]['version'] for d in order if d in have and rows[d][name]['version']},
            'source': srcs[0] if srcs else 'none',
            'flags': list(flags.values()),
        })
    gen = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())
    os.makedirs(DATA, exist_ok=True)
    meta = {d: {'os': dist[d]['os']} for d in order}
    json.dump({'generated': gen, 'distros': meta, 'commands': cmds},
              open(os.path.join(DATA, 'commands.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    # search index: main commands first (tier, then list order); each command row, then its flags
    rowsx = []
    for c in sorted(cmds, key=lambda c: (c['tier'], c['order'])):
        if not c['found_on']:
            continue
        rowsx.append({'t': c['name'], 'r': c['tier'], 'd': c['summary'], 'n': len(c['found_on'])})
        for f in c['flags']:
            rowsx.append({'t': c['name'], 'r': c['tier'], 'f': ', '.join(f['n']) + (' ' + f['a'] if f['a'] else ''),
                          'd': f['d'], 'n': len(f['on'])})
    json.dump(rowsx, open(os.path.join(DATA, 'search.json'), 'w', encoding='utf-8'), separators=(',', ':'))

    # ---- short report (small enough to paste) ----
    L = ['# Harvest report', '', 'generated: %s' % gen, '']
    L.append('| distro | os | commands found | flags | packages failed |')
    L.append('|---|---|---|---|---|')
    for d in order:
        cs = dist[d]['commands']
        L.append('| %s | %s | %d/%d | %d | %s |' % (d, dist[d]['os'], sum(c['found'] for c in cs), len(cs),
                 sum(len(c['flags']) for c in cs), ' '.join(dist[d].get('pkgfail', [])) or '-'))
    missing = [d for d in SHOW if d not in dist]
    if missing:
        L += ['', '**NO RESULT from:** ' + ', '.join(missing)]
        for d in missing:
            L += ['', '`%s` log tail:' % d, '```', tail(os.path.join(OUT, d + '.log')), '```']
    nflags = sum(len(c['flags']) for c in cmds)
    L += ['', 'commands: %d total, %d found on every distro, %d found somewhere, **%d flags in total**' % (
        len(cmds), sum(not c['missing_on'] for c in cmds), sum(bool(c['found_on']) for c in cmds), nflags)]
    none = [c['name'] for c in cmds if not c['found_on']]
    part = ['%s (not on %s)' % (c['name'], ','.join(c['missing_on'])) for c in cmds if c['found_on'] and c['missing_on']]
    L += ['', '## Not found on any distro', ', '.join(none) or '-', '', '## Missing on some distros', '; '.join(part) or '-']
    thin = [c for c in cmds if c['found_on'] and len(c['flags']) < 3]

    def first_row(c):
        return rows[next(d for d in pref if rows[d].get(c['name'], {}).get('found'))][c['name']]

    sus = [c for c in thin if first_row(c).get('dash_lines', 0) >= 4]
    L += ['', '## Few flags parsed, but the help text has many option lines (parser may be wrong)',
          ', '.join(c['name'] for c in sus) or '-']
    for c in sus[:6]:
        r = first_row(c)
        L += ['', '`%s` (help args: %s):' % (c['name'], r['help_args']), '```', r.get('raw_head', '')[:700], '```']
    L += ['', '## Few flags parsed, probably really small commands or subcommand tools',
          ', '.join(c['name'] for c in thin if c not in sus) or '-']
    srcs = {}
    for c in cmds:
        if c['found_on']:
            srcs[c['source']] = srcs.get(c['source'], 0) + 1
    L += ['', 'flag sources: ' + ', '.join('%s=%d' % kv for kv in sorted(srcs.items())),
          '(items = real option rows with text, usage = names only from the usage line, bare = names only)']
    open(REPORT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('built:', len(cmds), 'commands,', nflags, 'flags,', len(rowsx), 'search rows')


if __name__ == '__main__':
    main()
