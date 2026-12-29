"""DNS zones hosted by Linode and the records in them."""

from dataclasses import dataclass

import pulumi
import pulumi_linode as linode

from infra.hosts import public_address

PROTECTED = pulumi.ResourceOptions(protect=True)


@dataclass(frozen=True)
class Zone:
    """A primary DNS zone and the email address in its SOA record."""

    domain: str
    soa_email: str
    tags: list[str] | None = None


@dataclass(frozen=True)
class Record:
    """A DNS record, named for Pulumi by its zone and a stable key.

    Attributes:
        key: Names the record for Pulumi; it must never change once deployed.
        type: The record type, such as A or CNAME.
        target: The address, hostname, or text the record holds.
        name: The record's name within the zone; empty for the zone apex.
        priority: The MX preference.
        ttl_sec: The TTL; 0 means the zone's default.
    """

    key: str
    type: str
    target: str | pulumi.Output[str]
    name: str = ""
    priority: int | None = None
    ttl_sec: int | None = None


ZONES = [
    Zone(domain="hegedus.wtf", soa_email="wbhegedus@gmail.com"),
    Zone(
        domain="wbhegedus.me",
        soa_email="wbhegedus@gmail.com",
        tags=["squarespace-managed"],
    ),
    Zone(domain="hgds.io", soa_email="contact@wbhegedus.me"),
]


def zone_and_name(fqdn: str, zones: list[str]) -> tuple[str, str]:
    """Splits a name into the most specific zone it is in and its name there.

    Raises:
        ValueError: The name is in none of the zones.
    """
    containing = [z for z in zones if fqdn == z or fqdn.endswith(f".{z}")]
    if not containing:
        raise ValueError(f"{fqdn} is in none of the zones {zones}")
    zone = max(containing, key=len)
    return zone, fqdn.removesuffix(zone).removesuffix(".")


def proton_mail_records(dkim_domain: str, spf: str) -> list[Record]:
    """Returns the records that deliver a zone's mail to Proton and sign it.

    Args:
        dkim_domain: The zone's DKIM domain at Proton, under domains.proton.ch.
        spf: The zone's SPF policy.
    """
    return [
        Record("mx-mail", "MX", "mail.protonmail.ch", priority=10),
        Record("mx-mailsec", "MX", "mailsec.protonmail.ch", priority=20),
        Record("spf-txt", "TXT", spf),
        Record("dmarc-txt", "TXT", "v=DMARC1; p=quarantine", name="_dmarc"),
        *(
            Record(
                f"{selector}-dkim-cname",
                "CNAME",
                f"{selector}.{dkim_domain}",
                name=f"{selector}._domainkey",
            )
            for selector in ["protonmail", "protonmail2", "protonmail3"]
        ),
    ]


def records(hosts: dict[str, linode.Instance]) -> dict[str, list[Record]]:
    """Returns each zone's records; records for hosts track the hosts' addresses."""
    blog = hosts["wbhegedus.me"]
    k3s_server = hosts["k3s-server1.hegedus.wtf"]
    nabu_casa = "jve4mxwo4icxsb6k5m21e8c82ksfbwpc.ui.nabu.casa"
    blog_ipv6 = blog.ipv6.apply(lambda cidr: cidr.removesuffix("/128"))
    return {
        "hegedus.wtf": [
            Record("apex-a", "A", public_address(blog)),
            Record("k3s-wildcard-a", "A", public_address(k3s_server), name="*.k3s"),
            *(
                Record(
                    f"{short}-a",
                    "A",
                    public_address(hosts[f"{short}.hegedus.wtf"]),
                    name=short,
                )
                for short in ["books", "k3s-server1", "k3s-agent1", "k3s-agent2"]
            ),
            Record("home-cname", "CNAME", nabu_casa, name="home"),
            Record(
                "acme-challenge-home-cname",
                "CNAME",
                f"_acme-challenge.{nabu_casa}",
                name="_acme-challenge.home",
            ),
            Record(
                "atproto-txt",
                "TXT",
                "did=did:plc:f5vrfcvzosue62mipjmri2md",
                name="_atproto",
                ttl_sec=300,
            ),
            Record(
                "protonmail-verification-txt",
                "TXT",
                "protonmail-verification=c0a24800578653641ac15473c6eb0033fa73297b",
            ),
            *proton_mail_records(
                "domainkey.drix7ie7kygh2amtjtw4tsclhhf6itf7pj4dycclc5ua6aizzzvva"
                ".domains.proton.ch",
                "v=spf1 include:_spf.protonmail.ch ~all",
            ),
        ],
        "wbhegedus.me": [
            Record("apex-a", "A", public_address(blog)),
            Record("apex-aaaa", "AAAA", blog_ipv6),
            Record("www-a", "A", public_address(blog), name="www"),
            Record("www-aaaa", "AAAA", blog_ipv6, name="www"),
            *proton_mail_records(
                "domainkey.d5c5a3hocu35smzd4p5czktvovokvu3nbwwlpgyecrkajaynxjyzq"
                ".domains.proton.ch",
                "v=spf1 include:_spf.protonmail.ch mx ~all",
            ),
            Record(
                "protonmail-verification-txt",
                "TXT",
                "protonmail-verification=24d3549c2cb8d67262eb56ee5d8e977b217a7655",
            ),
            Record(
                "google-site-verification-txt",
                "TXT",
                "google-site-verification=kpeHHfw8kItaAlbODsAEqvJ6ZYfcqmq4civn6JhA3ew",
            ),
        ],
        "hgds.io": [],
    }


def declare(zone: Zone, zone_records: list[Record]) -> linode.Domain:
    """Declares a zone and its records."""
    domain = linode.Domain(
        zone.domain,
        domain=zone.domain,
        type="master",
        soa_email=zone.soa_email,
        tags=zone.tags,
        opts=PROTECTED,
    )
    for record in zone_records:
        linode.DomainRecord(
            f"{zone.domain}-{record.key}",
            domain_id=domain.id.apply(int),
            name=record.name,
            record_type=record.type,
            target=record.target,
            priority=record.priority,
            ttl_sec=record.ttl_sec,
            opts=PROTECTED,
        )
    return domain


def declare_host_records(
    fqdn: str, instance: linode.Instance, domains: dict[str, linode.Domain]
) -> None:
    """Declares the A record for a host and the reverse DNS that points back.

    Linode only sets reverse DNS that the forward record already resolves to,
    so the reverse DNS waits for the A record and retries until it resolves.
    """
    zone, name = zone_and_name(fqdn, list(domains))
    address = public_address(instance)
    record = linode.DomainRecord(
        f"{zone}-{name}-a",
        domain_id=domains[zone].id.apply(int),
        name=name,
        record_type="A",
        target=address,
    )
    linode.Rdns(
        fqdn,
        address=address,
        rdns=fqdn,
        wait_for_available=True,
        opts=pulumi.ResourceOptions(depends_on=[record]),
    )
