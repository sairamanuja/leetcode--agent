#!/usr/bin/env bash
set -euo pipefail

PROFILE_DIR="${HOME}/.config/google-chrome-automation"

google-chrome \
  --remote-debugging-port=9222 \
  --user-data-dir="${PROFILE_DIR}" \
  --profile-directory=Default \
  --start-maximized
