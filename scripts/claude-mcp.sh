#!/usr/bin/env bash
# Registers production's tool surfaces in the operator's Claude Code (`operator-mcp-access`), at user scope: available in
# every directory, and never in this repository's `.mcp.json`, where every session working on the code would get them.
#
#   scripts/claude-mcp.sh install <api-host> <tenant-id> <client-id>   # e.g. api.example.com
#   scripts/claude-mcp.sh remove
#
# The client id is `terraform output claude_code_entra_client_id`; sign in once first with
#   uv run --script scripts/mcp_token.py login --tenant <tenant-id> --client-id <client-id>
set -euo pipefail

# name:path on the API host:the API its tokens are for. YouTube, alerts, strategies and automations answer only where the server
# mounts them; trading-mcp alone checks tokens for the gateway's API.
SURFACES=(
  "tc-market:/market/mcp:workbench"
  "tc-polymarket:/polymarket/mcp:workbench"
  "tc-social:/social/mcp:workbench"
  "tc-telegram:/telegram/mcp:workbench"
  "tc-youtube:/youtube/mcp:workbench"
  "tc-alerts:/alerts/mcp:workbench"
  "tc-strategies:/strategies/mcp:workbench"
  "tc-automations:/automations/mcp:workbench"
  "tc-team-tools:/team-tools/mcp:workbench"
  "tc-chart-tools:/chart-tools/mcp:workbench"
  "tc-trading:/trading/mcp:gateway"
  # The live account (live-account-trading): real money. Its writes stay out of `permissions.allow` — let Claude Code ask
  # every time. Where the server runs no live account it shows as failed, which is that state and not a fault.
  "tc-trading-live:/trading-live/mcp:gateway"
)

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

remove() {
  for surface in "${SURFACES[@]}"; do
    claude mcp remove --scope user "${surface%%:*}" >/dev/null 2>&1 || true
  done
}

case "${1:-}" in
  install)
    [ $# -eq 4 ] || { echo "usage: $0 install <api-host> <tenant-id> <client-id>" >&2; exit 2; }
    host="$2" tenant="$3" client="$4"
    # Absolute, because Claude Code runs the helper from ~/.claude for a user-scope server, with whatever PATH it has.
    uv_bin="$(command -v uv)" || { echo "uv is not on PATH" >&2; exit 1; }
    script="$here/mcp_token.py"
    # Git Bash hands out /c/... paths, which a Windows shell running the helper cannot resolve.
    if command -v cygpath >/dev/null; then uv_bin="$(cygpath -m "$uv_bin")" script="$(cygpath -m "$script")"; fi
    helper="\\\"$uv_bin\\\" run --quiet --script \\\"$script\\\" headers --tenant $tenant --client-id $client"
    remove
    for surface in "${SURFACES[@]}"; do
      IFS=: read -r name path api <<<"$surface"
      claude mcp add-json --scope user "$name" \
        "{\"type\":\"http\",\"url\":\"https://$host$path\",\"headersHelper\":\"$helper --api $api\"}"
    done
    echo "registered ${#SURFACES[@]} servers; \`claude mcp list\` asks each of them now" >&2
    ;;
  remove)
    remove
    ;;
  *)
    echo "usage: $0 install <api-host> <tenant-id> <client-id> | remove" >&2
    exit 2
    ;;
esac
