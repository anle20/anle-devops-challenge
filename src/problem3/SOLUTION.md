# Problem 3: Debugging issues within system

## Problems, diagnosis and fixes

| # | Problem | How I found it | Fix |
|---|---|---|---|
| 1 | nginx proxies to `api:3001`, the API listens on `3000`: every `/api/` call returns 502 | `curl` returns 502; nginx error log shows `connect() failed (111: Connection refused)` | Proxy to `:3000` |
| 2 | API crashes when Postgres restarts while a client is idle in the pool | Restarted Postgres; process exited with `Unhandled 'error' event` | `pool.on("error")`, `restart: unless-stopped` |
| 3 | A Redis outage fails `/api/users` after about 9.5s, although Redis only stores `last_call` | Stopped Redis; got 500 `Reached the max retries per request limit` | Best-effort write, 1 retry, 500ms command timeout |
| 4 | Client is not released if the query throws, so the pool leaks until it hangs | Code review | `pool.query()` |
| 5 | No connect or query timeout, so requests can wait forever | Code review | 2s connect, 3s query and statement timeouts; nginx proxy timeouts |
| 6 | `depends_on` only waits for container start, not readiness | Code review | Healthchecks with `condition: service_healthy` |
| 7 | `init.sql` is never mounted; Postgres has no named volume | Code review | Mount it, add `pgdata` volume |
| 8 | nginx resolves `api` once, so a recreated container with a new IP gives 502 | Code review | `resolver 127.0.0.11` and a variable in `proxy_pass` |
| 9 | `/status` checks no dependency and is not reachable through nginx | Code review | Keep `/status` for liveness, add `/ready`, expose both |

Smaller hardening: lockfile with `npm ci`, non-root container user, graceful shutdown on SIGTERM, database errors no longer returned to clients.

**Connection budget:** `init.sql` sets `max_connections = 20`, 3 of which are reserved for superusers. One API instance uses at most 10. Running a second instance needs a smaller `DB_POOL_MAX` or PgBouncer.

## How this was verified

**With Docker Compose** (`docker compose up --build`): image build, healthchecks and startup order, `/api/users` and `/ready` through nginx, `max_connections = 20` from `init.sql`, a Postgres restart, and recreating the `api` container (nginx resolves the new address).

**Outside Compose** (API, nginx 1.24, Postgres 16 and Redis run directly on Linux):

- Bugs 1, 2 and 3 were reproduced on the original code.
- After the fix: Postgres down and back, Redis down and back, SIGTERM, and 2000 requests at concurrency 100 (all 200).

## Monitoring and alerts I would add

| Signal | Alert when |
|---|---|
| nginx 5xx ratio | > 1% for 5 min |
| p99 latency of `/api/` | above the SLO for 5 min |
| `/ready` probe from outside | 3 failures in a row |
| Container restarts | more than 2 in 10 min |
| Postgres connections / `max_connections` | > 80% |
| Pool waiting count | > 0 for 5 min |
| Redis reachability | down for 5 min (warning only) |
| Host disk, memory, CPU | disk > 80% |

## Preventing this in production

- CI smoke test that runs `docker compose up --wait` and calls `/api/users`. This alone would have caught bug 1.
- Code review rule: every network call has a timeout, every optional dependency has a failure path.
- Secrets from a secret manager, a non-superuser database role, pinned image digests.
- At least two API instances behind the load balancer, and a managed Postgres with failover.
