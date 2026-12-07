#!/usr/bin/env bash
# Claude Code often marks a channel's MCP server "failed" at session start without starting it, while
# `/mcp reconnect` brings it up at once (measured in AgenticEnglish on 2.1.304). Every minute: for each channel the
# session has — the Telegram plugin and the terminal's chat channel — whose server process is missing, reconnect it.
set -euo pipefail
CHANNELS=${CHANNELS:-}
DEV_CHANNELS=${AGENT_DEV_CHANNELS-server:tc-chat}
[ -n "$CHANNELS$DEV_CHANNELS" ] || exit 0
tmux has-session -t agent 2>/dev/null || exit 0
# Not before the subscription login: typing into the onboarding would land in its code prompt.
[ -s "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.credentials.json" ] || exit 0

created=$(tmux display-message -p -t agent '#{session_created}')
[ $(( $(date +%s) - created )) -ge 30 ] || exit 0

reconnect() {
  echo "[watchdog $(date '+%F %T')] channel $1 is down, reconnecting"
  tmux send-keys -t agent -l "/mcp reconnect $1"
  tmux send-keys -t agent Enter
}

# plugin:telegram@claude-plugins-official → MCP server plugin:telegram:telegram, process "bun server.ts"
if [ -n "$CHANNELS" ] && ! pgrep -u "$(id -u)" -f "bun server.ts" >/dev/null; then
  name=$(echo "$CHANNELS" | sed -E 's/^plugin:([^@]+)@.*/\1/')
  reconnect "plugin:$name:$name"
fi
# server:tc-chat → MCP server tc-chat, process "node /opt/agent/channel/server.mjs"
if [ "$DEV_CHANNELS" = "server:tc-chat" ] && ! pgrep -u "$(id -u)" -f "channel/server.mjs" >/dev/null; then
  reconnect tc-chat
fi
