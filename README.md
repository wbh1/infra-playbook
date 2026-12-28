# Ansible Infra Playbook
This repo houses my site playbook for my personal infrastructure.

## Requirements
1. Ansible >=2.9
2. Install the required roles to the `./roles/` directory
   1. `ansible-galaxy role install -r roles/requirements.yml`
3. Install required collections 
   1. `ansible-galaxy collection install -r roles/requirements.yml`
4. Ansible Vault password located at `~/.vault_pass`

## Usage
`ansible-playbook site.yml`

### Bootstrapping
New Linodes are bootstrapped with cloud-init (tested on Debian 13). It creates the
`wbhegedus` and `ansible` users, sets the hostname, and moves sshd to port 2222
with root and password logins disabled.

1. Render the user-data for the new host; it is written to `cloud-init/rendered/`
   (gitignored, since it contains password hashes):

   `ansible-playbook -i localhost, cloud-init.yml -e fqdn=newhost.hegedus.wtf`
2. Create the Linode with it:

   `linode-cli linodes create --label newhost.hegedus.wtf --image linode/debian13 --metadata.user_data "$(base64 --wrap=0 cloud-init/rendered/newhost.hegedus.wtf.yml)" ...`
3. Run the rest of the playbook against it:

   `ansible-playbook -l newhost.hegedus.wtf site.yml --tags bootstrap`

`cloud-init/test.sh` renders a sample user-data and validates it against
cloud-init's schema.