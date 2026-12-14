#!/usr/bin/env bash
# relayctl - Tailscale Peer Relay server-side helper (reference implementation)
#
# This script implements the server contract used by Relay Manager:
#   relayctl [status|on|off [--yes]|log [lines]]
#
# It only changes Tailscale relay parameters. Login state, ACL policies, node
# tags and firewall rules are deliberately left untouched, so enabling or
# disabling the relay never requires re-authorization.
#
# Configuration (environment variables, all optional):
#   RELAY_PORT            UDP port for relay traffic        (default 40000)
#   RELAY_STATIC_ENDPOINT Endpoint advertised to peers     (default: empty)
#                         Format: ip:port, comma-separated for multiple.
#                         Leave empty to let Tailscale auto-discover endpoints.
#   RELAY_LOG             Log file path                     (default /var/log/relayctl.log)
#   TAILSCALE_BIN         Override tailscale binary path    (default: auto-detect)

set -uo pipefail

PORT="${RELAY_PORT:-40000}"
STATIC_EP="${RELAY_STATIC_ENDPOINT:-}"
LOG="${RELAY_LOG:-/var/log/relayctl.log}"
TS="${TAILSCALE_BIN:-$(command -v tailscale || echo /usr/bin/tailscale)}"

need_root() {
  if [ "$(id -u)" -ne 0 ]; then
    echo "Please run with sudo: sudo relayctl $*" >&2
    exit 1
  fi
}

log() {
  printf '%s [%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S %Z')" "${SUDO_USER:-root}" "$*" >> "$LOG"
}

get_port() {
  "$TS" debug prefs 2>/dev/null | awk '/"RelayServerPort"/{gsub(/[",]/, "", $2); print $2; exit}'
}

get_sessions() {
  "$TS" debug peer-relay-sessions 2>/dev/null | awk -F': ' '/Sessions count:/{print $2; exit}'
}

metric() {
  "$TS" metrics print 2>/dev/null | awk -v key="$1" '$1 == key {print $2; exit}'
}

status() {
  local port sessions bytes pkts b1 b2 p1 p2 active enabled
  port=$(get_port)
  sessions=$(get_sessions)
  bytes=$(metric 'tailscaled_peer_relay_forwarded_bytes_total{transport_in="udp4",transport_out="udp4"}')
  pkts=$(metric 'tailscaled_peer_relay_forwarded_packets_total{transport_in="udp4",transport_out="udp4"}')
  active=$(systemctl is-active tailscaled 2>/dev/null)
  enabled=$(systemctl is-enabled tailscaled 2>/dev/null)

  echo "===== Peer Relay $(hostname) ====="
  if [ "$port" = "$PORT" ]; then
    echo "状态      : ON"
  else
    echo "状态      : OFF (relay port=${port:-none})"
  fi
  echo "端口      : UDP ${port:-未配置}"
  if [ "$port" = "$PORT" ]; then
    echo "静态端点  : ${STATIC_EP:-auto}"
  else
    echo "静态端点  : ${STATIC_EP:-auto}（关闭时不生效）"
  fi
  echo "tailscaled: active=$active / 开机自启=$enabled"
  echo "中继会话  : ${sessions:-0}"
  echo "累计转发  : ${bytes:-0} bytes / ${pkts:-0} packets"

  b1=$(metric 'tailscaled_peer_relay_forwarded_bytes_total{transport_in="udp4",transport_out="udp4"}'); p1=$(metric 'tailscaled_peer_relay_forwarded_packets_total{transport_in="udp4",transport_out="udp4"}')
  sleep 2
  b2=$(metric 'tailscaled_peer_relay_forwarded_bytes_total{transport_in="udp4",transport_out="udp4"}'); p2=$(metric 'tailscaled_peer_relay_forwarded_packets_total{transport_in="udp4",transport_out="udp4"}')
  echo "实时带宽  : $(( (b2 - b1) / 2 )) B/s / $(( (p2 - p1) / 2 )) pkt/s (2秒采样)"

  echo "CPU/内存  :"
  ps -o pid,pcpu,pmem,rss,etime,cmd -C tailscaled --no-headers 2>/dev/null || echo "  tailscaled 未运行"
  free -m | sed -n '1,2p'
}

on() {
  need_root on
  log "ENABLE requested"
  if [ -n "$STATIC_EP" ]; then
    "$TS" set --relay-server-port="$PORT" --relay-server-static-endpoints="$STATIC_EP"
  else
    "$TS" set --relay-server-port="$PORT" --relay-server-static-endpoints=""
  fi
  log "ENABLE done port=$PORT endpoint=${STATIC_EP:-auto}"
  echo "Peer Relay enabled (port=$PORT, endpoint=${STATIC_EP:-auto})."
}

off() {
  need_root off
  if [ "${1:-}" != "--yes" ]; then
    echo "WARNING: disabling peer relay may briefly interrupt remote desktop"
    echo "         connections (they fall back to DERP). Login, ACL, tags and"
    echo "         firewall rules are preserved; re-enabling needs no re-auth."
    read -r -p "Confirm disable? [y/N] " ans
    case "$ans" in
      y|Y) ;;
      *) log "DISABLE cancelled"; echo "Cancelled"; exit 0 ;;
    esac
  fi
  log "DISABLE requested"
  "$TS" set --relay-server-port="" --relay-server-static-endpoints=""
  log "DISABLE done"
  echo "Peer Relay disabled. tailscaled login, ACL, tags and firewall unchanged."
}

show_log() {
  local n="${1:-20}"
  echo "===== $LOG (last $n) ====="
  tail -n "$n" "$LOG" 2>/dev/null || echo "No log entries yet"
}

case "${1:-status}" in
  status) status ;;
  on) on ;;
  off) shift; off "$@" ;;
  log) shift; show_log "$@" ;;
  *)
    echo "Usage: relayctl [status|on|off [--yes]|log [lines]]" >&2
    exit 2
    ;;
esac
