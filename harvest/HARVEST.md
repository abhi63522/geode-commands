# Harvest report

generated: 2026-11-30 11:33 UTC

| distro | os | commands found | flags | subcommand rows | packages failed |
|---|---|---|---|---|---|
| ubuntu2204 | Ubuntu 22.04.5 LTS | 265/267 | 4694 | 79 | - |
| ubuntu2404 | Ubuntu 24.04.5 LTS | 265/267 | 4840 | 105 | - |
| debian | Debian GNU/Linux 13 (trixie) | 264/267 | 5202 | 107 | - |
| fedora | Fedora Linux 45 (Container Image) | 265/267 | 5220 | 159 | - |
| arch | Arch Linux | 264/267 | 5156 | 97 | - |

commands: 267 total, 262 found on every distro, 267 found somewhere
**5618 flags** (5213 with a description = 92%), **173 subcommands**

## Not found on any distro
-

## Missing on some distros
hostname (not on arch); apt (not on fedora,arch); dnf (not on ubuntu2204,ubuntu2404,debian,arch); pacman (not on ubuntu2204,ubuntu2404,debian,fedora); last (not on debian)

## Few flags parsed, but the help text has many option lines (parser may be wrong)
-

## Few flags parsed, probably really small commands
sleep, groups, nohup, nslookup, dd, openssl, expr, alias, source, umask, bg, fg, printf, users, logname, tsort, link, unlink, zless, eval, pushd, popd, getopts, let

## Under 30% of flags have a description (17 commands; first 8 shown with sample lines)
find, ssh, scp, git, tmux, ip, host, at, lsattr, chattr, ssh-keygen, ssh-copy-id, sftp, pacman, git stash, git remote, git config

`find`:
```
      -daystart -follow -nowarn -regextype -warn
      -depth -files0-from FILE -maxdepth LEVELS -mindepth LEVELS
      -mount -noleaf -xautofs -xdev -ignore_readdir_race -noignore_readdir_race
      -amin N -anewer FILE -atime N -cmin N -cnewer FILE -context CONTEXT
      -ctime N -empty -false -fstype TYPE -gid N -group NAME -ilname PATTERN
```

`ssh`:
```
```

`scp`:
```
```

`git`:
```
```

`tmux`:
```
```

`ip`:
```
                    -h[uman-readable] | -iec | -j[son] | -p[retty] |
                    -f[amily] { inet | inet6 | mpls | bridge | link } |
                    -4 | -6 | -M | -B | -0 |
                    -l[oops] { maximum-addr-flush-attempts } | -echo | -br[ief] |
                    -o[neline] | -t[imestamp] | -ts[hort] | -b[atch] [filename] |
```

`host`:
```
       -a is equivalent to -v -t ANY
       -A is like -a but omits RRSIG, NSEC, NSEC3
       -c specifies query class for non-IN data
       -C compares SOA records on authoritative nameservers
       -d is equivalent to -v
```

`at`:
```
```

flag sources: bare=31, items=223, none=7, usage=6
(items = real option rows with text, usage = names only from the usage line, bare = names only)
