#!/bin/bash
# Start (or restart) BlockLab on teach.cs in a tmux session, the same way changapp.sh runs beamer and lectern.
# One server runs every course in ~/blocklab-courses, each at its own path:
#   ~/blocklab-courses/w27/csc258   ->   https://blocklab.changapp.net/w27/csc258
# To add a course:  ~/blocklab/deploy/new-course.sh w27 csc258   (it restarts the server for you)
SESSION=blocklab
PORT=5004
COURSES="$HOME/blocklab-courses"

APP="$(cd "$(dirname "$0")/.." && pwd)"
PY="$APP/.venv/bin/python"
cd "$APP"   # so "blocklab" means the Python package, not the folder it lives in

if [ ! -x "$PY" ]; then
  echo "Making BlockLab's Python environment in $APP/.venv ..."
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "ERROR: BlockLab needs Python 3.10 or newer (python3 is $(python3 -V))."; exit 1; }
  python3 -m venv "$APP/.venv" && "$PY" -m pip install -q --upgrade pip && "$PY" -m pip install -q -r "$APP/requirements.txt" || exit 1
fi
mkdir -p "$COURSES"

tmux kill-session -t "$SESSION" 2>/dev/null && echo "Killed old '$SESSION' session."
echo "Starting $SESSION..."
tmux new-session -d -s "$SESSION" \
  "cd '$APP' && '$PY' -u -m blocklab --courses '$COURSES' --port $PORT --bind 127.0.0.1 2>&1 | tee -a '$COURSES/server.log'"
for i in $(seq 1 30); do
  if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then
    echo "OK: $SESSION is responding on port $PORT."
    "$PY" -c "import sys; from blocklab.__main__ import find_courses
for p, f in find_courses(sys.argv[1]): print(f'    https://blocklab.changapp.net{p}')" "$COURSES"
    exit 0
  fi
  sleep 0.5
done
echo "ERROR: $SESSION did not respond on port $PORT. See: tmux attach -t $SESSION"
exit 1
