import pytest

from infra.dns import zone_and_name

ZONES = ["hegedus.wtf", "wbhegedus.me", "k3s.hegedus.wtf"]


@pytest.mark.parametrize(
    "fqdn,expected",
    [
        ("newhost.hegedus.wtf", ("hegedus.wtf", "newhost")),
        ("wbhegedus.me", ("wbhegedus.me", "")),
        ("a.b.hegedus.wtf", ("hegedus.wtf", "a.b")),
        ("node1.k3s.hegedus.wtf", ("k3s.hegedus.wtf", "node1")),
    ],
)
def test_zone_and_name_finds_the_most_specific_zone(
    fqdn: str, expected: tuple[str, str]
) -> None:
    assert zone_and_name(fqdn, ZONES) == expected


@pytest.mark.parametrize("fqdn", ["newhost.example.com", "nothegedus.wtf"])
def test_zone_and_name_refuses_names_outside_every_zone(fqdn: str) -> None:
    with pytest.raises(ValueError, match="is in none of the zones"):
        zone_and_name(fqdn, ZONES)
