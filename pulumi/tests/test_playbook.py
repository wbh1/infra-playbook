import base64
import os
import re

import pytest

from infra.playbook import REPO_ROOT, UserDataError, sshd_port, user_data

STAND_IN_HASHES = {
    "WBHEGEDUS_PASSWORD_HASH": "$6$wbhegedussalt$wbhegedushash",
    "ANSIBLE_PASSWORD_HASH": "$6$ansiblesalt$ansiblehash",
}


def test_sshd_port_is_the_port_cloud_init_moves_sshd_to() -> None:
    template = (REPO_ROOT / "cloud-init" / "user-data.yml").read_text()
    ports = re.findall(r"^\s*Port (\d+)$", template, re.MULTILINE)
    assert ports == [str(sshd_port())]


def test_user_data_is_the_rendered_template_base64_encoded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in STAND_IN_HASHES.items():
        monkeypatch.setenv(name, value)
    rendered = base64.b64decode(user_data("test1.hegedus.wtf")).decode()
    assert rendered.startswith("#cloud-config\n")
    assert "fqdn: test1.hegedus.wtf\n" in rendered
    assert STAND_IN_HASHES["ANSIBLE_PASSWORD_HASH"] in rendered


def test_user_data_refuses_without_the_password_hashes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in STAND_IN_HASHES:
        monkeypatch.delenv(name, raising=False)
    assert "WBHEGEDUS_PASSWORD_HASH" not in os.environ
    with pytest.raises(UserDataError, match="must be a SHA-512 crypt hash"):
        user_data("test1.hegedus.wtf")
