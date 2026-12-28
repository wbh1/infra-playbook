#!/usr/bin/env bash
# Prints cloud-init user-data for a new host. The password hashes come from
# the environment; run it under fnox, which reads them from 1Password:
#   fnox exec -- cloud-init/user-data.sh newhost.hegedus.wtf
set -euo pipefail

fqdn="${1:-}"
if [[ "$fqdn" != *.* ]]; then
  echo "usage: $0 <fully qualified hostname, e.g. newhost.hegedus.wtf>" >&2
  exit 1
fi

for hash_var in WBHEGEDUS_PASSWORD_HASH ANSIBLE_PASSWORD_HASH; do
  if [[ "${!hash_var:-}" != '$6$'* ]]; then
    echo "$hash_var must be a SHA-512 crypt hash; run this under 'fnox exec --'" >&2
    exit 1
  fi
done

FQDN="$fqdn" SHORT_HOSTNAME="${fqdn%%.*}" \
  envsubst '${FQDN} ${SHORT_HOSTNAME} ${WBHEGEDUS_PASSWORD_HASH} ${ANSIBLE_PASSWORD_HASH}' \
  < "$(dirname "$0")/user-data.yml"
