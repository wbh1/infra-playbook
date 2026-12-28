# Ansible Infra Playbook
This repo houses my site playbook for my personal infrastructure.

## Requirements
1. Ansible >=2.9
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

Every resource that existed before Pulumi managed it is protected, so Pulumi
refuses to delete or replace it.

### Bootstrapping
New Linodes are bootstrapped with cloud-init (tested on Debian 13). It creates the
`wbhegedus` and `ansible` users, sets the hostname, and moves sshd to port 2222
with root and password logins disabled.

1. Create the Linode with user-data rendered for it. `fnox` reads the users'
   password hashes from 1Password (the "cloud-init password hashes" item in the
   Servers vault), so nothing with the hashes is written to disk:

   ```
   user_data="$(fnox exec -- cloud-init/user-data.sh newhost.hegedus.wtf)" &&
     linode-cli linodes create --label newhost.hegedus.wtf --image linode/debian13 \
       --metadata.user_data "$(printf '%s\n' "$user_data" | base64 --wrap=0)" ...
   ```
2. Run the rest of the playbook against it:

   `ansible-playbook -l newhost.hegedus.wtf site.yml --tags bootstrap`

`cloud-init/test.sh` renders a sample user-data with stand-in hashes and
validates it against cloud-init's schema.