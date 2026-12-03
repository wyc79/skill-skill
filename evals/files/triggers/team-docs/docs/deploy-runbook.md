# Deployment runbook (internal)

## Before
- Confirm the release branch passed CI and the staging smoke test.
- Announce the window in #deploys with the release number.

## Deploy
1. `make release VERSION=<n>` builds and pushes the image.
2. `kubectl -n web set image deploy/web web=registry.internal/web:<n>`.
3. Watch `kubectl -n web rollout status deploy/web` until it completes.

## Verify
- `/healthz` returns 200 on every pod.
- Error rate in the dashboard stays under 1% for 15 minutes.

## Roll back
- `kubectl -n web rollout undo deploy/web`, then post in #deploys.
