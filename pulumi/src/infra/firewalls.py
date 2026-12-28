"""Cloud Firewalls in front of the hosts."""

import pulumi
import pulumi_linode as linode

from infra.playbook import sshd_port

PROTECTED = pulumi.ResourceOptions(protect=True)

ANY_IPV4 = ["0.0.0.0/0"]
ANY_IPV6 = ["::/0"]


def declare(
    hosts: dict[str, linode.Instance], bootstrapped: list[linode.Instance]
) -> None:
    """Declares the firewalls and the hosts each one is attached to.

    Bootstrapped hosts are behind ping-ssh-only, which admits SSH on the port
    cloud-init moves sshd to.
    """
    linode.Firewall(
        "ghost",
        label="ghost",
        inbound_policy="DROP",
        outbound_policy="ACCEPT",
        inbounds=[
            linode.FirewallInboundArgs(
                label="HTTP_HTTPS",
                action="ACCEPT",
                protocol="TCP",
                ports="80, 443",
                ipv4s=ANY_IPV4,
                ipv6s=ANY_IPV6,
            ),
            linode.FirewallInboundArgs(
                label="accept-inbound-SSH",
                action="ACCEPT",
                protocol="TCP",
                ports="2222",
                ipv4s=ANY_IPV4,
            ),
        ],
        linodes=[hosts["wbhegedus.me"].id.apply(int)],
        opts=PROTECTED,
    )
    linode.Firewall(
        "ping-ssh-only",
        label="ping-ssh-only",
        inbound_policy="DROP",
        outbound_policy="ACCEPT",
        inbounds=[
            linode.FirewallInboundArgs(
                label="accept-inbound-ssh",
                description="Accept inbound SSH",
                action="ACCEPT",
                protocol="TCP",
                ports=str(sshd_port()),
                ipv4s=ANY_IPV4,
                ipv6s=ANY_IPV6,
            ),
            linode.FirewallInboundArgs(
                label="accept-inbound-icmp",
                description="Accept inbound ICMP",
                action="ACCEPT",
                protocol="ICMP",
                ipv4s=ANY_IPV4,
                ipv6s=ANY_IPV6,
            ),
        ],
        linodes=[instance.id.apply(int) for instance in bootstrapped],
        opts=PROTECTED,
    )
