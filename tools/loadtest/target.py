# refuses any load-test target that is not a literal address on the container's internal Docker network

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


class TargetRefused(Exception):
    """The target is not the container's address on the internal network."""


def check(host: str, allowed_net: str) -> str:
    # returns the address when it may receive load, else raises TargetRefused with the reason;
    # a URL, as locust takes it, is judged by its host
    if "://" in host:
        host = urlsplit(host).hostname or ""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        raise TargetRefused(f"{host} refused: only a literal address on the internal network, never a name") from None
    network = ipaddress.ip_network(allowed_net)
    if not network.is_private or network.is_loopback or network.is_link_local:
        raise TargetRefused(f"{host} refused: {allowed_net} is not a private Docker network")
    if address not in network:
        raise TargetRefused(f"{host} refused: not on the internal network {allowed_net}")
    return str(address)
