"""Runs on the host after all distros finished: merges harvest/out/*.json into harvest/data/ + HARVEST.md."""
import glob, json, os, shutil, sys, time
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
        flags, subs = {}, {}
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
            for s in rows[d][name].get('subs', []):
                e = subs.get(s['name'])
                if not e:
                    subs[s['name']] = {'s': s['name'], 'a': s['args'], 'd': s['desc'], 'on': [d]}
                else:
                    e['a'] = e['a'] or s['args']
                    e['d'] = e['d'] or s['desc']
                    e['on'].append(d)
        for e in list(flags.values()) + list(subs.values()):
            e['on'] = [d for d in order if d in e['on']]
        pick = lambda k: next((rows[d][name][k] for d in have if rows[d][name].get(k)), '')
        srcs = [rows[d][name]['source'] for d in have]
        cmds.append({
            'name': name, 'tier': c0['tier'], 'order': idx, 'kind': c0['kind'], 'parent': c0.get('parent', ''),
            'summary': pick('summary'), 'usage': pick('usage'),
            'found_on': [d for d in order if d in have],
            'missing_on': [d for d in order if d not in have],
            'versions': {d: rows[d][name]['version'] for d in order if d in have and rows[d][name]['version']},
            'source': srcs[0] if srcs else 'none',
            'flags': list(flags.values()), 'subs': list(subs.values()),
        })
    blurbs = {}
    bp = os.path.join(HERE, 'blurbs.txt')
    if os.path.exists(bp):
        for line in open(bp, encoding='utf-8'):
            if '|' in line and not line.startswith('#'):
                k, v = line.split('|', 1)
                blurbs[k.strip()] = v.strip()
    for c in cmds:
        c['written'] = c['name'] in blurbs
        if c['written']:
            c['summary'] = blurbs[c['name']]
    # a subcommand page without its own summary borrows the line from its parent's subcommand table
    by = {c['name']: c for c in cmds}
    for c in cmds:
        if c['kind'] == 'sub' and not c['summary'] and c['parent'] in by:
            sub = c['name'].split(' ', 1)[1]
            c['summary'] = next((s['d'] for s in by[c['parent']]['subs'] if s['s'] == sub), '')
    gen = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())
    os.makedirs(DATA, exist_ok=True)
    json.dump({'generated': gen, 'distros': {d: {'os': dist[d]['os']} for d in order}, 'commands': cmds},
              open(os.path.join(DATA, 'commands.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    # search index: main commands first (tier, then list order); per command: its row, subcommands, flags
    rowsx = []
    for c in sorted(cmds, key=lambda c: (c['tier'], c['order'])):
        if not c['found_on']:
            continue
        rowsx.append({'t': c['name'], 'r': c['tier'], 'd': c['summary'], 'n': len(c['found_on'])})
        for s in c['subs']:
            rowsx.append({'t': c['name'], 'r': c['tier'], 's': s['s'] + (' ' + s['a'] if s['a'] else ''),
                          'd': s['d'], 'n': len(s['on'])})
        for f in c['flags']:
            rowsx.append({'t': c['name'], 'r': c['tier'], 'f': ', '.join(f['n']) + (' ' + f['a'] if f['a'] else ''),
                          'd': f['d'], 'n': len(f['on'])})
    json.dump(rowsx, open(os.path.join(DATA, 'search.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    os.makedirs(os.path.join(DATA, 'raw'), exist_ok=True)
    for d in order:   # raw help text of every command, so a parser problem can be debugged offline
        src = os.path.join(OUT, d + '.raw.json.gz')
        if os.path.exists(src):
            shutil.copy(src, os.path.join(DATA, 'raw', d + '.json.gz'))

    # ---- short report (small enough to paste) ----
    L = ['# Harvest report', '', 'generated: %s' % gen, '']
    L.append('| distro | os | commands found | flags | subcommand rows | packages failed |')
    L.append('|---|---|---|---|---|---|')
    for d in order:
        cs = dist[d]['commands']
        L.append('| %s | %s | %d/%d | %d | %d | %s |' % (d, dist[d]['os'], sum(c['found'] for c in cs), len(cs),
                 sum(len(c['flags']) for c in cs), sum(len(c.get('subs', [])) for c in cs),
                 ' '.join(dist[d].get('pkgfail', [])) or '-'))
    missing = [d for d in SHOW if d not in dist]
    if missing:
        L += ['', '**NO RESULT from:** ' + ', '.join(missing)]
        for d in missing:
            L += ['', '`%s` log tail:' % d, '```', tail(os.path.join(OUT, d + '.log')), '```']
    nflags = sum(len(c['flags']) for c in cmds)
    nsubs = sum(len(c['subs']) for c in cmds)
    ndesc = sum(1 for c in cmds for f in c['flags'] if f['d'])
    L += ['', 'commands: %d total, %d found on every distro, %d found somewhere' % (
        len(cmds), sum(not c['missing_on'] for c in cmds), sum(bool(c['found_on']) for c in cmds)),
        '**%d flags** (%d with a description = %d%%), **%d subcommands**' % (nflags, ndesc, 100 * ndesc // max(nflags, 1), nsubs)]
    none = [c['name'] for c in cmds if not c['found_on']]
    part = ['%s (not on %s)' % (c['name'], ','.join(c['missing_on'])) for c in cmds if c['found_on'] and c['missing_on']]
    L += ['', '## Not found on any distro', ', '.join(none) or '-', '', '## Missing on some distros', '; '.join(part) or '-']
    thin = [c for c in cmds if c['found_on'] and len(c['flags']) < 3 and not c['subs']]

    def first_row(c):
        return rows[next(d for d in pref if rows[d].get(c['name'], {}).get('found'))][c['name']]

    sus = [c for c in thin if first_row(c).get('dash_lines', 0) >= 4]
    L += ['', '## Few flags parsed, but the help text has many option lines (parser may be wrong)',
          ', '.join(c['name'] for c in sus) or '-']
    for c in sus[:6]:
        r = first_row(c)
        L += ['', '`%s` (help args: %s):' % (c['name'], r['help_args']), '```', r.get('raw_head', '')[:700], '```']
    L += ['', '## Few flags parsed, probably really small commands', ', '.join(c['name'] for c in thin if c not in sus) or '-']
    poor = [c for c in cmds if c['found_on'] and c['tier'] <= 2 and 'dash_sample' in first_row(c)]
    L += ['', '## Under 30%% of flags have a description (%d commands; first 8 shown with sample lines)' % len(poor),
          ', '.join(c['name'] for c in poor) or '-']
    for c in poor[:8]:
        L += ['', '`%s`:' % c['name'], '```'] + first_row(c)['dash_sample'] + ['```']
    srcs = {}
    for c in cmds:
        if c['found_on']:
            srcs[c['source']] = srcs.get(c['source'], 0) + 1
    L += ['', 'flag sources: ' + ', '.join('%s=%d' % kv for kv in sorted(srcs.items())),
          '(items = real option rows with text, usage = names only from the usage line, bare = names only)']
    open(REPORT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('built:', len(cmds), 'commands,', nflags, 'flags,', nsubs, 'subcommands,', len(rowsx), 'search rows')


if __name__ == '__main__':
    main()
