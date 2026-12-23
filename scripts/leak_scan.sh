#!/usr/bin/env bash
# Scan a tree for things that must not be published. Exit 1 on any hit.
#   scripts/leak_scan.sh [DIR]   (default: the repo root)
# Checks: private/LAN/tailnet IPs, token formats, email addresses, plus every value in .env and every
# line of .leak-patterns (all .env values except plain names: TZ, LLM_MODEL, DESKTOP_USER, DEFAULT_MODEL_PARAMS)
# and every line of .leak-patterns (both gitignored: your own hostnames, usernames, paths). Allow a line with "leak-scan:ok".
set -uo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"; dir="${1:-$root}"
pats="$(mktemp)"; trap 'rm -f "$pats"' EXIT
cat >> "$pats" <<'P'
(^|[^0-9.])192\.168\.[0-9]{1,3}\.[0-9]{1,3}
(^|[^0-9.])172\.(1[6-9]|2[0-9]|3[01])\.[0-9]{1,3}\.[0-9]{1,3}
(^|[^0-9.])100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.[0-9]{1,3}\.[0-9]{1,3}($|[^0-9.])
\.ts\.net
hf_[A-Za-z0-9]{20,}
sk-[A-Za-z0-9_-]{20,}
gh[pousr]_[A-Za-z0-9]{20,}
AKIA[0-9A-Z]{16}
-----BEGIN [A-Z ]*PRIVATE KEY
[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail|icloud|proton)\.[a-z]+
/home/[a-z][a-z0-9_-]+/
P
for f in "$root/.env" "$root/.env.private"; do
  [ -f "$f" ] && grep -E '^[A-Z_]+=' "$f" | grep -vE '^(TZ|LLM_MODEL|DESKTOP_USER|DEFAULT_MODEL_PARAMS|PRINTER_TZ)=' | cut -d= -f2- | sed -E 's/^"(.*)"$/\1/' | awk 'length($0)>=6' \
    | grep -vE '^(true|false|none|Etc/UTC|America/[A-Za-z_]+|0\.0\.0\.0|127\.0\.0\.1)$' \
    | grep -vE '^\{' | sed -E 's/[][\.^$*+?(){}|\\/]/\\&/g' >> "$pats"
done
[ -f "$root/.leak-patterns" ] && grep -vE '^\s*(#|$)' "$root/.leak-patterns" >> "$pats"
hits=$(grep -rInE -f "$pats" --exclude-dir=.git --exclude=.env --exclude=.env.private --exclude=.leak-patterns "$dir" 2>/dev/null | grep -v 'leak-scan:ok')
bin=$(grep -rlaE -f "$pats" --exclude-dir=.git --exclude=.env --exclude=.env.private --exclude=.leak-patterns "$dir" 2>/dev/null | while read -r f; do grep -Iq . "$f" || echo "$f"; done)
if [ -n "$hits$bin" ]; then
  [ -n "$hits" ] && echo "$hits" | cut -c1-200
  [ -n "$bin" ] && echo "binary files containing a pattern:" && echo "$bin"
  echo "LEAK SCAN: $(printf '%s\n%s\n' "$hits" "$bin" | grep -c .) hit(s)"; exit 1
fi
echo "leak scan clean: $dir"
