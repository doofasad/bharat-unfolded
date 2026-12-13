#!/usr/bin/env bash
# Queue commits must fail the job if they cannot be pushed. Never force a retry.
set -euo pipefail
if ! git diff --cached --quiet -- content/queue.json && [ -f tools/dashboard_status.py ]; then
  python3 tools/dashboard_status.py
  git add dashboard/public/status.json
fi
git -c user.name=doofasad -c user.email=dafasad1@gmail.com commit -m "$1"
# A race here used to cost the commit: the rebase conflicted, set -e killed the job, and a block
# that had already been decided never reached main. One retry, and the second failure still fails.
if ! git pull --rebase --autostash origin main; then
  git rebase --abort 2>/dev/null || true
  git pull --rebase --autostash origin main
fi
git push origin HEAD:main || { sleep 3; git pull --rebase --autostash origin main && git push origin HEAD:main; }
