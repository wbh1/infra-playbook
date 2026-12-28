"""Settings and files shared with the Ansible playbook and cloud-init."""

import base64
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]


class UserDataError(Exception):
    """cloud-init/user-data.sh refused to render user-data for a host."""


def sshd_port() -> int:
    """Returns the port sshd listens on, from group_vars/all.yml."""
    with (REPO_ROOT / "group_vars" / "all.yml").open() as f:
        return int(yaml.safe_load(f)["sshd_port"])


def ssh_key() -> str:
    """Returns the SSH key cloud-init authorizes for the users it creates."""
    with (REPO_ROOT / "cloud-init" / "user-data.yml").open() as f:
        return yaml.safe_load(f)["users"][0]["ssh_authorized_keys"][0]


def user_data(fqdn: str) -> str:
    """Renders a host's cloud-init user-data, base64-encoded for Linode Metadata.

    The password hashes come from the environment, as cloud-init/user-data.sh
    expects; run Pulumi under fnox exec so they are there.

    Raises:
        UserDataError: The script refused, for example for a missing hash.
    """
    result = subprocess.run(
        [REPO_ROOT / "cloud-init" / "user-data.sh", fqdn],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise UserDataError(result.stderr.decode().strip())
    return base64.b64encode(result.stdout).decode()
