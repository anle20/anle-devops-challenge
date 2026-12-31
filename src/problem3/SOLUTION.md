# Problem 3: Debugging issues within system

## Problems, diagnosis and fixes

| # | Problem | How I found it | Fix |
|---|---|---|---|
| 1 | nginx proxies to `api:3001`, the API listens on `3000`: every `/api/` call returns 502 | `curl` returns 502; nginx error log shows `connect() failed (111: Connection refused)` | Proxy to `:3000` |
| 2 | API crashes when Postgres restarts while a client is idle in the pool | Restarted Postgres; process exited with `Unhandled 'error' event` | `pool.on("error")`, `restart: unless-stopped` |
| 3 | `depends_on` only waits for container start, not readiness | Code review | Healthchecks with `condition: service_healthy` |
| 4 | `init.sql` is never mounted; Postgres has no named volume | Code review | Mount it, add `pgdata` volume |
| 5 | nginx resolves `api` once, so a recreated container with a new IP gives 502 | Code review | `resolver 127.0.0.11` and a variable in `proxy_pass` |
| 6 | `/status` checks no dependency and is not reachable through nginx | Code review | Keep `/status` for liveness, add `/ready`, expose both |

Smaller hardening: lockfile with `npm ci`, non-root container user, graceful shutdown on SIGTERM.

## How this was verified

**With Docker Compose** (`docker compose up --build`): image build, healthchecks and startup order, `/api/users` and `/ready` through nginx, `max_connections = 20` from `init.sql`, a Postgres restart, and recreating the `api` container (nginx resolves the new address).

**Outside Compose** (API, nginx 1.24, Postgres 16 and Redis run directly on Linux):

- Bugs 1 and 2 were reproduced on the original code.
- After the fix: Postgres down and back, SIGTERM, and 2000 requests at concurrency 100 (all 200).

## Monitoring and alerts I would add

| Signal | Alert when |
|---|---|
| nginx 5xx ratio | > 1% for 5 min |
| p99 latency of `/api/` | above the SLO for 5 min |
| `/ready` probe from outside | 3 failures in a row |
| Container restarts | more than 2 in 10 min |
| Postgres connections / `max_connections` | > 80% |
| Redis reachability | down for 5 min (warning only) |
| Host disk, memory, CPU | disk > 80% |

## Preventing this in production

- CI smoke test that runs `docker compose up --wait` and calls `/api/users`. This alone would have caught bug 1.
- Secrets from a secret manager, a non-superuser database role, pinned image digests.
- At least two API instances behind the load balancer, and a managed Postgres with failover.
