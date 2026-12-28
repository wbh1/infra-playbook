"""Picks out the addresses DNS records point at."""

import ipaddress
from collections.abc import Sequence


def public_ipv4(ipv4s: Sequence[str]) -> str:
    """Returns a Linode's public IPv4 address from all of its IPv4 addresses.

    Raises:
        ValueError: The Linode does not have exactly one public IPv4 address.
    """
    public = [ip for ip in ipv4s if ipaddress.IPv4Address(ip).is_global]
    if len(public) != 1:
        raise ValueError(f"expected exactly one public IPv4 address, got {ipv4s}")
    return public[0]
