#!/bin/sh
# End-to-end check of the contact Pages Function against a local KV binding.
# Builds a form-enabled site into a temporary directory, serves it with wrangler,
# and exercises the accepted, rejected, and unconfigured paths. Nothing is deployed.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
port=${PORT:-8788}
work=$(mktemp -d)
pid=''
# npx starts wrangler, which starts workerd: signal the whole tree, or the old server keeps
# the port and answers for the next configuration under test.
killtree() { # killtree <signal> <pid>
  for child in $(pgrep -P "$2" 2>/dev/null); do killtree "$1" "$child"; done
  kill "-$1" "$2" 2>/dev/null || true
}
trap 'if [ -n "$pid" ]; then killtree TERM "$pid"; fi; rm -rf "$work"' EXIT INT TERM
fail() { echo "FAIL: $1"; tail -20 "$work/dev.log" 2>/dev/null; exit 1; }

# Cloudflare's published test keys: this site key and the 1x secret always pass, the 2x secret always fails.
HUGO_PARAMS_FORMENABLED=true HUGO_PARAMS_TURNSTILESITEKEY=1x00000000000000000000AA python3 "$root/scripts/build.py" --destination "$work/site" >/dev/null
grep -q 'action=/api/contact' "$work/site/contact/index.html" || fail 'enabled form does not post to /api/contact'
cp -R "$root/functions" "$work/functions"
cd "$work"

# The copy npm ci checked against package-lock.json, else the same version fetched on the spot (as doctor.wrangler does).
wrangler() {
  if [ -x "$root/node_modules/.bin/wrangler" ]; then "$root/node_modules/.bin/wrangler" "$@"
  else npx --yes "wrangler@$(cat "$root/.wrangler-version")" "$@"; fi
}
serve() { # serve <extra wrangler args...>
  # A server still listening here would answer for this one and hide its configuration.
  curl -s -o /dev/null "http://127.0.0.1:$port/" && fail "port $port is already in use"
  wrangler pages dev site --port "$port" --compatibility-date 2026-01-01 "$@" >"$work/dev.log" 2>&1 &
  pid=$!
  waited=0
  until curl -sf -o /dev/null "http://127.0.0.1:$port/contact/"; do
    waited=$((waited + 1)); [ "$waited" -gt 60 ] && fail 'wrangler did not start'
    sleep 1
  done
}
stop() {
  killtree TERM "$pid"
  waited=0
  while curl -s -o /dev/null "http://127.0.0.1:$port/"; do
    waited=$((waited + 1))
    if [ "$waited" -gt 20 ]; then killtree KILL "$pid"; fi
    [ "$waited" -gt 30 ] && fail "server on port $port did not stop"
    sleep 1
  done
  wait "$pid" 2>/dev/null || true
  pid=''
}

VALID='name=Test+Person&email=test%40example.com&project-type=Not+sure+yet&budget=Under+10k&message=Hello+there'
# The endpoint allows 5 counted posts per IP per 10 minutes. Each post gets its own client
# address so adding a check never trips that limit by accident; the burst check below
# reuses one address on purpose by setting fixed_ip.
client=0 fixed_ip=''
post() { # post <expected status> <label> <body> [extra curl args...]
  expected=$1 label=$2 body=$3; shift 3
  client=$((client + 1))
  code=$(curl -s -o "$work/body" -w '%{http_code}' -X POST "http://127.0.0.1:$port/api/contact" \
    -H 'Content-Type: application/x-www-form-urlencoded' -H "CF-Connecting-IP: ${fixed_ip:-198.51.100.$client}" --data "$body" "$@")
  [ "$code" = "$expected" ] || fail "$label: expected $expected, got $code ($(cat "$work/body"))"
}

