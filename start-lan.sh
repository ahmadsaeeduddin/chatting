#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

usage() {
    printf 'Usage: %s [--image release-image] [laptop-IPv4-address]\n' "$0" >&2
    exit 2
}

release_image=""
if [[ ${1:-} == --image ]]; then
    [[ -n ${2:-} ]] || usage
    release_image=$2
    shift 2
fi
(( $# <= 1 )) || usage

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

export RELAY_LAN_IP="$lan_ip"
compose=(docker compose -f compose.yaml -f compose.lan.yaml)
if [[ -n "$release_image" ]]; then
    export RELAY_IMAGE="$release_image"
    compose+=(-f compose.release.yaml)
    "${compose[@]}" pull server
    "${compose[@]}" up --no-build --detach --wait
else
    "${compose[@]}" up --build --detach --wait
fi

printf '\nScan the QR code at http://127.0.0.1:6969/connect\n'
printf 'Phone address: http://%s:6969/\n' "$lan_ip"
