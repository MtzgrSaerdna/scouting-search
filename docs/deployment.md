# Deployment

A merge to `main` runs the checks, publishes both images to GitHub Container Registry, tagged with
the commit, and deploys them over SSH. The release counts as healthy when proxy, backend and
database work together, and when the site answers over HTTPS with a valid certificate and asks for a
login. Otherwise the server returns to the previous release and the workflow fails.

A rollback restores the images and `compose.yaml`, but not the database. Schema changes must
therefore also work with the previous release, which leaves a newer schema as it is.

## Server setup

Do this once. Steps 1 to 4 are on the server, step 5 is on GitHub.

1. **Domain and firewall.** Point the domain's `A` record (and `AAAA`, if the server has IPv6) to the
   server. Allow incoming TCP ports 22, 80 and 443 only, preferably in the hosting provider's
   firewall: ports published by Docker bypass `ufw`. Port 80 is needed to obtain the certificate.

2. **Docker.** Install [Docker Engine](https://docs.docker.com/engine/install/) with the Compose
   plugin from Docker's package repository. Check that `curl` is installed.

3. **Deploy user and SSH key.** Use a key that serves no other purpose. Membership in the `docker`
   group is equivalent to root access, so protect the key accordingly.

   ```sh
   # On your own machine
   ssh-keygen -t ed25519 -N '' -C scouting-search-deploy -f scouting-search-deploy

   # On the server, as root
   adduser --disabled-password --gecos '' deploy
   usermod -aG docker deploy
   install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
   install -m 600 -o deploy -g deploy /dev/stdin /home/deploy/.ssh/authorized_keys <<< '<content of scouting-search-deploy.pub>'
   ```

4. **Configuration.** As the deploy user, create `~/scouting-search/.env` from
   [`deploy/server.env.example`](../deploy/server.env.example), fill in every value, and protect it with
   `chmod 600 ~/scouting-search/.env`. The database password takes effect only when the database is
   first created. `CLAUDE_API_KEY` can stay empty until you want to offer searching.

5. **GitHub.** Under *Settings → Secrets and variables → Actions*, add:

   | Kind | Name | Value |
   |---|---|---|
   | Variable | `DEPLOY_HOST` | Host name or IP address of the server |
   | Variable | `DEPLOY_USER` | `deploy` |
   | Variable | `DEPLOY_PORT` | Only if SSH does not use port 22 |
   | Secret | `DEPLOY_SSH_KEY` | Content of the private key file `scouting-search-deploy` |
   | Secret | `DEPLOY_KNOWN_HOSTS` | Output of `ssh-keyscan -t ed25519 <host>` (with `-p <port>` if needed) |

   Compare the fingerprint of the scanned key, shown by `ssh-keyscan -t ed25519 <host> | ssh-keygen -lf -`,
   with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the server. Use the same spelling of the
   host in `DEPLOY_HOST` and in the scan. Then delete your local copy of the private key.

   Until `DEPLOY_HOST` is set, the workflow publishes images but skips the deployment.

The next merge to `main` deploys the app. To deploy the current commit, run all jobs of the latest
*Deploy* workflow again.

## Loading data

Raw events never go to the server. Load the finished data from your local database instead, after the
release with the same schema has been deployed. The export contains the profiles, the synthetic
reports with their embeddings, and the traits, so this does not call Claude:

```sh
scripts/export-data.sh data/export.sql &&
  ssh deploy@<host> docker compose -p scouting-search exec -T db \
    psql --username scouting --single-transaction --set ON_ERROR_STOP=1 < data/export.sql
```

This replaces the data on the server completely, or fails and leaves it untouched. A failed export
leaves no file behind, and an incomplete file is refused.

## Rate limit and IPv6

The rate limit uses the address that the proxy sees. If the domain has an `AAAA` record, Docker may
pass on IPv6 connections under an address of its own, so that all these visitors share one limit. Leave
the record out, or give the Compose network IPv6, if that becomes a problem.

## Operation

As the deploy user on the server:

```sh
~/scouting-search/current/deploy.sh            # apply a changed .env
ls ~/scouting-search/releases                  # the running and the previous release
~/scouting-search/releases/<commit>/deploy.sh  # return to the previous release by hand
docker compose -p scouting-search logs --tail 100
```
