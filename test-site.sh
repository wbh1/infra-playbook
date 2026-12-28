#!/usr/bin/env bash
# Checks which hosts each play in site.yml targets, using a stand-in inventory
# instead of the Linode one: Kubernetes nodes (k3s-*, lke*) run node_exporter
# as a DaemonSet, so the playbook must leave it to them, and only k3s agents
# are joined to the k3s cluster.
set -euo pipefail

cd "$(dirname "$0")"
hosts="books.hegedus.wtf,k3s-server1.hegedus.wtf,k3s-agent1.hegedus.wtf,k3s-agent3.hegedus.wtf,lke700984-1027710-vpxcf,newhost.hegedus.wtf"

targets() {
  ansible-playbook -i "$hosts," site.yml --list-hosts 2>/dev/null |
    awk -v play="$1" '
      /^  play #/ { inplay = index($0, play) > 0; next }
      inplay && /^      [^ ]/ { print $1 }
    ' | sort | tr '\n' ' '
}

expect() {
  local play="$1" want="$2" got
  got="$(targets "$play")"
  if [[ "$got" != "$want" ]]; then
    echo "FAIL: play '$play' targets '$got', expected '$want'" >&2
    exit 1
  fi
}

expect "fail2ban" "books.hegedus.wtf k3s-agent1.hegedus.wtf k3s-agent3.hegedus.wtf k3s-server1.hegedus.wtf lke700984-1027710-vpxcf newhost.hegedus.wtf "
expect "node_exporter" "books.hegedus.wtf newhost.hegedus.wtf "
expect "Join k3s agents" "k3s-agent1.hegedus.wtf k3s-agent3.hegedus.wtf "
echo "site.yml host targeting checks passed"
