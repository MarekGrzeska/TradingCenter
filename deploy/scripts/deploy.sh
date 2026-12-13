#!/bin/sh
# The one command the deploy key may run (`command="..."` in authorized_keys). The client says what it wants in
# SSH_ORIGINAL_COMMAND — one of the verbs below, with arguments that are checked here and never handed to a shell — and
# sends files on stdin. Nothing else is reachable with that key, whatever it asks for.
#
#   env                  .env on stdin: every name in env.required present and non-empty, or nothing is written
#   sync                 a tar of the compose file, Caddyfile, edge-site.caddy, bootstrap script and env.required on stdin
#   www <terminal|pocket> a tar of a built front end on stdin, swapped in whole
#   login <user>         a registry token on stdin, for the pull of this release; logout removes it again
#   release <sha>        register the names at the shared edge, pull this commit's images and start them; on failure
#                        put the previous ones back and exit 1
#   rollback             put the previous images back
#   status               which images run, and whether they are healthy
set -eu
umask 027

APP_DIR="${APP_DIR:-/opt/tradingcenter}"
cd "$APP_DIR"

# Not `tradingcenter`, which is the name of the developer machine's `compose.yaml`: `--remove-orphans` below would take its database for one.
PROJECT="${COMPOSE_PROJECT:-tradingcenter-vps}"
COMPOSE="docker compose --project-name $PROJECT --env-file .env --env-file tags.env -f docker-compose.yml"
SERVICES="gateway trading-mcp workbench claude-agent"
LIVE_SERVICES="gateway-live trading-mcp-live"
# The live account runs only when the operator turned it on (live-account-trading); assemble_env.py writes the profile.
LIVE=""
if [ -f .env ] && grep -q "^COMPOSE_PROFILES='live'" .env; then
  LIVE=1
  COMPOSE="$COMPOSE --profile live"
  SERVICES="$SERVICES $LIVE_SERVICES"
fi
# How long a deploy waits for the new containers to be healthy. The workbench's first start migrates every database, and
# the candle archive's index can outlast a start-up — the compose file's own grace period is 1500 s.
HEALTH_WAIT_SECONDS="${HEALTH_WAIT_SECONDS:-1700}"
# The shared edge (VpsEdge) holds 80/443 for every project on this machine; this project registers its names with it.
EDGE_SITE="${EDGE_SITE:-/opt/edge/edge-site}"
EDGE_NETWORK=tradingcenter-edge

read -r verb arg extra <<EOF_CMD
${SSH_ORIGINAL_COMMAND:-${1:-}} ${2:-}
EOF_CMD
: "${verb:?no command given}"

die() { echo "deploy: $*" >&2; exit 1; }

# A commit id, a front-end name — nothing a shell or a path could make something of.
case "$arg" in
  *[!A-Za-z0-9._-]*) die "refused argument" ;;
esac

write_env() {
  new="$(mktemp .env.XXXXXX)"
  cat > "$new"
  missing=""
  for name in $(grep -v '^[[:space:]]*#' env.required | grep -v '^[[:space:]]*$'); do
    # An assignment with something after the equals sign; the value itself is never printed.
    if ! grep -Eq "^${name}=.+" "$new"; then
      missing="$missing $name"
    fi
  done
  if [ -n "$missing" ]; then
    rm -f "$new"
    die "refusing to deploy; missing from .env:$missing"
  fi
  chmod 600 "$new"
  mv "$new" .env
  echo "env: written"
}

sync_files() {
  tmp="$(mktemp -d)"
  tar -x -C "$tmp" -f -
  for f in docker-compose.yml Caddyfile edge-site.caddy env.required postgres/ensure-databases.sh; do
    [ -f "$tmp/$f" ] || { rm -rf "$tmp"; die "sync: $f is not in the archive"; }
  done
  cp "$tmp/docker-compose.yml" "$tmp/Caddyfile" "$tmp/edge-site.caddy" "$tmp/env.required" .
  cp "$tmp/postgres/ensure-databases.sh" postgres/ensure-databases.sh
  rm -rf "$tmp"
  echo "sync: done"
}

swap_www() {
  case "$arg" in terminal|pocket) ;; *) die "www: terminal or pocket" ;; esac
  incoming="www/.${arg}.incoming"
  rm -rf "$incoming"; mkdir -p "$incoming"
  tar -x -C "$incoming" -f -
  [ -f "$incoming/index.html" ] || { rm -rf "$incoming"; die "www: no index.html in the archive"; }
  rm -rf "www/.${arg}.old"
  [ -d "www/$arg" ] && mv "www/$arg" "www/.${arg}.old"
  mv "$incoming" "www/$arg"
  rm -rf "www/.${arg}.old"
  echo "www: $arg swapped"
}


