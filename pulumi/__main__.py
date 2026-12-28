"""Entry point Pulumi runs; the resources are defined in the infra package."""

import pulumi

from infra import dns, firewalls, hosts

instances = {host.label: hosts.declare(host) for host in hosts.HOSTS}
bootstrapped = {
    host.label: hosts.declare_bootstrapped(host) for host in hosts.BOOTSTRAPPED_HOSTS
}
firewalls.declare(
    instances,
    [bootstrapped[h.label] for h in hosts.BOOTSTRAPPED_HOSTS if not h.k3s_agent],
    [bootstrapped[h.label] for h in hosts.BOOTSTRAPPED_HOSTS if h.k3s_agent],
)
zone_records = dns.records(instances)
domains = {
    zone.domain: dns.declare(zone, zone_records[zone.domain]) for zone in dns.ZONES
}
for fqdn, instance in bootstrapped.items():
    dns.declare_host_records(fqdn, instance, domains)

pulumi.export(
    "public_ipv4s",
    {
        label: hosts.public_address(instance)
        for label, instance in (instances | bootstrapped).items()
    },
)
