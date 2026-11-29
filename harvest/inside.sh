#!/bin/sh
# Runs INSIDE one docker image:  sh /w/harvest/inside.sh NAME
NAME="$1"
cd /w || exit 1
export LC_ALL=C DEBIAN_FRONTEND=noninteractive TERM=dumb
OUT=harvest/out
mkdir -p "$OUT"
LOG="$OUT/$NAME.install.log"
: > "$LOG"; : > "$OUT/$NAME.pkgfail"
if command -v apt-get >/dev/null 2>&1; then PM=apt
elif command -v dnf >/dev/null 2>&1; then PM=dnf
elif command -v pacman >/dev/null 2>&1; then PM=pacman
else PM=none; fi
echo "== $NAME uses $PM"
PK=$(grep "^$PM:" harvest/packages.txt | cut -d: -f2)

case "$PM" in
apt)
  apt-get update -qq >>"$LOG" 2>&1
  apt-get install -y -qq python3 >>"$LOG" 2>&1
  L=""
  for p in $PK; do
    if apt-cache show "$p" >/dev/null 2>&1; then L="$L $p"; else echo "$p" >> "$OUT/$NAME.pkgfail"; fi
  done
  apt-get install -y -qq --no-install-recommends $L >>"$LOG" 2>&1 || {
    echo "bulk install failed, one by one"
    for p in $L; do apt-get install -y -qq --no-install-recommends "$p" >>"$LOG" 2>&1 || echo "$p" >> "$OUT/$NAME.pkgfail"; done; } ;;
dnf)
  dnf install -y -q python3 >>"$LOG" 2>&1
  dnf install -y -q --skip-unavailable $PK >>"$LOG" 2>&1 \
   || dnf install -y -q --setopt=strict=0 $PK >>"$LOG" 2>&1 \
   || { echo "bulk install failed, one by one"
        for p in $PK; do dnf install -y -q "$p" >>"$LOG" 2>&1 || echo "$p" >> "$OUT/$NAME.pkgfail"; done; } ;;
pacman)
  pacman -Syu --noconfirm >>"$LOG" 2>&1
  pacman -S --noconfirm --needed python >>"$LOG" 2>&1
  L=""
  for p in $PK; do
    if pacman -Si "$p" >/dev/null 2>&1; then L="$L $p"; else echo "$p" >> "$OUT/$NAME.pkgfail"; fi
  done
  pacman -S --noconfirm --needed $L >>"$LOG" 2>&1 || {
    echo "bulk install failed, one by one"
    for p in $L; do pacman -S --noconfirm --needed "$p" >>"$LOG" 2>&1 || echo "$p" >> "$OUT/$NAME.pkgfail"; done; } ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 missing after install, last log lines:"; tail -n 15 "$LOG"; exit 1
fi
python3 harvest/scan.py "$NAME"