wait_healthy() {
  deadline=$(( $(date +%s) + HEALTH_WAIT_SECONDS ))
  while :; do
    pending=""
    for svc in $SERVICES; do
      id="$($COMPOSE ps -q "$svc")"
      state="$( [ -n "$id" ] && docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$id" || echo missing)"
      case "$state" in
        "running healthy") ;;
        # A crash loop reads `restarting` between attempts; waiting out the deadline on it would only delay the rollback.
        "exited "*|"dead "*|"restarting "*|missing) echo "$svc: $state"; return 1 ;;
        *) pending="$pending $svc" ;;
      esac
    done
    [ -z "$pending" ] && return 0
    [ "$(date +%s)" -ge "$deadline" ] && { echo "still not healthy:$pending"; return 1; }
    sleep 5
  done
}

running_images() {
  for svc in $SERVICES; do
    id="$($COMPOSE ps -q "$svc")"
    [ -n "$id" ] && echo "$svc $(docker inspect -f '{{.Config.Image}}' "$id")"
  done
}

# The network the shared edge reaches tc-front on; internal, created once, never removed. Compose refuses to start a
# service on an external network that does not exist, and the edge refuses to join one with a route out.
ensure_edge_network() {
  docker network inspect "$EDGE_NETWORK" >/dev/null 2>&1 || docker network create --internal "$EDGE_NETWORK" >/dev/null
}

# A name from .env as assemble_env.py writes it (NAME='value'), and only if it can be nothing but a host name: it is
# written into a configuration another project's process reads.
host_from_env() {
  value="$(sed -n "s/^$1=//p" .env | tail -n 1 | sed "s/^'\(.*\)'\$/\1/")"
  case "$value" in "" | -* | .* | *[!A-Za-z0-9.-]*) echo "edge: $1 in .env is not a host name" >&2; return 1 ;; esac
  printf '%s' "$value"
}

# The edge validates the file with every other project's before anything live changes, and refuses it whole.
register_at_edge() {
  [ -x "$EDGE_SITE" ] || { echo "edge: $EDGE_SITE is missing; the shared edge (VpsEdge) is installed first" >&2; return 1; }
  api="$(host_from_env API_HOST)" && gateway="$(host_from_env GATEWAY_HOST)" \
    && terminal="$(host_from_env TERMINAL_HOST)" && pocket="$(host_from_env POCKET_HOST)" || return 1
  sed -e "s/@API_HOST@/$api/g" -e "s/@GATEWAY_HOST@/$gateway/g" -e "s/@TERMINAL_HOST@/$terminal/g" \
    -e "s/@POCKET_HOST@/$pocket/g" edge-site.caddy | "$EDGE_SITE" put tradingcenter "$EDGE_NETWORK"
}

release() {
  ensure_edge_network
  sha="${arg:?release <sha>}"
  [ -f tags.env ] && cp tags.env tags.env.prev || : > tags.env.prev
  printf 'GATEWAY_TAG=%s\nTRADING_MCP_TAG=%s\nWORKBENCH_TAG=%s\nCLAUDE_AGENT_TAG=%s\n' "$sha" "$sha" "$sha" "$sha" > tags.env
  # shellcheck disable=SC2086 # the list of service names, split on purpose
  $COMPOSE pull --quiet $SERVICES || { cp tags.env.prev tags.env; die "pull failed; nothing changed"; }
  register_at_edge || { cp tags.env.prev tags.env; die "the edge refused this project's names; nothing changed"; }
  $COMPOSE up -d --remove-orphans
  # A service of a profile that is off is not an orphan to Compose, so turning the live account off has to stop it here.
  # shellcheck disable=SC2086
  [ -n "$LIVE" ] || $COMPOSE --profile live rm -sf $LIVE_SERVICES >/dev/null 2>&1 || :
  # The Caddyfile is a bind mount that `sync` rewrote in place; Caddy reads it only when told. A refused config keeps the old.
  if $COMPOSE exec -T tc-front caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; then
    echo "tc-front: reloaded"
  else
    echo "tc-front: reload refused, the previous configuration stays"
  fi
  if wait_healthy; then
    echo "release: $sha is up"
    running_images
    return 0
  fi
  echo "release: $sha did not become healthy; putting the previous images back" >&2
  rollback_to_previous
  die "release $sha failed and was rolled back"
}

rollback_to_previous() {
  ensure_edge_network
  if [ -s tags.env.prev ]; then
    cp tags.env.prev tags.env
    $COMPOSE up -d --remove-orphans
    wait_healthy || echo "rollback: the previous images are not healthy either" >&2
  else
    echo "rollback: no previous release recorded; stopping the applications" >&2
    # shellcheck disable=SC2086
    $COMPOSE stop claude-agent workbench trading-mcp gateway ${LIVE:+$LIVE_SERVICES}
  fi
}

case "$verb" in
  login) [ -n "$arg" ] || die "login <user>"; docker login ghcr.io -u "$arg" --password-stdin >/dev/null && echo "login: ok" ;;
  logout) docker logout ghcr.io >/dev/null 2>&1 || true; echo "logout: done" ;;
  env) write_env ;;
  sync) sync_files ;;
  www) swap_www ;;
  release) release ;;
  rollback) rollback_to_previous ;;
  status) running_images; $COMPOSE ps ;;
  *) die "unknown command" ;;
esac
