# Docker Compose first, k3s with Argo CD later

The first release is deployed with Docker Compose over SSH, so that a working product is live early. GitHub Actions publishes immutable images, tagged by commit, to GitHub Container Registry from day one. Moving to k3s and Argo CD then replaces only the deployment step, not the build.

## Consequences

- Until that move, deployments are pushed from CI rather than reconciled from Git.
- The target server is small, so its memory must be reassessed before adding a cluster.
