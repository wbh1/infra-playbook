import asyncio
from collections.abc import Iterator

import pulumi
import pulumi_linode as linode
import pytest

from infra import firewalls


@pytest.fixture(autouse=True)
def event_loop() -> Iterator[None]:
    """Gives each test its own event loop, which the Pulumi runtime needs."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield
    asyncio.set_event_loop(None)
    loop.close()


class LinodeMocks(pulumi.runtime.Mocks):
    """Gives each Linode a numeric ID and a public address, and records the
    inputs each firewall is registered with."""

    def __init__(self) -> None:
        self.firewall_inputs: dict[str, dict] = {}
        self.linode_ids: dict[str, int] = {}

    def new_resource(self, args: pulumi.runtime.MockResourceArgs):
        if args.typ == "linode:index/instance:Instance":
            linode_id = len(self.linode_ids) + 1
            self.linode_ids[args.name] = linode_id
            ipv4 = f"45.79.0.{linode_id}"
            return [str(linode_id), {**args.inputs, "ipv4s": [ipv4]}]
        if args.typ == "linode:index/firewall:Firewall":
            self.firewall_inputs[args.name] = args.inputs
        return [f"{args.name}-id", args.inputs]

    def call(self, args: pulumi.runtime.MockCallArgs):
        return {}


def instance(label: str) -> linode.Instance:
    return linode.Instance(label, region="us-east", type="g6-standard-2")


def declare_firewalls() -> LinodeMocks:
    """Declares the firewalls in front of mock hosts and returns the mocks."""
    mocks = LinodeMocks()
    pulumi.runtime.set_mocks(mocks, preview=False)

    @pulumi.runtime.test
    def declare() -> None:
        hosts = {
            label: instance(label) for label in ["wbhegedus.me", *firewalls.K3S_HOSTS]
        }
        bootstrapped = [instance("plain.hegedus.wtf")]
        k3s_agents = [
            instance("k3s-agent3.hegedus.wtf"),
            instance("k3s-agent4.hegedus.wtf"),
        ]
        firewalls.declare(hosts, bootstrapped, k3s_agents)

    declare()
    return mocks


def test_k3s_firewall_governs_every_k3s_node() -> None:
    mocks = declare_firewalls()
    k3s_nodes = [
        *firewalls.K3S_HOSTS,
        "k3s-agent3.hegedus.wtf",
        "k3s-agent4.hegedus.wtf",
    ]
    assert sorted(mocks.firewall_inputs["k3s"]["linodes"]) == sorted(
        mocks.linode_ids[label] for label in k3s_nodes
    )
