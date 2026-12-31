# Problem 1: Building Castle In The Cloud

![Architecture](architecture.png)

Source: [`architecture.py`](architecture.py).

## Scope and assumptions

- **In:** sign in, place and cancel spot orders, matching, balances and ledger, realtime market data.
- **Out:** futures, on-chain deposit and withdrawal, KYC.
- One region (`ap-southeast-1`), 3 AZs, tens of trading pairs, 500 requests per second.
- **p99 < 100ms** is measured from the request entering AWS to the order acknowledgement. Match results arrive asynchronously over WebSocket.

## Network layout

| Tier | Per zone | Contents | Route out |
|---|---|---|---|
| Public subnet `/24` | a, b, c | ALB, NAT Gateway | Internet Gateway |
| Private app subnet `/20` | a, b, c | EKS worker nodes | NAT Gateway in the same zone |
| Private data subnet `/24` | a, b, c | Aurora, ElastiCache | None |

- Only the ALB and NAT Gateways are in public subnets. Databases accept connections from the node security group only.
- One NAT Gateway per zone, so losing a zone does not cut egress for the others. A single NAT is cheaper but is a single point of failure.
- VPC endpoints for S3, SQS, ECR, Secrets Manager and CloudWatch keep AWS traffic off the NAT and reduce its data cost.
- App subnets are `/20` because every pod takes a VPC IP address.

## Compute and scaling

- A small managed node group runs Karpenter and cluster add-ons, because Karpenter cannot run only on nodes it creates itself.
- Karpenter creates nodes when pods are pending and consolidates them when load drops. It picks instance types from a pool, spread over 3 zones.
- On-Demand for the order path, Spot for workloads that can be interrupted.
- HPA scales pods, Karpenter scales nodes. Topology spread constraints and PodDisruptionBudgets keep replicas across zones.

## Order flow

1. The API verifies the token and reserves funds in Aurora.
2. It sends the order to SQS FIFO, grouped by trading pair to keep order, then acknowledges. If sending fails, it releases the funds and returns an error.
3. A matching service consumes the queue, writes trades and balances to Aurora, and publishes updates through Valkey to WebSocket clients.

A reconciliation job releases funds for orders that were reserved but never reached the queue.

## Services, roles and alternatives

| Service | Role | Alternatives considered | Why this one |
|---|---|---|---|
| Route 53, CloudFront, WAF | DNS, TLS, static cache, filtering | Global Accelerator | CloudFront covers static and API in one place |
| S3 | Web app, trade archive | Amplify | Cheap, little to operate |
| Cognito | Sign-in, MFA, JWT | Self-built auth | Less security code to own |
| ALB | REST and WebSocket routing | API Gateway | API Gateway charges per WebSocket message, costly for market data fan-out |
| EKS with Karpenter | Application services, node scaling | ECS Fargate | Portable, and Karpenter gives fast, cost-aware node scaling; costs more to operate than ECS. Cluster Autoscaler was the other option, tied to fixed node groups |
| SQS FIFO | Ordered order intake | MSK, Kinesis | No brokers or shards to run; enough for this volume. No replay, see below |
| Aurora PostgreSQL | Orders, balances, ledger | DynamoDB | Multi-row transactions and constraints for money |
| ElastiCache (Valkey) | Book snapshot, pub/sub, rate limit | MemoryDB | Data here can be rebuilt, durability is not needed |
| CloudWatch, X-Ray | Metrics, logs, traces | Self-hosted Prometheus and Grafana | Nothing extra to keep available |

## High availability

| Failure | Behaviour |
|---|---|
| Pod | Kubernetes restarts it; other replicas keep serving |
| Node | Pods are rescheduled, Karpenter adds capacity |
| Availability Zone | ALB stops sending traffic there; nodes are recreated in the other two |
| Spot interruption | Karpenter drains the node on the interruption notice and replaces it |
| Aurora writer | A reader in another zone is promoted; writes fail briefly and clients retry with an idempotency key |
| Valkey primary | A replica is promoted; market data is briefly stale |
| Matching service | Restarted; it reloads open orders from Aurora, and unacknowledged messages are redelivered and ignored if already processed |
| Region | Not covered. Cross-region backups only; recovery takes hours |

The matching service runs one active instance per pair, so it has a short pause on failover.

## Meeting the targets

- Latency budget (targets, to be load tested): edge and ALB 20ms, auth check 5ms, database transaction 30ms, queue send 20ms, application 10ms. The rest is headroom.
- SQS FIFO allows 300 unbatched messages per second by default, so **high-throughput mode is required** (deduplication scope and throughput limit per message group).
- Within one pair, processing is sequential. A very active pair is the first bottleneck: receive messages in batches.

## Cost

- Three AZs, small Graviton nodes, Savings Plans for the baseline, Spot only for stateless extras (never the order path).
- Fixed costs dominate at 500 req/s: EKS control plane, Aurora instances, NAT gateways. SQS is pay per request, with no idle brokers.

## Scaling plan

| Trigger | Step |
|---|---|
| More traffic | HPA for pods, Karpenter for nodes, raise NodePool limits |
| Database reads | Aurora read replicas for history and queries |
| Hot pairs | Dedicated matching instance and queue per group of pairs |
| Database writes | Larger writer, then shard the ledger by user. This needs a new settlement design, since a trade can cross shards |
| Need replay, or many independent consumers | Move to MSK |
| Global users or regional recovery | Aurora Global Database, warm standby in a second region |

## Not verified

This is a design. Nothing is deployed or load tested. Latency figures are budgets, not measurements.
