#!/usr/bin/env bash
# Queue commits must fail the job if they cannot be pushed. Never force a retry.
set -euo pipefail
git -c user.name=pipeline -c user.email=actions@github.com commit -m "$1"
git pull --rebase --autostash origin main
git push origin HEAD:main
