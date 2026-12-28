"""Linodes, with their disks, boot configs, attached volumes, and user-data."""

from dataclasses import dataclass

import pulumi
import pulumi_linode as linode

from infra.addresses import public_ipv4
from infra.playbook import ssh_key, user_data

PROTECTED = pulumi.ResourceOptions(protect=True)

# Importing a Linode records neither of the settings that only steer how it is
# migrated or resized, so without this every preview offers to write their
# defaults.
IMPORTED_INSTANCE = pulumi.ResourceOptions(
    protect=True, ignore_changes=["migrationType", "resizeDisk"]
)


@dataclass(frozen=True)
class Volume:
    """A block storage volume attached to a host as /dev/sdc."""

    label: str
    size_gb: int


@dataclass(frozen=True)
class Host:
    """A Linode booted from one root disk, with a swap disk beside it.

    Attributes:
        label: The Linode's label, which is also its fully qualified name.
        region: The Linode region the host runs in.
        type: The Linode plan.
        tags: Tags on the Linode; the Ansible inventory groups hosts by them.
        debian_release: The Debian release the root disk was deployed from.
        root_size_mb: The size of the root disk.
        volume: A block storage volume attached to the host, if any.
        reverse_dns: Whether the host's IPv4 address resolves back to its label.
    """

    label: str
    region: str
    type: str
    tags: list[str]
    debian_release: int
    root_size_mb: int
    volume: Volume | None = None
    reverse_dns: bool = False


HOSTS = [
    Host(
        label="wbhegedus.me",
        region="us-east",
        type="g6-nanode-1",
        tags=["blog", "personal"],
        debian_release=10,
        root_size_mb=25088,
    ),
    Host(
        label="k3s-server1.hegedus.wtf",
        region="us-east",
        type="g6-standard-2",
        tags=["work"],
        debian_release=11,
        root_size_mb=50688,
        reverse_dns=True,
    ),
    Host(
        label="k3s-agent1.hegedus.wtf",
        region="us-east",
        type="g6-standard-2",
        tags=["work"],
        debian_release=11,
        root_size_mb=81408,
        reverse_dns=True,
    ),
    Host(
        label="k3s-agent2.hegedus.wtf",
        region="us-east",
        type="g6-standard-2",
        tags=["work"],
        debian_release=11,
        root_size_mb=81408,
        reverse_dns=True,
    ),
    Host(
        label="books.hegedus.wtf",
        region="us-ord",
        type="g6-standard-2",
        tags=["audiobookshelf", "personal"],
        debian_release=12,
        root_size_mb=81408,
        volume=Volume(label="audiobookshelf-ord2", size_gb=200),
    ),
]


@dataclass(frozen=True)
class BootstrappedHost:
    """A Linode deployed from an image, set up by cloud-init and then Ansible.

    Attributes:
        label: The Linode's label, which is also its fully qualified name.
        region: The Linode region the host runs in.
        type: The Linode plan.
        tags: Tags on the Linode; the Ansible inventory groups hosts by them.
        image: The image the Linode is deployed from. Changing it replaces the
            Linode, so set it per host.
        k3s_agent: Whether the host is a k3s agent, which site.yml joins to
            the cluster and which sits behind the k3s firewall.
    """

    label: str
    region: str
    type: str
    tags: list[str]
    image: str
    k3s_agent: bool = False


BOOTSTRAPPED_HOSTS: list[BootstrappedHost] = [
    BootstrappedHost(
        label="k3s-agent3.hegedus.wtf",
        region="us-east",
        type="g6-standard-4",
        tags=["work"],
        image="linode/debian13",
        k3s_agent=True,
    ),
    BootstrappedHost(
        label="k3s-agent4.hegedus.wtf",
        region="us-east",
        type="g6-standard-4",
        tags=["work"],
        image="linode/debian13",
        k3s_agent=True,
    ),
]


def public_address(instance: linode.Instance) -> pulumi.Output[str]:
    """Returns the instance's public IPv4 address."""
    return instance.ipv4s.apply(public_ipv4)


def declare(host: Host) -> linode.Instance:
    """Declares a host's Linode, disks, boot config, volume, and reverse DNS."""
    instance = linode.Instance(
        host.label,
        label=host.label,
        region=host.region,
        type=host.type,
        tags=host.tags,
        opts=IMPORTED_INSTANCE,
    )
    disk_label = f"Debian {host.debian_release} Disk"
    root = linode.InstanceDisk(
        f"{host.label}-root",
        linode_id=instance.id.apply(int),
        label=disk_label,
        image=f"linode/debian{host.debian_release}",
        filesystem="ext4",
        size=host.root_size_mb,
        opts=PROTECTED,
    )
    swap = linode.InstanceDisk(
        f"{host.label}-swap",
        linode_id=instance.id.apply(int),
        label="512 MB Swap Image",
        filesystem="swap",
        size=512,
        opts=PROTECTED,
    )
    devices: list[linode.InstanceConfigDeviceArgs] = [
        linode.InstanceConfigDeviceArgs(device_name="sda", disk_id=root.id.apply(int)),
        linode.InstanceConfigDeviceArgs(device_name="sdb", disk_id=swap.id.apply(int)),
    ]
    if host.volume is not None:
        volume = linode.Volume(
            host.volume.label,
            label=host.volume.label,
            region=host.region,
            size=host.volume.size_gb,
            linode_id=instance.id.apply(int),
            opts=PROTECTED,
        )
        devices.append(
            linode.InstanceConfigDeviceArgs(
                device_name="sdc", volume_id=volume.id.apply(int)
            )
        )
    linode.InstanceConfig(
        f"{host.label}-boot",
        linode_id=instance.id.apply(int),
        label=f"My {disk_label} Profile",
        kernel="linode/grub2",
        device=devices,
        opts=PROTECTED,
    )
    if host.reverse_dns:
        linode.Rdns(
            host.label,
            address=public_address(instance),
            rdns=host.label,
            opts=PROTECTED,
        )
    return instance


def declare_bootstrapped(host: BootstrappedHost) -> linode.Instance:
    """Declares a Linode that cloud-init bootstraps on its first boot.

    Root gets the same SSH key as the users cloud-init creates, since the API
    requires a key or password for an image deploy; cloud-init then disables
    root logins. The user-data only matters on first boot, so later changes to
    it are ignored rather than offered as an update.
    """
    return linode.Instance(
        host.label,
        label=host.label,
        region=host.region,
        type=host.type,
        tags=host.tags,
        image=host.image,
        authorized_keys=[ssh_key()],
        metadatas=[
            linode.InstanceMetadataArgs(
                user_data=pulumi.Output.secret(user_data(host.label))
            )
        ],
        opts=pulumi.ResourceOptions(
            protect=True,
            ignore_changes=["metadatas"],
            additional_secret_outputs=["metadatas"],
        ),
    )
