import pytest

from infra.dns import Record, proton_mail_records, zone_and_name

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


def test_proton_mail_records_route_mail_to_proton_and_sign_it() -> None:
    dkim = "domainkey.example.domains.proton.ch"
    spf = "v=spf1 include:_spf.protonmail.ch ~all"
    assert proton_mail_records(dkim, spf) == [
        Record("mx-mail", "MX", "mail.protonmail.ch", priority=10),
        Record("mx-mailsec", "MX", "mailsec.protonmail.ch", priority=20),
        Record("spf-txt", "TXT", spf),
        Record("dmarc-txt", "TXT", "v=DMARC1; p=quarantine", name="_dmarc"),
        Record(
            "protonmail-dkim-cname",
            "CNAME",
            f"protonmail.{dkim}",
            name="protonmail._domainkey",
        ),
        Record(
            "protonmail2-dkim-cname",
            "CNAME",
            f"protonmail2.{dkim}",
            name="protonmail2._domainkey",
        ),
        Record(
            "protonmail3-dkim-cname",
            "CNAME",
            f"protonmail3.{dkim}",
            name="protonmail3._domainkey",
        ),
    ]
