"""Cloud Firewalls in front of the hosts."""

import pulumi
import pulumi_linode as linode

from infra.hosts import public_address
from infra.playbook import sshd_port

PROTECTED = pulumi.ResourceOptions(protect=True)

ANY_IPV4 = ["0.0.0.0/0"]
ANY_IPV6 = ["::/0"]

# The k3s nodes in HOSTS, which the k3s firewall admits along with the
# bootstrapped agents behind it.
K3S_HOSTS = [
    "k3s-server1.hegedus.wtf",
    "k3s-agent1.hegedus.wtf",
    "k3s-agent2.hegedus.wtf",
]


def declare(
    hosts: dict[str, linode.Instance],
    bootstrapped: list[linode.Instance],
    k3s_agents: list[linode.Instance],
) -> None:
    """Declares the firewalls and the hosts each one is attached to.

    Bootstrapped hosts are behind ping-ssh-only, which admits SSH on the port
    cloud-init moves sshd to. Bootstrapped k3s agents are instead behind k3s,
    which also admits everything from the other k3s nodes (flannel's VXLAN,
    the kubelet, hostNetwork pods) and HTTP and HTTPS from anywhere for
    Traefik's service load balancer.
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
    k3s_nodes = [hosts[label] for label in K3S_HOSTS] + k3s_agents
    k3s_node_ipv4s = [
        public_address(node).apply(lambda address: f"{address}/32")
        for node in k3s_nodes
    ]
    linode.Firewall(
        "k3s",
        label="k3s",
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
            linode.FirewallInboundArgs(
                label="accept-inbound-http-https",
                description="Accept inbound HTTP and HTTPS for Traefik",
                action="ACCEPT",
                protocol="TCP",
                ports="80, 443",
                ipv4s=ANY_IPV4,
                ipv6s=ANY_IPV6,
            ),
            linode.FirewallInboundArgs(
                label="accept-k3s-nodes-tcp",
                description="Accept all TCP from the k3s nodes",
                action="ACCEPT",
                protocol="TCP",
                ipv4s=k3s_node_ipv4s,
            ),
            linode.FirewallInboundArgs(
                label="accept-k3s-nodes-udp",
                description="Accept all UDP from the k3s nodes",
                action="ACCEPT",
                protocol="UDP",
                ipv4s=k3s_node_ipv4s,
            ),
        ],
        linodes=[instance.id.apply(int) for instance in k3s_agents],
    )
