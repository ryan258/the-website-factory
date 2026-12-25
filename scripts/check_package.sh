#!/bin/sh
# End-to-end check of the folder ./wf package writes, on Cloudflare's local runtime.
# Covers the closed form, the switched-on form with stored and emailed messages, hidden files, headers,
# and a hand edit. Nothing is deployed.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT:-8798}
work=$(mktemp -d)
pid=''
killtree() { # killtree <signal> <pid>: npx starts wrangler, which starts workerd
  for child in $(pgrep -P "$2" 2>/dev/null); do killtree "$1" "$child"; done
  kill "-$1" "$2" 2>/dev/null || true
}
trap 'if [ -n "$pid" ]; then killtree TERM "$pid"; fi; rm -rf "$work"' EXIT INT TERM
fail() { echo "FAIL: $1"; tail -20 "$work/dev.log" 2>/dev/null; exit 1; }
base="http://127.0.0.1:$port"

python3 "$root/scripts/new_site.py" "$work/client" --name 'Drop In Co' --preset contractor >/dev/null
python3 "$root/scripts/package.py" "$work/client" "$work/site" --domain drop-in.example --draft >/dev/null
cd "$work/site"

# The copy npm ci checked against package-lock.json, else the same version fetched on the spot (as doctor.wrangler does).
wrangler() {
  if [ -x "$root/node_modules/.bin/wrangler" ]; then "$root/node_modules/.bin/wrangler" "$@"
  else npx --yes "wrangler@$(cat "$root/.wrangler-version")" "$@"; fi
}
serve() {
  curl -s -o /dev/null "$base/" && fail "port $port is already in use"
  WRANGLER_SEND_METRICS=false wrangler dev --port "$port" >"$work/dev.log" 2>&1 &
  pid=$!
  waited=0
  until curl -sf -o /dev/null "$base/contact/"; do
    waited=$((waited + 1)); [ "$waited" -gt 60 ] && fail 'wrangler did not start'
    sleep 1
  done
}
stop() {
  killtree TERM "$pid"
  waited=0
  while curl -s -o /dev/null "$base/"; do
    waited=$((waited + 1)); [ "$waited" -gt 20 ] && killtree KILL "$pid"; [ "$waited" -gt 30 ] && fail 'the server did not stop'
    sleep 1
  done
  wait "$pid" 2>/dev/null || true
  pid=''
}
expect() { # expect <status> <label> <path> [curl args...]
  expected=$1 label=$2 address=$3; shift 3
  code=$(curl -s -o "$work/body" -w '%{http_code}' "$@" "$base$address")
  [ "$code" = "$expected" ] || fail "$label: expected $expected, got $code"
}
MESSAGE='name=Test+Person&email=test%40example.com&project-type=Not+sure+yet&message=Hello+there'

serve
expect 200 'home page' /
expect 200 'styles' /css/main.css
expect 404 'unknown address' /nothing-here/
grep -q '<title>' "$work/body" || fail 'an unknown address does not show the 404 page'
expect 404 'hidden file' /.assetsignore
expect 404 'settings file' /wrangler.toml
expect 404 'other API address' /api/other
expect 405 'opening the form address' /api/contact
expect 503 'form before setup' /api/contact --data "$MESSAGE" -H 'Accept: application/json'
curl -s -D "$work/headers" -o /dev/null "$base/images/studio/paper-grain.webp"
grep -qi "^content-security-policy: default-src 'self'" "$work/headers" || fail 'the security headers are missing'
grep -qi '^cache-control: .*immutable' "$work/headers" && fail 'a swapped photo would stay hidden in browsers'
stop

# Switch on what SETUP.md says to switch on, except the domain, which needs the client's account.
sed -i.bak -e '/^#: routes/d' -e 's/^#: //' -e 's/INBOX@EXAMPLE.COM/owner@example.com/' \
  -e 's/^ENQUIRY_ENABLED = "false"/ENQUIRY_ENABLED = "true"/' wrangler.toml
sed -i.bak 's/<h1/<h1 data-edited="yes"/' site/index.html && rm site/index.html.bak
serve
expect 200 'edited page' /
grep -q 'data-edited="yes"' "$work/body" || fail 'an edit to a page does not show up'
expect 200 'message' /api/contact --data "$MESSAGE" -H 'Accept: application/json'
expect 303 'message without JavaScript' /api/contact --data "$MESSAGE"
expect 403 'message from another website' /api/contact --data "$MESSAGE" -H 'Origin: https://elsewhere.example'
grep -rq 'test@example.com' .wrangler/state || fail 'the message was not stored'
sleep 1
grep -q 'send_email binding called' "$work/dev.log" || fail 'the message was not emailed'
grep -q 'notification failed' "$work/dev.log" && fail 'the email was refused'
stop
echo 'Package checks passed: pages, 404, hidden files, headers, a hand edit, and the form closed, open, stored and emailed.'
