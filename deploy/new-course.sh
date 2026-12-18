#!/bin/bash
# Make a new course and restart BlockLab so it appears:
#   ~/blocklab/deploy/new-course.sh w27 csc258
# It asks for the course's name, the roster file and your owner account.
set -e
TERM_ID="$1"; CODE="$2"
if [ -z "$TERM_ID" ] || [ -z "$CODE" ]; then echo "Usage: $0 <term, e.g. w27> <course, e.g. csc258>"; exit 1; fi
APP="$(cd "$(dirname "$0")/.." && pwd)"
PY="$APP/.venv/bin/python"
cd "$APP"   # so "blocklab" means the Python package, not the folder it lives in
[ -x "$PY" ] || bash "$APP/deploy/blocklab.sh" >/dev/null || true
DIR="$HOME/blocklab-courses/$TERM_ID/$CODE"
URL="https://blocklab.changapp.net/$TERM_ID/$CODE"
if [ -f "$DIR/course.json" ]; then echo "$DIR already has a course."; exit 1; fi
mkdir -p "$(dirname "$DIR")"

case "$TERM_ID" in
  w*) SEASON=Winter ;; s*) SEASON=Summer ;; f*) SEASON=Fall ;; *) SEASON= ;;
esac
YEAR=20${TERM_ID:1:2}
NAME="$(echo "$CODE" | tr a-z A-Z)${SEASON:+ $SEASON $YEAR}"

echo "Course address: $URL"
BLOCKLAB_DEFAULT_NAME="$NAME" BLOCKLAB_DEFAULT_URL="$URL" "$PY" -m blocklab --course "$DIR" --setup
echo
bash "$APP/deploy/blocklab.sh"
