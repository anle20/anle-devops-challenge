# Problem 5: Fortify The Castle

This takes the [Problem 1 design](../problem1/SOLUTION.md) and secures it. Numbers in red mark where the design changed.

![Secured architecture](architecture-security.png)

## What matters most

In order: **customer funds and balances**, account takeover, customer data, availability. An exchange is a direct financial target, so anything that can move or forge a balance comes first.

## Would not ship without

| # | Change | Protects against |
|---|---|---|
| 2 | ALB security group allows only the CloudFront origin-facing prefix list, and requires a secret header set by CloudFront. HTTPS with ACM | Bypassing WAF by calling the ALB directly. The prefix list alone would admit any CloudFront distribution |
| 3 | Aurora and Valkey accept connections only from app node security groups. TLS in transit, KMS at rest, Valkey authentication | Direct database access, traffic sniffing, leaked snapshots |
| 4 | One IAM role per workload through EKS Pod Identity; pods cannot reach the node's instance metadata | One compromised pod gaining every permission |
| 5 | Database credentials in Secrets Manager with rotation; nothing in Git or images | Leaked long-lived credentials |
| 6 | Private EKS API endpoint, reached through VPN or SSM; access entries with RBAC; no SSH | Cluster takeover from the internet |
| - | Every request is authorized against the caller's own account; balance changes are append-only ledger entries written in a transaction | Reading or moving another user's funds; untraceable changes |
| 7 | CloudTrail to an S3 bucket with Object Lock, in a separate log account | An attacker erasing evidence |

## Soon after launch

| # | Change | Protects against |
|---|---|---|
| 1 | WAF managed rule groups and rate-based rules | Common web attacks, credential stuffing, request floods |
| 8 | Cognito MFA, required for trading | Account takeover with a stolen password |
| 7 | GuardDuty including EKS protection, with alerts to on-call | Compromise going unnoticed |
| 9 | Endpoint policies limited to our own resources | Copying data to an outside AWS account through the endpoints |
| - | ECR image scanning, deploy by digest, Kubernetes NetworkPolicy, VPC Flow Logs | Vulnerable images, lateral movement, blind spots in investigations |

If I had to launch in a hurry, 1 and 8 are the first two I would pull forward.

## Deferred, with the trade-off

| Left out | Why acceptable for now | Revisit when |
|---|---|---|
| Service mesh mTLS between pods | NetworkPolicy and private subnets limit reach; a mesh is a lot to operate | Compliance requires it, or more teams share the cluster |
| Shield Advanced | Shield Standard, CloudFront and rate limits cover basic DDoS; Advanced has a high fixed fee | Attacks occur, or volume justifies the cost |
| Egress filtering (Network Firewall) | Cost and rule maintenance; GuardDuty flags known bad destinations | Before holding significant funds, or after any incident |
| Full landing zone (Control Tower, shared services and network accounts) | Five accounts are enough at this size and can be set up by hand or with Terraform | More teams, or many accounts to create |

## Account structure

![AWS Organizations layout](organization.png)

An account is the strongest isolation boundary AWS offers, so production, logs and security tooling are separated.

| Account | Holds | Why separate |
|---|---|---|
| Management | Organizations, billing, IAM Identity Center | No workloads: service control policies do not apply to it |
| Log archive | CloudTrail and VPC Flow Logs in S3 with Object Lock | Compromising production must not allow deleting the evidence |
| Security | GuardDuty, Security Hub | One place for findings, managed outside the workloads |
| Production | The Problem 1 platform | Limits the blast radius |
| Non-production | Dev and staging | Experiments cannot touch real funds or data |

**Service control policies** set the maximum permissions of member accounts; they grant nothing by themselves.

- Deny stopping or deleting CloudTrail, and disabling GuardDuty.
- Deny leaving the organization.
- Deny regions we do not use, with exemptions for global services. `us-east-1` stays allowed for CloudFront certificates and WAF.
- Deny root user actions in member accounts.

**Access:** people sign in through IAM Identity Center with MFA and get temporary credentials. No IAM users. Production access is read-only by default.

A shared services account (ECR, CI/CD) can be added when more teams need it.

## Accepted as it stands

- **Single region:** a region outage stops trading. Backups are copied cross-region, encrypted.
- **Spot nodes:** an availability risk, not a security one; the order path stays On-Demand.
- **Public ALB:** restricted by change 2. A private ALB with CloudFront VPC origins is the alternative to evaluate.
- **NAT egress is open:** see egress filtering above.

## Facts I would need

| Question | How I would get it | Assumed meanwhile |
|---|---|---|
| Which regulator and compliance standard apply? | Legal and compliance team | No certification needed at launch; keep audit logs 1 year |
| Do we hold crypto private keys? | Product and founders | No. Custody is out of scope and would need its own design |
| Is there a data residency rule? | Legal | Data may stay in Singapore |
| What personal data is stored? | Data inventory with developers | Email and account identifiers only, no KYC documents |
| Who is on call for alerts? | Engineering lead | A small rota exists |

## Not verified

This is a design. None of these controls has been deployed or tested. Before launch I would run an external penetration test.
