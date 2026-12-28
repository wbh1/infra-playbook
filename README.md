# Ansible Infra Playbook
This repo houses my site playbook for my personal infrastructure.

## Requirements
1. Ansible: `mise install` installs it, with the `linode-api4` package the Linode inventory plugin needs
2. Install the required roles to the `./roles/` directory
   1. `ansible-galaxy role install -r roles/requirements.yml`
3. Install required collections 
   1. `ansible-galaxy collection install -r roles/requirements.yml`
4. Ansible Vault password located at `~/.vault_pass`
5. For bootstrapping new hosts: `fnox`, the 1Password CLI (`op`), and `envsubst`
6. For managing the Linode infrastructure: `mise` (it installs `pulumi` and `uv`), `fnox`, and the 1Password CLI (`op`)

## Usage
`ansible-playbook site.yml`

### Linode infrastructure
`pulumi/` is a Pulumi program (Python) for the Linodes, their disks and volumes,
the Cloud Firewalls, and the DNS zones Linode hosts. Its state is in the
`wbh1-pulumi-state` Object Storage bucket. `mise run pulumi` runs `pulumi` in
that directory under `fnox exec`, which supplies the Linode token, the bucket
key, and the stack passphrase from 1Password:

```
mise run pulumi -- preview --diff
mise run pulumi -- up
```

To read those secrets without a 1Password prompt each time, cache them,
encrypted with an age key, in `fnox.local.toml` (kept out of git). With the
key at `~/.config/fnox/age.txt` (`age-keygen -o ~/.config/fnox/age.txt`) and
an age provider named `cache` for that key in `fnox.local.toml`:

```
fnox sync --local-file -p cache -f WBHEGEDUS_PASSWORD_HASH ANSIBLE_PASSWORD_HASH \
  AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY PULUMI_CONFIG_PASSPHRASE LINODE_TOKEN \
  K3S_URL K3S_TOKEN
```

fnox then decrypts the cached copies instead of asking 1Password. Run the sync
again after changing any of these in 1Password.

Every resource that existed before Pulumi managed it is protected, so Pulumi
refuses to delete or replace it.

### Bootstrapping
New Linodes are bootstrapped with cloud-init (tested on Debian 13). It creates the
`wbhegedus` and `ansible` users, sets the hostname, and moves sshd to port 2222
with root and password logins disabled.

1. Add the host to `BOOTSTRAPPED_HOSTS` in `pulumi/src/infra/hosts.py`:

   ```python
   BOOTSTRAPPED_HOSTS: list[BootstrappedHost] = [
       BootstrappedHost(
           label="newhost.hegedus.wtf",
           region="us-east",
           type="g6-nanode-1",
           tags=["personal"],
           image="linode/debian13",
       ),
   ]
   ```
2. Run `mise run bootstrap newhost.hegedus.wtf`. It runs `pulumi up`, which
   creates the Linode with its user-data, an A record and reverse DNS for it,
   and puts it behind the `ping-ssh-only` firewall. Then it waits for
   cloud-init to finish and runs the playbook's bootstrap tags on the host:
   `fnox exec -- ansible-playbook -l newhost.hegedus.wtf site.yml --tags bootstrap`.

`fnox` reads the users' password hashes from 1Password (the "cloud-init
password hashes" item in the Servers vault) for `cloud-init/user-data.sh`,
which Pulumi runs to render the user-data; Pulumi keeps the result encrypted
in its state.

To retire a bootstrapped host, unprotect its Linode, take it out of
`BOOTSTRAPPED_HOSTS`, and apply; Pulumi deletes the Linode, its A record, and
its reverse DNS:

```
mise run pulumi -- state unprotect 'urn:pulumi:prod::infra::linode:index/instance:Instance::oldhost.hegedus.wtf'
mise run pulumi -- up
```

Linode sometimes keeps a deleted Linode's disks as private images, which are
billed until deleted; check `linode-cli images list --is_public false`.

`cloud-init/test.sh` renders a sample user-data with stand-in hashes and
validates it against cloud-init's schema.

#### k3s agents

A host named `k3s-agent*` with `k3s_agent=True` in `BOOTSTRAPPED_HOSTS` is
put behind the `k3s` firewall instead of `ping-ssh-only`. That firewall admits
everything from the other k3s nodes, and HTTP and HTTPS from anywhere for
Traefik. The bootstrap tags then install k3s from the `v1.37` channel and join
the host to the cluster with `K3S_URL` and `K3S_TOKEN`, which `fnox` reads from
the "k3s agent env" item in the Servers vault. The play only installs k3s
where it is missing: the system-upgrade-controller Plans in
[flux-infra](https://github.com/wbh1/flux-infra) upgrade it from then on. When
the cluster moves to a new minor version, update `k3s_channel` in `site.yml`
so that agents added later join at that version.