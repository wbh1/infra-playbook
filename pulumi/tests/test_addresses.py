import pytest

from infra.addresses import public_ipv4


@pytest.mark.parametrize(
    "ipv4s,expected",
    [
        (["172.104.10.223"], "172.104.10.223"),
        (["192.168.207.125", "104.200.30.248"], "104.200.30.248"),
        (["104.200.30.248", "192.168.207.125"], "104.200.30.248"),
    ],
)
def test_public_ipv4_picks_the_global_address(ipv4s: list[str], expected: str) -> None:
    assert public_ipv4(ipv4s) == expected


@pytest.mark.parametrize(
    "ipv4s",
    [[], ["192.168.207.125"], ["172.104.10.223", "104.200.30.248"]],
)
def test_public_ipv4_refuses_anything_but_one_global_address(ipv4s: list[str]) -> None:
    with pytest.raises(ValueError, match="exactly one public IPv4 address"):
        public_ipv4(ipv4s)