# These runs have no notifier, so STORE_ONLY states outright that storing alone is intended.
intake() { curl -s -D - -o /dev/null "http://127.0.0.1:$port/api/contact" | tr -d '\r' | grep -i '^x-intake:' | cut -d' ' -f2; }
serve --kv ENQUIRY --binding ENQUIRY_ENABLED=true --binding STORE_ONLY=true
[ "$(intake)" = open ] || fail 'a GET did not report intake as open'
post 200 'valid enquiry'      "$VALID" -H 'Accept: application/json'
grep -q '"ok":true' "$work/body" || fail 'valid enquiry did not return {"ok":true}'
post 303 'no-JavaScript post' "$VALID"
post 200 'trap field'         "$VALID&leave-empty=spam" -H 'Accept: application/json'
post 400 'missing message'    'name=Test&email=test%40example.com&project-type=A&budget=B&message=' -H 'Accept: application/json'
post 400 'invalid email'      "$(echo "$VALID" | sed 's/test%40example.com/not-an-address/')" -H 'Accept: application/json'
post 400 'overlong name'      "name=$(printf 'x%.0s' $(seq 121))&email=test%40example.com&project-type=A&budget=B&message=Hi" -H 'Accept: application/json'
stored=$(grep -rl 'test@example.com' .wrangler/state 2>/dev/null | wc -l)
[ "$stored" -gt 0 ] || fail 'accepted enquiry was not written to KV'
grep -rq 'spam' .wrangler/state 2>/dev/null && fail 'trap-field submission was stored'
fixed_ip=203.0.113.9
for attempt in 1 2 3 4 5; do
  post 200 "burst $attempt" "$VALID" -H 'Accept: application/json'
done
post 429 'burst over the limit' "$VALID" -H 'Accept: application/json'
fixed_ip=''
stop

# With a Turnstile secret, only a verified token gets through (this asks Cloudflare, so it needs a network).
TOKEN='cf-turnstile-response=XXXX.DUMMY.TOKEN.XXXX'
serve --kv ENQUIRY --binding ENQUIRY_ENABLED=true --binding STORE_ONLY=true --binding TURNSTILE_SECRET=1x0000000000000000000000000000000AA
post 200 'verified spam check' "$VALID&$TOKEN" -H 'Accept: application/json'
post 403 'missing spam check'  "$VALID" -H 'Accept: application/json'
grep -q 'SPAM_CHECK_FAILED' "$work/body" || fail 'a missing spam check did not say so'
# Two policies on one page would both apply and block the check, so exactly one must be sent.
policy() { curl -s -D - -o /dev/null "http://127.0.0.1:$port$1" | grep -i '^content-security-policy:'; }
[ "$(policy /contact/ | grep -o "default-src" | wc -l)" -eq 1 ] || fail 'the contact page must send exactly one CSP'
policy /contact/ | grep -q 'frame-src https://challenges.cloudflare.com' || fail 'the contact page CSP blocks the spam check'
policy / | grep -q 'challenges.cloudflare.com' && fail 'only the contact page may load the spam check'
stop
serve --kv ENQUIRY --binding ENQUIRY_ENABLED=true --binding STORE_ONLY=true --binding TURNSTILE_SECRET=2x0000000000000000000000000000000AA
post 403 'refused spam check' "$VALID&$TOKEN" -H 'Accept: application/json'
stop

serve # No bindings: the endpoint must refuse rather than silently accept.
post 503 'unconfigured endpoint' "$VALID" -H 'Accept: application/json'
stop

# A store alone must not open intake: that is what keeps an inherited binding harmless.
serve --kv ENQUIRY
post 503 'storage without explicit intake' "$VALID" -H 'Accept: application/json'
stop

# Enabled with a store but nobody to tell: refused, and a GET says so (scripts/smoke.py reads it).
serve --kv ENQUIRY --binding ENQUIRY_ENABLED=true
[ "$(intake)" = closed ] || fail 'a GET did not report intake as closed'
post 503 'storage with nobody told' "$VALID" -H 'Accept: application/json'
stop

echo "Contact endpoint checks passed: accepted, stored, redirected, rejected, rate-limited, spam-checked, unconfigured, and not-enabled paths."
echo "Failure paths (storage and notification errors) are covered by scripts/test_contact_endpoint.mjs."
