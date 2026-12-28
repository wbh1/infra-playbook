#!/usr/bin/env bash
# Renders the cloud-init user-data for a sample host with stand-in password
# hashes, validates it against cloud-init's own schema, and checks the settings
# the rest of site.yml depends on (users, sudo, hostname, sshd port).
set -euo pipefail

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
cloud_init_src="${XDG_CACHE_HOME:-$HOME/.cache}/infra-playbook/cloud-init-src"
cloud_init_version="25.3"
out_dir="$(mktemp -d)"
trap 'rm -rf "$out_dir"' EXIT

fqdn="test1.hegedus.wtf"
user_data="$out_dir/$fqdn.yml"
export WBHEGEDUS_PASSWORD_HASH='$6$wbhegedussalt$wbhegedushash'
export ANSIBLE_PASSWORD_HASH='$6$ansiblesalt$ansiblehash'

cd "$repo_root"

# Each case leaves out or breaks one input; the script must fail without
# printing any user-data.
expect_refusal() {
  local description="$1"; shift
  if env "$@" cloud-init/user-data.sh "${fqdn_arg-$fqdn}" >"$out_dir/refused.out" 2>"$out_dir/refused.err"; then
    echo "FAIL: expected refusal when $description" >&2; exit 1
  fi
  if [[ -s "$out_dir/refused.out" ]]; then
    echo "FAIL: printed user-data when $description" >&2; exit 1
  fi
  if [[ ! -s "$out_dir/refused.err" ]]; then
    echo "FAIL: gave no reason when $description" >&2; exit 1
  fi
}
expect_refusal "a hash is unset" -u ANSIBLE_PASSWORD_HASH
expect_refusal "a hash is empty" WBHEGEDUS_PASSWORD_HASH=
expect_refusal "a hash is not SHA-512 crypt" WBHEGEDUS_PASSWORD_HASH=hunter2
fqdn_arg=newhost expect_refusal "the hostname is not fully qualified"
fqdn_arg= expect_refusal "no hostname is given"

cloud-init/user-data.sh "$fqdn" >"$user_data"

if [[ ! -d "$cloud_init_src" ]]; then
  mkdir -p "$cloud_init_src"
  curl -sSfL "https://github.com/canonical/cloud-init/archive/refs/tags/$cloud_init_version.tar.gz" \
    | tar -xz -C "$cloud_init_src" --strip-components=1
fi

# The validator always warns that no datasource was detected, so its stderr
# is shown only when validation fails; that is where it reports the reason.
# It echoes the offending config, so password hashes are redacted.
if ! PYTHONPATH="$cloud_init_src" uv run -q --no-project --python 3.12 \
  --with jsonschema --with pyyaml --with jinja2 --with configobj \
  --with requests --with jsonpatch --with netifaces \
  python -m cloudinit.cmd.main schema -c "$user_data" 2>"$out_dir/schema.err"; then
  sed -E 's/\$6\$[^'"'"'" ]*/<password hash>/g' "$out_dir/schema.err" >&2
  exit 1
fi

uv run -q --no-project --with pyyaml python - "$user_data" "$fqdn" group_vars/all.yml <<'EOF'
import os, sys, yaml

path, fqdn, group_vars = sys.argv[1:4]
with open(group_vars) as f:
    sshd_port = yaml.safe_load(f)["sshd_port"]

with open(path) as f:
    assert f.readline().rstrip() == "#cloud-config", "first line must be #cloud-config"
    f.seek(0)
    config = yaml.safe_load(f)

assert config["fqdn"] == fqdn
assert config["hostname"] == fqdn.split(".")[0]
assert config["prefer_fqdn_over_hostname"] is True
assert config["manage_etc_hosts"] is True, "hostname must resolve (sudo, hostname -f)"
assert config["disable_root"] is True
assert config["ssh_pwauth"] is False

users = {u["name"]: u for u in config["users"]}
assert set(users) == {"wbhegedus", "ansible"}, "no distro default user"
for user in users.values():
    assert user["shell"] == "/bin/bash"
    assert user["lock_passwd"] is False
    assert len(user["ssh_authorized_keys"]) == 1
assert users["wbhegedus"]["passwd"] == os.environ["WBHEGEDUS_PASSWORD_HASH"]
assert users["ansible"]["passwd"] == os.environ["ANSIBLE_PASSWORD_HASH"]
assert users["wbhegedus"]["groups"] == "sudo"
assert "sudo" not in users["wbhegedus"]
assert users["ansible"]["sudo"] == "ALL=(ALL) NOPASSWD:ALL"

sshd_files = [f for f in config["write_files"] if f["path"].startswith("/etc/ssh/sshd_config.d/")]
assert len(sshd_files) == 1
sshd_lines = set(sshd_files[0]["content"].splitlines())
assert {f"Port {sshd_port}", "PermitRootLogin no", "PasswordAuthentication no"} <= sshd_lines, \
    f"sshd drop-in must match sshd_port in group_vars/all.yml: {sshd_lines}"
assert any("systemctl restart ssh" in " ".join(map(str, c)) if isinstance(c, list) else "systemctl restart ssh" in c
           for c in config["runcmd"])
print("cloud-init user-data checks passed")
EOF
