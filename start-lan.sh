#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if (( $# > 1 )); then
    printf 'Usage: %s [laptop-IPv4-address]\n' "$0" >&2
    exit 2
fi

lan_ip=${1:-}
if [[ -z "$lan_ip" ]]; then
    device=""
    if command -v nmcli >/dev/null; then
        device=$(nmcli -t -f DEVICE,TYPE,STATE device status 2>/dev/null |
            awk -F: '$2 == "wifi" && $3 == "connected" && !device { device = $1 } END { print device }' || true)
    fi
    if [[ -z "$device" ]]; then
        device=$(ip -4 route show default |
            awk '!device { for (i = 1; i < NF; i++) if ($i == "dev") device = $(i + 1) } END { print device }')
    fi
    if [[ -n "$device" ]]; then
        lan_ip=$(ip -4 -o address show dev "$device" scope global | awk 'NR == 1 { sub(/\/.*/, "", $4); print $4 }')
    fi
fi

if [[ -z "$lan_ip" ]] || ! ip -4 -o address show scope global |
    awk -v address="$lan_ip" '{ sub(/\/.*/, "", $4); if ($4 == address) found = 1 } END { exit !found }'; then
    printf 'Connect the laptop to Wi-Fi, or pass its local IPv4 address to %s.\n' "$0" >&2
    exit 1
fi

RELAY_LAN_IP="$lan_ip" docker compose -f compose.yaml -f compose.lan.yaml up --build --detach --wait

printf '\nScan the QR code at http://127.0.0.1:6969/connect\n'
printf 'Phone address: http://%s:6969/\n' "$lan_ip"
