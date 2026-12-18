#!/usr/bin/env bash
# BlockLab launcher for macOS and Linux:  ./run.sh   (./run.sh 1 plays alone, ./run.sh 2 hosts)
# It checks for Python, installs what BlockLab needs (once, into ~/.blocklab), and starts it.
set -e
cd "$(dirname "$0")"
echo; echo "  BlockLab"; echo "  ========"; echo

PY=""
for c in python3 python; do
  if command -v $c >/dev/null 2>&1 && $c -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY=$c; break; fi
done
if [[ -z "$PY" ]]; then
  echo "  BlockLab needs Python 3.10 or newer."
  if [[ "$(uname)" == "Darwin" ]]; then echo "  Install it from https://www.python.org/downloads/ (or: brew install python)."
  else echo "  Install it with your package manager (for example: sudo apt install python3 python3-venv)."; fi
  exit 1
fi

VENV="$HOME/.blocklab/venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  echo "  Setting up Python for BlockLab (the first time takes a minute)..."
  mkdir -p "$HOME/.blocklab"
  $PY -m venv "$VENV" || { echo "  Couldn't make a Python environment. On Debian/Ubuntu: sudo apt install python3-venv"; exit 1; }
fi
if [[ ! -f "$VENV/.installed" || requirements.txt -nt "$VENV/.installed" ]]; then
  echo "  Installing what BlockLab needs..."
  "$VENV/bin/python" -m pip install --quiet --upgrade pip
  "$VENV/bin/python" -m pip install --quiet -r requirements.txt
  touch "$VENV/.installed"; echo
fi

choice="$1"
if [[ -z "$choice" ]]; then
  echo "  1  Play alone"; echo "  2  Host a shared world (others on your network can join)"; echo "  3  Quit"; echo
  read -rp "  Choose 1, 2 or 3: " choice
fi
case "$choice" in
  1) exec "$VENV/bin/python" -m blocklab ;;
  2) read -rp "  Name of the shared world [classroom]: " world; exec "$VENV/bin/python" -m blocklab --host --world "${world:-classroom}" ;;
  *) exit 0 ;;
esac
