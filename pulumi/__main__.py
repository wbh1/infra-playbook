"""Entry point Pulumi runs; the resources are defined in the infra package."""

from infra import dns, firewalls, hosts

instances = {host.label: hosts.declare(host) for host in hosts.HOSTS}
firewalls.declare(instances)
zone_records = dns.records(instances)
for zone in dns.ZONES:
    dns.declare(zone, zone_records[zone.domain])
