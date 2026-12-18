#!/bin/bash
# Get the latest BlockLab from git and restart it:
#   bash ~/blocklab/deploy/update.sh
# Courses, worlds and students' copies live in ~/blocklab-courses and are not touched.
main() {
  set -e
  local APP
  APP="$(cd "$(dirname "$0")/.." && pwd)"
  cd "$APP"
  git config core.fileMode false          # the chmod below isn't a change to commit
  git pull --ff-only
  chmod +x deploy/*.sh
  [ -x .venv/bin/python ] && .venv/bin/python -m pip install -q -r requirements.txt
  bash deploy/blocklab.sh
}
main "$@"   # all in one function, so git replacing this script while it runs is safe
exit
