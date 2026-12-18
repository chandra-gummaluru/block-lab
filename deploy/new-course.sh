#!/bin/bash
# Make a new course:
#   bash deploy/new-course.sh w27 csc258
# It asks for the course's name, the roster file and your owner account, then you restart BlockLab to load it.
set -e
TERM_ID="$1"; CODE="$2"
if [ -z "$TERM_ID" ] || [ -z "$CODE" ]; then echo "Usage: $0 <term, e.g. w27> <course, e.g. csc258>"; exit 1; fi
APP="$(cd "$(dirname "$0")/.." && pwd)"
cd "$APP"   # so "blocklab" means the Python package, not a folder of the same name

# The Python that has BlockLab's packages: $BLOCKLAB_PYTHON, an active virtualenv, the repo's own .venv, or ~/venvs/cenv.
PY="${BLOCKLAB_PYTHON:-}"
for p in "${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}" "$APP/.venv/bin/python" "$HOME/venvs/cenv/bin/python"; do
  [ -z "$PY" ] && [ -n "$p" ] && [ -x "$p" ] && PY="$p"
done
if [ -z "$PY" ]; then bash "$APP/deploy/blocklab.sh" >/dev/null || true; PY="$APP/.venv/bin/python"; fi

DIR="$HOME/blocklab-courses/$TERM_ID/$CODE"
URL="https://blocklab.changapp.net/$TERM_ID/$CODE"
if [ -f "$DIR/course.json" ]; then echo "$DIR already has a course."; exit 1; fi
mkdir -p "$(dirname "$DIR")"; chmod 700 "$HOME/blocklab-courses"

case "$TERM_ID" in
  w*) SEASON=Winter ;; s*) SEASON=Summer ;; f*) SEASON=Fall ;; *) SEASON= ;;
esac
YEAR=20${TERM_ID:1:2}
NAME="$(echo "$CODE" | tr a-z A-Z)${SEASON:+ $SEASON $YEAR}"

echo "Course address: $URL"
BLOCKLAB_DEFAULT_NAME="$NAME" BLOCKLAB_DEFAULT_URL="$URL" "$PY" -m blocklab --course "$DIR" --setup
echo
if [ -x "$HOME/changapp.sh" ] && grep -q 'start_app blocklab' "$HOME/changapp.sh"; then
  echo "Restart BlockLab to load the new course:  ~/changapp.sh"
else
  bash "$APP/deploy/blocklab.sh"
fi
