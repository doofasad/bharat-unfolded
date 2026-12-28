#!/usr/bin/env bash
# Queue commits must fail the job if they cannot be pushed. Never force a retry.
set -euo pipefail
# One identity for every commit this script makes. The amend below used to run bare, and on a fresh
# runner with no identity configured it died with "Committer identity unknown" AFTER the commit had
# been made: on 14 Dec 2026 that lost the push of a decided block, so the queue said proposed while
# the log said blocked. Fall back only when the caller has set nothing, so a workflow that names its
# own committer keeps it.
if ! git config user.email >/dev/null 2>&1; then
  export GIT_AUTHOR_NAME=doofasad GIT_AUTHOR_EMAIL=doofasad@users.noreply.github.com
  export GIT_COMMITTER_NAME=doofasad GIT_COMMITTER_EMAIL=doofasad@users.noreply.github.com
fi
git -c user.name=doofasad -c user.email=doofasad@users.noreply.github.com commit -m "$1"
# A race here used to cost the commit: the rebase conflicted, set -e killed the job, and a block
# that had already been decided never reached main. One retry, and the second failure still fails.
if ! git pull --rebase --autostash origin main; then
  git rebase --abort 2>/dev/null || true
  git pull --rebase --autostash origin main
fi
# The dashboard is generated from the queue as it stands AFTER the rebase. Generating it before the
# pull could push a status.json built from the pre-rebase queue, and the owner reads that page.
if [ -f tools/dashboard_status.py ]; then
  python3 tools/dashboard_status.py
  if ! git diff --quiet -- dashboard/public/status.json; then
    git add dashboard/public/status.json
    git -c user.name=doofasad -c user.email=doofasad@users.noreply.github.com commit --amend --no-edit
  fi
fi
git push origin HEAD:main || { sleep 3; git pull --rebase --autostash origin main && git push origin HEAD:main; }
