"""Parsing helpers for the harvest robot. Pure functions, no I/O (so they can be unit-tested)."""
import re

TOK = re.compile(r'(?<![\w-])(--?[A-Za-z0-9?@#][\w-]*)(\[?=[^\s,|\]]*\]?)?')
ITEM = re.compile(r'^(\s*)(-\S.*?)\s{2,}(\S.*)$')
COLON = re.compile(r'^(\s*)(-{1,2}[A-Za-z0-9?@#][^:]{0,70}?):\s+(\S.*)$')
SPEC = re.compile(r'^(\s*)(-\S.*?)\s*$')
BADLINE = re.compile(r'(unknown|invalid|illegal|unrecognized) option|Invalid option|Value is required|^\*\*\*', re.I)
ROW = re.compile(r'^\s{1,6}([a-z][a-z0-9-]*)((?:\s+[\[<A-Z][^\s]*)*)(?:\s{2,}|\s+-\s+)(\S.*)$')
USAGE = re.compile(r'^\s*(usage|or)\b', re.I)


def _norm(line):
    line = re.sub(r'(?<=\S)\t+', '  ', line)  # tab after text = column gap
    return line.expandtabs(8).rstrip()


def _clean(s):
    s = re.sub(r'\s+', ' ', s).strip()
    return s if len(s) <= 300 else s[:297] + '...'


def parse_spec(spec):
    """'-A NUM, --after-context=NUM' -> (['-A', '--after-context'], 'NUM'); None if it is prose."""
    spec = re.sub(r'--\[no-\]([\w-]+)', r'--\1, --no-\1', spec)
    if not TOK.match(spec):
        return None
    names, arg = [], ''
    for m in TOK.finditer(spec):
        names.append(m.group(1))
        a = m.group(2)
        if a and not arg:
            arg = ('[' + a.strip('[]=') + ']') if a.startswith('[') else a.lstrip('=')
    rest = TOK.sub(' ', spec)
    groups = re.findall(r'<[^>]*>', rest)
    rest = re.sub(r'<[^>]*>', ' ', rest)
    words = [w for w in re.split(r'[\s,|]+', rest) if w and w.lower() != 'or']
    if len(words) + len(groups) > 1:
        return None
    if not arg and (groups or words):
        arg = (groups or words)[0].lstrip('=')
    return names, arg


def parse_items(text):
    """Option rows: indent, flag spec, 2+ spaces or tab, description (+ wrapped lines)."""
    flags, keys = [], {}
    cur, cur_ind, cur_col = None, 0, 0
    for raw in text.splitlines():
        line = _norm(raw)
        if not line.strip():
            cur = None
            continue
        ind = len(line) - len(line.lstrip())
        m = ITEM.match(line) or COLON.match(line)
        hit = m or SPEC.match(line)
        deeper = cur is not None and cur_col > 0 and ind >= cur_col - 1
        if hit and not deeper:
            ps = parse_spec(hit.group(2))
            if ps:
                names, arg = ps
                desc = m.group(3) if m else ''
                if not m and len(names) > 3:
                    cur = None
                    continue
                key = names[0]
                if (cur is not None and not cur['desc'] and cur_ind == ind and cur.get('_comma')
                        and key not in keys):  # 'a,' then 'b   desc' on the next line = one option
                    cur['names'] += [n for n in names if n not in cur['names']]
                    cur['desc'] = desc
                    cur['arg'] = cur['arg'] or arg
                    cur['_comma'] = hit.group(2).rstrip().endswith(',')
                    cur_col = m.start(3) if m else ind + 4
                    keys[key] = cur
                    continue
                if key in keys:
                    cur = keys[key]
                    if not cur['desc']:
                        cur['desc'] = desc
                else:
                    cur = {'names': names, 'arg': arg, 'desc': desc,
                           '_comma': hit.group(2).rstrip().endswith(',')}
                    keys[key] = cur
                    flags.append(cur)
                cur_ind = ind
                cur_col = m.start(3) if m else ind + 4
                continue
        if cur is not None and ind > cur_ind:
            cur['desc'] = cur['desc'] + ' ' + line.strip()
            continue
        cur = None
    for f in flags:
        f['desc'] = _clean(f['desc'])
        f.pop('_comma', None)
    return flags


