#!/bin/bash
# Add the one Cloudflare tunnel rule BlockLab needs (blocklab.changapp.net -> localhost:5004). Safe to run twice.
#   ~/blocklab/deploy/tunnel-rule.sh [path/to/cloudflared/config.yml]
HOST=blocklab.changapp.net
SERVICE=http://localhost:5004

CFG="$1"
if [ -z "$CFG" ]; then
  for f in "$HOME/.cloudflared/config.yml" "$HOME/.cloudflared/config.yaml"; do [ -f "$f" ] && CFG="$f" && break; done
fi
if [ -z "$CFG" ] || [ ! -f "$CFG" ]; then
  echo "No cloudflared config file found (looked in ~/.cloudflared)."
  echo "If your tunnel's config file is somewhere else, run:  $0 /path/to/config.yml"
  echo "If the tunnel is managed in the Cloudflare dashboard instead, add a public hostname there:"
  echo "    $HOST  ->  HTTP  localhost:5004"
  exit 1
fi
echo "Tunnel config: $CFG"

if grep -q "hostname:[[:space:]]*$HOST" "$CFG"; then
  echo "OK: $HOST is already in it."
else
  cp "$CFG" "$CFG.bak-$(date +%Y%m%d-%H%M%S)"
  python3 - "$CFG" "$HOST" "$SERVICE" <<'EOF' || exit 1
import re, sys
path, host, service = sys.argv[1:]
lines = open(path).read().split('\n')
# The catch-all rule is the last "- service: ..." with no hostname; new rules go just above it.
idx = next((i for i in range(len(lines) - 1, -1, -1) if re.match(r'^\s*-\s*service:', lines[i])), None)
if idx is None:
    sys.exit('Could not find the catch-all rule ("- service: http_status:404") in the ingress list; nothing changed.')
indent = re.match(r'^(\s*)-', lines[idx]).group(1)
lines[idx:idx] = [f'{indent}- hostname: {host}', f'{indent}  service: {service}']
open(path, 'w').write('\n'.join(lines))
print(f'Added {host} -> {service} (a backup of the old file is next to it).')
EOF
fi

TUNNEL=$(grep -E '^\s*tunnel:' "$CFG" | head -1 | awk '{print $2}')
if [ -n "$TUNNEL" ] && command -v cloudflared >/dev/null; then
  cloudflared tunnel route dns "$TUNNEL" "$HOST" 2>&1 | tail -2
fi
echo
echo "Now restart the tunnel so it reads the new rule (rerunning ./changapp.sh does that)."
