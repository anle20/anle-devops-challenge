# Problem 4: Ship It Twice

Workflows are in `src/problem4/.github/workflows/`, following the challenge template. GitHub only runs workflows from the repository root, so they do not run from here. Their paths already assume the root location. To run them:

```bash
mkdir -p .github/workflows && cp src/problem4/.github/workflows/*.yml .github/workflows/
```

The apps here are minimal stand-ins so the pipelines have something real to test and package.

## Assumptions

| Assumption | Why |
|---|---|
| Trunk-based: PRs into `main`, `main` is deployable | Smallest process that still gives review before release |
| Two environments, `staging` and `production` | Production needs an approval, staging does not |
| Backend: a container on EC2 instances behind an ALB, tagged `App=backend-<env>`, with SSM agent, Docker, AWS CLI and `curl` installed | Provisioning belongs to IaC or an AMI, not to a release pipeline |
| Frontend: private S3 bucket behind CloudFront | S3 website hosting alone has no HTTPS |
| One ECR repository (immutable tags) for the backend image and one versioned artifact bucket for the frontend, both readable by every environment | Build once, promote the same artifact |

## How it works

```
PR          : test + checks
push main   : test + checks -> build (image scan for backend) -> publish by commit SHA -> staging -> approval -> production
manual run  : with a SHA: skip the build, redeploy that artifact to staging, then production
```

`checks.yml` is shared by both pipelines. Publishing is blocked if any check fails.

| Job | Tool | Fails on |
|---|---|---|
| lint | ESLint, ShellCheck, actionlint | Any lint error |
| secrets | Gitleaks over the full history | Any secret found |
| trivy | Trivy filesystem scan: dependencies, secrets, misconfiguration | HIGH or CRITICAL with a fix available |

Gitleaks, Trivy and actionlint are downloaded as pinned versions and verified by SHA-256, without third-party actions. Trivy's action tags and releases were compromised in March 2026 ([advisory](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)). The cost is that versions and checksums are updated by hand.

- **Build once:** an artifact is published once per SHA and never overwritten. Frontend settings are written to `config.json` at deploy time, so staging and production get the same build.
- **Backend image:** built, scanned with `trivy image`, started and health-checked before it can be pushed. PRs run the same steps without pushing. The image drops npm and runs as a non-root user.
- **No stored keys:** GitHub OIDC assumes a role. Actions are pinned to commit SHAs.
- **Backend deploy:** SSM Run Command, one instance at a time, no SSH. Each instance pulls the image, leaves the load balancer, replaces the container, checks that `/healthz` reports the new SHA, then re-registers. On failure it starts the previous image and the rollout stops.
- **Frontend:** hashed assets first (cached for a year), then `index.html`, then invalidation and a smoke test. Old assets stay for open tabs.
- **One deploy per environment at a time**, never cancelled halfway.

## Setup

AWS jobs are skipped until `BUILD_ROLE_ARN` is set.

| Level | Variables |
|---|---|
| Repository | `AWS_REGION`, `BUILD_ROLE_ARN`, `ECR_REPOSITORY_URI` (backend), `ARTIFACT_BUCKET` (frontend) |
| Environment (backend) | `DEPLOY_ROLE_ARN`, `APP_URL` |
| Environment (frontend) | `DEPLOY_ROLE_ARN`, `APP_URL`, `SITE_BUCKET`, `DISTRIBUTION_ID`, `API_URL` |

Both pipelines share the environment names, so `APP_URL` and `DEPLOY_ROLE_ARN` collide if both live in one repository. With a real account I would split the environments (`backend-staging`, `frontend-staging`, ...) or the repositories.

- GitHub: protect `main` (PR, review, `test` check), add required reviewers to `production`.
- IAM trust: build role limited to `repo:<owner>/<repo>:ref:refs/heads/main`, deploy roles to `repo:<owner>/<repo>:environment:<name>`.
- IAM permissions: build role pushes to ECR and writes to the artifact bucket. Deploy roles get `ssm:SendCommand` on tagged instances and `ssm:ListCommand*`, or S3 and CloudFront invalidation.
- Instance profile: SSM core, ECR pull, ELB register, deregister and describe target health.
- `/etc/backend.env`: `TARGET_GROUP_ARN`, `CORS_ORIGIN`.

## What I verified, and what I did not

- ESLint, `actionlint`, `shellcheck` and unit tests pass. Gitleaks finds no leaks in the history.
- Trivy secret and misconfiguration scans pass. Its vulnerability scan could not run locally (database download blocked); `npm audit` reports 0 vulnerabilities.
- `deploy.sh` was run with stubbed `aws`, `docker` and `curl`: success, failed health check with rollback, redeploy of an older tag.
- The Docker image has not been built locally (base image pull blocked). The pipeline builds it on every PR.
- Nothing has run against AWS. SSM, ALB, S3, CloudFront and OIDC steps are untested.

## Deliberately left out

| Left out | Trade-off |
|---|---|
| Terraform for the infrastructure | Out of scope, listed as assumptions instead |
| Blue/green or Auto Scaling instance refresh | Rolling in place is simpler. New instances from an ASG would need user data that pulls the current SHA |
| Fleet-wide rollback | A failure on instance N leaves earlier ones on the new version: redeploy the old SHA |
| Database migrations | No database here. They would be a separate, backward-compatible step |
| SAST, scheduled rescans, image signing | I would add CodeQL, Dependabot, a nightly scan of the deployed image and cosign |
| Base image pinned by digest | The tag takes OS fixes on each build, at the cost of exact reproducibility |