def usage_flags(text):
    """Flags named inside usage brackets: [-abc]  [-B arg]  [--long=x]. No descriptions."""
    out = {}

    def add(n, arg=''):
        out.setdefault(n, {'names': [n], 'arg': arg, 'desc': ''})

    for m in re.finditer(r'\[(-[A-Za-z0-9]{2,40})\]', text):
        letters = m.group(1)[1:]
        if len(set(letters)) == len(letters):  # distinct letters = a cluster like -46Aa
            for ch in letters:
                add('-' + ch)
    for m in re.finditer(r'\[(-[A-Za-z0-9?])\s*\|\s*(--[\w-]+)\]', text):
        out.setdefault(m.group(1), {'names': [m.group(1), m.group(2)], 'arg': '', 'desc': ''})
        out[m.group(2)] = out[m.group(1)]
    for m in re.finditer(r'\[(-[A-Za-z0-9?])(?:\s+|=)([^\]\s|-][^\]]*)\]', text):
        add(m.group(1), m.group(2).strip())
    for m in re.finditer(r'\[(--[\w-]+)(?:[ =]([^\]]*))?\]', text):
        add(m.group(1), (m.group(2) or '').strip())
    for m in re.finditer(r'\[(-[A-Za-z0-9?])\]', text):
        add(m.group(1))
    uniq = []
    for f in out.values():
        if f not in uniq:
            uniq.append(f)
    return uniq


def bare_flags(text, cap=150):
    """Last resort (find, ...): every -word / --word token in the text. No descriptions."""
    seen, out = set(), []
    for m in re.finditer(r'(?<![\w-])(--?[A-Za-z][\w-]+)\b', text):
        n = m.group(1)
        if n not in seen:
            seen.add(n)
            out.append({'names': [n], 'arg': '', 'desc': ''})
    return out[:cap]


def extract(text):
    """-> (flags, source) with source in items | usage | bare | none"""
    items = parse_items(text)
    if len([f for f in items if f['desc']]) >= 3:
        return items, 'items'
    items = [f for f in items if f['desc']]
    seen = {f['names'][0] for f in items}
    extra = [f for f in usage_flags(text) if f['names'][0] not in seen]
    seen |= {f['names'][0] for f in extra}
    bare = [f for f in bare_flags(text) if f['names'][0] not in seen]
    allf = items + extra + bare
    if bare:
        return allf, 'bare'
    if extra:
        return allf, 'usage'
    return allf, ('items' if items else 'none')


def summary(text):
    lines = text.splitlines()[:16]
    for i, line in enumerate(lines):
        s = line.strip()
        if (not s or len(s) < 12 or BADLINE.search(s) or USAGE.match(line) or s.startswith('-')
                or line[:1].isspace() or s.endswith(':') or re.match(r'^[\w./-]+ [\[<{(]', s)):
            continue
        for nxt in lines[i + 1:i + 3]:   # sentence wrapped over lines
            if s.endswith('.') or not nxt.strip() or nxt[:1].isspace() or nxt.strip().startswith('-'):
                break
            s += ' ' + nxt.strip()
        return s[:240] if s.endswith('.') else ''
    return ''


def usage_line(text):
    for line in text.splitlines()[:20]:
        if USAGE.match(line):
            return re.sub(r'\s+', ' ', line).strip()[:200]
    return ''


def version_line(text):
    for line in text.splitlines()[:6]:
        if re.search(r'\d', line):
            return line.strip()[:120]
    return ''


def parse_rows(text):
    """Subcommand table rows. Only used for tools marked +rows in commands.txt."""
    out, seen = [], set()
    for raw in text.splitlines():
        line = _norm(raw)
        m = ROW.match(line)
        if m and m.group(1) not in seen and not BADLINE.search(line):
            seen.add(m.group(1))
            out.append({'name': m.group(1), 'args': m.group(2).strip(), 'desc': _clean(m.group(3))})
    return out
