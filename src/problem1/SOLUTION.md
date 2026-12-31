# Problem 1: Building Castle In The Cloud

![Architecture](architecture.png)

Source: [`architecture.py`](architecture.py).

## Scope and assumptions

- **In:** sign in, place and cancel spot orders, matching, balances and ledger, realtime market data.
- **Out:** futures, on-chain deposit and withdrawal, KYC.
- One region (`ap-southeast-1`), 3 AZs, tens of trading pairs, 500 requests per second.
- **p99 < 100ms** is measured from the request entering AWS to the order acknowledgement. Match results arrive asynchronously over WebSocket.

## Order flow

1. Order API verifies the JWT and, in one Aurora transaction, reserves funds, stores the order and writes an outbox row. Then it acknowledges.
2. The outbox relay publishes to SQS FIFO with `MessageGroupId` = pair and `MessageDeduplicationId` = order or cancel ID. Queue order is the matching priority.
3. The matching engine consumes each pair in order, matches against its in-memory book, and writes trades and balances in one transaction.
4. After the commit it deletes the message and publishes book and trade events through Valkey to the WebSocket pods.

The queue is not on the acknowledgement path, so it does not count against the 100ms.

## Services, roles and alternatives

| Service | Role | Alternatives considered | Why this one |
|---|---|---|---|
| Route 53, CloudFront, WAF | DNS, TLS, static cache, filtering | Global Accelerator | CloudFront covers static and API in one place |
| S3 | Web app, trade archive | Amplify | Cheap, little to operate |
| Cognito | Sign-in, MFA, JWT | Self-built auth | Less security code to own |
| ALB | REST and WebSocket routing | API Gateway | API Gateway charges per WebSocket message, costly for market data fan-out |
| EKS | All application services | ECS Fargate | Portable, rich tooling for rollout and placement; costs more to operate than ECS |
| SQS FIFO | Ordered order intake | MSK, Kinesis | No brokers or shards to run; enough for this volume. No replay, see below |
| Aurora PostgreSQL | Orders, balances, ledger | DynamoDB | Multi-row transactions and constraints for money |
| ElastiCache (Valkey) | Book snapshot, pub/sub, rate limit | MemoryDB | Data here can be rebuilt, durability is not needed |
| CloudWatch, X-Ray | Metrics, logs, traces | Self-hosted Prometheus and Grafana | Nothing extra to keep available |

## High availability

| Failure | Behaviour |
|---|---|
| Pod or node | Stateless deployments run at least 3 replicas spread across AZs, with PodDisruptionBudgets |
| Matching engine | Primary and standby elect a leader with a Kubernetes Lease. The new primary loads open orders from Aurora, then consumes. Each primary has an epoch number that every write checks, so a stale primary cannot commit |
| Crash between commit and delete | SQS redelivers; the engine sees the order already processed and only deletes the message |
| Failed settlement | Message stays, the engine reloads that pair's book from Aurora and retries |
| Poison message | Alarm and stop that pair. No automatic dead-letter queue: skipping a message would break ordering |
| Outbox relay | Restarted by Kubernetes; unsent rows are still in Aurora. Duplicates are caught by deduplication and the engine check |
| Aurora writer | Failover to a replica in another AZ. Writes fail for the duration and clients retry with an idempotency key |
| Valkey | Market data degrades; order intake and matching continue |
| Region | Not covered. Cross-region backups only; recovery takes hours |

**Without replay:** Aurora is the source of truth. The book is rebuilt from open orders, not from the queue.

## Meeting the targets

- Latency budget (targets, to be load tested): edge and ALB 20ms, auth check 5ms, database transaction 30ms, application 10ms. The rest is headroom.
- SQS FIFO allows 300 unbatched messages per second by default, so **high-throughput mode is required** (deduplication scope and throughput limit per message group).
- Within one pair, processing is sequential. A very active pair is the first bottleneck: receive in batches of 10 and commit per batch.

## Cost

- Three AZs, small Graviton nodes, Savings Plans for the baseline, Spot only for stateless extras (never the engine or relay).
- Fixed costs dominate at 500 req/s: EKS control plane, Aurora instances, NAT gateways. SQS is pay per request, with no idle brokers.

## Scaling plan

| Trigger | Step |
|---|---|
| More traffic | HPA for pods, Karpenter for nodes |
| Database reads | Aurora read replicas for history and queries |
| Hot pairs | Dedicated engine and queue per group of pairs |
| Database writes | Larger writer, then shard the ledger by user. This needs a new settlement design, since a trade can cross shards |
| Need replay, or many independent consumers | Move to MSK |
| Global users or regional recovery | Aurora Global Database, warm standby in a second region |

## Not verified

This is a design. Nothing is deployed or load tested. Latency figures are budgets, not measurements.
