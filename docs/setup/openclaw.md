# OpenClaw setup notes

This project uses OpenClaw as the agent/gateway layer for running and coordinating the `openclaw-and-tape` experiments.

## Installed version

```bash
openclaw --version
# OpenClaw 2026.6.9 (c645ec4)
```

Installed via npm:

```bash
npm install -g openclaw@latest
```

Because the npm global prefix is `~/.npm-global`, the executable is symlinked into `~/.local/bin/openclaw`, which is already on `PATH`.

## Runtime requirements observed

- Node: `v24.11.1`
- npm: `11.6.4`
- Claude Code CLI: `2.1.185`
- OpenClaw requires Node `>=22.19.0`; Node 24 is recommended by upstream.

## Gateway / daemon

OpenClaw is installed as a macOS LaunchAgent:

```text
~/Library/LaunchAgents/ai.openclaw.gateway.plist
```

Gateway defaults:

```text
bind: loopback
port: 18789
auth: token
workspace: ~/Documents/repo/openclaw-and-tape
```

Status check:

```bash
openclaw gateway status
openclaw health
```

Expected important lines:

```text
Runtime: running
Connectivity probe: ok
Capability: write-capable
```

## Claude Code subscription auth

OpenClaw was configured to use the local Claude Code CLI / Anthropic CLI runtime rather than an Anthropic API key.

Relevant setup path:

```bash
openclaw onboard \
  --non-interactive \
  --accept-risk \
  --mode local \
  --workspace "$HOME/Documents/repo/openclaw-and-tape" \
  --auth-choice anthropic-cli \
  --install-daemon \
  --gateway-bind loopback \
  --gateway-auth token \
  --skip-channels \
  --skip-search \
  --skip-ui \
  --skip-skills
```

Notes:

- `--auth-choice claude-cli` is deprecated in this OpenClaw version; use `anthropic-cli`.
- Claude Code was already logged in via `claude.ai` subscription auth.
- OpenClaw's non-interactive setup reads Claude CLI credentials from `~/.claude/.credentials.json`; on macOS Claude Code may keep them in Keychain instead.
- For this host, the Claude Code Keychain credential was copied into `~/.claude/.credentials.json` with mode `0600`, then registered as the OpenClaw profile `anthropic:claude-cli`.
- Do **not** commit `~/.claude/.credentials.json`, `~/.openclaw/openclaw.json`, or `~/.openclaw/agents/main/agent/openclaw-agent.sqlite`.

Auth status check:

```bash
claude auth status
openclaw models auth list
openclaw models status
```

Expected important line:

```text
Runtime auth
- anthropic via claude-cli ... status=usable
```

The access token can show as expiring soon. The profile includes refresh material, so if auth fails later, run:

```bash
claude auth status
claude auth login            # only if Claude Code is logged out
openclaw models auth list
openclaw models status
```

If OpenClaw loses the profile while Claude Code remains logged in, re-run the local profile sync procedure rather than pasting secrets into the repo.

## Model default

The default model was changed from Opus to Sonnet for speed/cost:

```bash
openclaw models set anthropic/claude-sonnet-4-6
```

## Smoke test

Run:

```bash
openclaw agent \
  --agent main \
  --session-key setup-smoke \
  --message "Reply with exactly: OPENCLAW_OK" \
  --thinking low \
  --timeout 120
```

Expected output:

```text
OPENCLAW_OK
```

## Project experiment commands

Python remains managed by `uv`:

```bash
uv sync --frozen
uv run pytest -q
uv run openclaw-and-tape run-one --seed 0 --mu-p 0.055 --steps 300 --noise-off-at 220 --capacity 500
uv run openclaw-and-tape sweep --seeds 3 --steps 250 --noise-off-at 180 --capacity 500
```

A useful OpenClaw session key for this project is:

```text
openclaw-and-tape
```

Example:

```bash
openclaw agent \
  --agent main \
  --session-key openclaw-and-tape \
  --message "Inspect the project and propose the next machine/tape experiment." \
  --thinking low
```
