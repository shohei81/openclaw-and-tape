#!/usr/bin/env bash
set -euo pipefail

openclaw --version
openclaw gateway status
openclaw models status
openclaw agent \
  --agent main \
  --session-key setup-smoke \
  --message "Reply with exactly: OPENCLAW_OK" \
  --thinking low \
  --timeout 120
