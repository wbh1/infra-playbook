import re

import yaml

from infra.hosts import BOOTSTRAPPED_HOSTS
from infra.playbook import REPO_ROOT


def k3s_join_pattern() -> str:
    """Returns the host pattern of the site.yml play that joins k3s agents."""
    plays = yaml.safe_load((REPO_ROOT / "site.yml").read_text())
    [play] = [p for p in plays if p["name"] == "Join k3s agents to the cluster"]
    return play["hosts"].removeprefix("~")


def test_k3s_agents_are_the_hosts_site_yml_joins_to_the_cluster() -> None:
    pattern = k3s_join_pattern()
    for host in BOOTSTRAPPED_HOSTS:
        assert bool(re.match(pattern, host.label)) == host.k3s_agent, host.label
