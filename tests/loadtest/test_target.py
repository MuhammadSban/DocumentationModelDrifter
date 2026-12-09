# checks the guard both load generators pass before any request: only the container's internal address

import pytest
from target import TargetRefused, check

NET = "172.30.0.0/16"


def test_an_address_on_the_internal_network_is_accepted():
    assert check("172.30.0.2", NET) == "172.30.0.2"


@pytest.mark.parametrize(
    "host",
    [
        "documentationmodeldrifter-production.up.railway.app",  # the hosted service
        "drifter.railway.app",
        "drifter.onrender.com",
        "localhost",
        "127.0.0.1",
        "::1",
        "8.8.8.8",  # a public address
        "172.31.0.2",  # private, but outside the internal network
        "drifter",  # a container name needs DNS, which the guard never does
    ],
)
def test_any_other_host_is_refused(host):
    with pytest.raises(TargetRefused, match="refused"):
        check(host, NET)


@pytest.mark.parametrize(
    ("host", "net"),
    [
        ("8.8.8.8", "8.8.8.0/24"),  # a public network
        ("127.0.0.1", "127.0.0.0/8"),  # loopback
        ("169.254.1.1", "169.254.0.0/16"),  # link-local, where cloud metadata lives
        ("10.0.0.1", "0.0.0.0/0"),  # everything
    ],
)
def test_an_allowed_network_that_is_not_private_refuses_even_its_own_addresses(host, net):
    with pytest.raises(TargetRefused, match="refused"):
        check(host, net)


def test_a_url_is_judged_by_its_host():
    assert check("http://172.30.0.2:8000", NET) == "172.30.0.2"
    with pytest.raises(TargetRefused, match="refused"):
        check("https://documentationmodeldrifter-production.up.railway.app", NET)
