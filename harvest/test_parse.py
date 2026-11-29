"""Parser tests on hand-written samples of old and new help formats. Run: python3 harvest/test_parse.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse

GNU = """Usage: grep [OPTION]... PATTERNS [FILE]...
Search for PATTERNS in each FILE.

Pattern selection and interpretation:
  -E, --extended-regexp     PATTERNS are extended regular expressions
  -e, --regexp=PATTERNS     use PATTERNS for matching
  -A, --after-context=NUM   print NUM lines of trailing context
      --color[=WHEN],
      --colour[=WHEN]       use markers to highlight the matching strings;
                            WHEN is 'always', 'never', or 'auto'
  -d, --directories=ACTION  how to handle directories;
                            ACTION is 'read', 'recurse', or 'skip'
  -NUM                      same as --context=NUM
"""
SORT = """  -b, --ignore-leading-blanks  ignore leading blanks
      --sort=WORD            sort according to WORD:
                               general-numeric -g, human-numeric -h, month -M,
                               numeric -n, random -R, version -V
  -t, --field-separator=SEP  use SEP instead of non-blank to blank transition
"""
BASH = "cd: cd [-L|[-P [-e]] [-@]] [dir]\n    Change the shell working directory.\n\n    Options:\n      -L\tforce symbolic links to be followed: resolve symbolic\n\t\tlinks in DIR after processing instances of `..'\n      -P\tuse the physical directory structure without following\n\t\tsymbolic links\n      -e\tif the -P option is supplied, and the current working\n\t\tdirectory cannot be determined successfully, exit with\n\t\ta non-zero status\n"
SSH = "usage: ssh [-46AaCfGgKkMNnqsTtVvXxYy] [-B bind_interface] [-b bind_address]\n           [-c cipher_spec] [-D [bind_address:]port] [-E log_file]\n           [-p port] [-o option] destination [command [argument ...]]\n"
FIND = "Usage: find [-H] [-L] [-P] [-Olevel] [-D debugopts] [path...] [expression]\n\nDefault path is the current directory; default expression is -print.\nExpression may consist of: operators, options, tests, and actions.\n\npositional options (always true): -daystart -follow -nowarn -regextype -warn\n\ntests (N can be +N or -N or N): -amin N -anewer FILE -atime N -cmin N\n      -name PATTERN -iname PATTERN -type [bcdpfls]\n"
SYSD = "systemctl [OPTIONS...] COMMAND ...\n\nQuery or send control commands to the system manager.\n\nOptions:\n  -h --help           Show this help\n     --version        Show package version\n  -t --type=TYPE      List units of a particular type\n"
NEXTLINE = "Options:\n  --bwlimit=RATE\n        limit socket I/O bandwidth\n  -n, --dry-run   perform a trial run\n"
GITU = "usage: git [-v | --version] [-h | --help] [-C <path>] [-c <name>=<value>]\n           [--exec-path[=<path>]] [--no-pager] <command> [<args>]\n"
TOP = "  -E, --scale-summary-mem =SCALE   set mem as: k,m,g,t,p,e for SCALE\n  -b, --batch-mode                 run in non-interactive batch mode\n  -c, --cmdline-toggle             reverse last remembered 'c' state\n"


def by_name(flags):
    return {f['names'][0]: f for f in flags}


class T(unittest.TestCase):
    def test_gnu(self):
        f = by_name(parse.parse_items(GNU))
        self.assertEqual(f['-A']['names'], ['-A', '--after-context'])
        self.assertEqual(f['-A']['arg'], 'NUM')
        self.assertEqual(f['--color']['arg'], '[WHEN]')
        self.assertIn('WHEN is', f['--color']['desc'])  # wrapped line joined
        self.assertIn('-d', f)
        self.assertIn('ACTION is', f['-d']['desc'])
        self.assertEqual(f['-NUM']['desc'], 'same as --context=NUM')

    def test_long_only_is_new_item_not_continuation(self):
        f = by_name(parse.parse_items(SORT))
        self.assertEqual(set(f), {'-b', '--sort', '-t'})
        self.assertIn('numeric -n', f['--sort']['desc'])

    def test_bash_tabs(self):
        f = by_name(parse.parse_items(BASH))
        self.assertEqual(set(f), {'-L', '-P', '-e'})
        self.assertIn('exit with a non-zero status', f['-e']['desc'])

    def test_ssh_usage_only(self):
        flags, src = parse.extract(SSH)
        names = {n for f in flags for n in f['names']}
        self.assertTrue({'-4', '-6', '-A', '-B', '-b', '-c', '-D', '-p', '-o'} <= names)
        self.assertEqual(src, 'usage')
        self.assertEqual(by_name(flags)['-B']['arg'], 'bind_interface')

    def test_find_bare_fallback(self):
        flags, src = parse.extract(FIND)
        names = {n for f in flags for n in f['names']}
        self.assertTrue({'-name', '-iname', '-amin', '-daystart', '-H'} <= names)
        self.assertEqual(src, 'bare')

    def test_systemd_no_comma(self):
        f = by_name(parse.parse_items(SYSD))
        self.assertEqual(f['-h']['names'], ['-h', '--help'])
        self.assertEqual(f['-t']['arg'], 'TYPE')

    def test_desc_on_next_line(self):
        f = by_name(parse.parse_items(NEXTLINE))
        self.assertEqual(f['--bwlimit']['desc'], 'limit socket I/O bandwidth')
        self.assertEqual(f['--bwlimit']['arg'], 'RATE')

    def test_git_usage_pairs(self):
        flags = parse.usage_flags(GITU)
        f = by_name(flags)
        self.assertEqual(f['-v']['names'], ['-v', '--version'])
        self.assertEqual(f['-C']['arg'], '<path>')
        self.assertIn('--no-pager', f)

    def test_space_equals_arg(self):
        f = by_name(parse.parse_items(TOP))
        self.assertEqual(f['-E']['arg'], 'SCALE')

    def test_summary_and_version(self):
        self.assertEqual(parse.summary(GNU), 'Search for PATTERNS in each FILE.')
        self.assertEqual(parse.version_line('grep (GNU grep) 3.11\nCopyright'), 'grep (GNU grep) 3.11')
        self.assertEqual(parse.summary(''), '')

    def test_prose_is_not_flags(self):
        self.assertEqual(parse.parse_items("  -x is a thing that people use a lot\n"), [])


if __name__ == '__main__':
    unittest.main(verbosity=1)
