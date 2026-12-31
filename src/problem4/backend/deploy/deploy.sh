#!/usr/bin/env bash
# Runs on the EC2 instance (through SSM). Usage: deploy.sh <ecr-image>:<git-sha>
set -euo pipefail

IMAGE=$1
SHA=${IMAGE##*:}
REGISTRY=${IMAGE%%/*}
HEALTH_URL=${HEALTH_URL:-http://127.0.0.1:3000/healthz}
ENV_FILE=${ENV_FILE:-/etc/backend.env}
RETRIES=${RETRIES:-30}

# TARGET_GROUP_ARN comes from the instance's env file; empty means no load balancer
TARGET_GROUP_ARN=""
if [ -f "$ENV_FILE" ]; then
  TARGET_GROUP_ARN=$(sed -n 's/^TARGET_GROUP_ARN=//p' "$ENV_FILE")
fi

previous=$(docker inspect -f '{{.Config.Image}}' backend 2>/dev/null || true)

# pull before leaving the load balancer, so a bad image never costs capacity
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
docker pull "$IMAGE"

lb() { # lb <register|deregister> <waiter>
  [ -n "$TARGET_GROUP_ARN" ] || return 0
  local token id
  token=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
  id=$(curl -fsS -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/instance-id)
  aws elbv2 "$1-targets" --target-group-arn "$TARGET_GROUP_ARN" --targets "Id=$id"
  aws elbv2 wait "$2" --target-group-arn "$TARGET_GROUP_ARN" --targets "Id=$id"
}

activate() { # activate <image>: replace the container, check the running version
  local body args=(-d --name backend --restart unless-stopped -p 3000:3000 --log-opt max-size=50m --log-opt max-file=3)
  if [ -f "$ENV_FILE" ]; then args+=(--env-file "$ENV_FILE"); fi
  docker rm -f backend >/dev/null 2>&1 || true
  docker run "${args[@]}" "$1" || return 1
  for _ in $(seq "$RETRIES"); do
    body=$(curl -fsS --max-time 2 "$HEALTH_URL") || body=""
    if [[ $body == *"\"version\":\"${1##*:}\""* ]]; then
      return 0
    fi
    sleep 2
  done
  return 1
}

lb deregister target-deregistered

if activate "$IMAGE"; then
  lb register target-in-service
  echo "deployed $SHA"
  docker image prune -af --filter until=168h >/dev/null || true
  exit 0
fi

echo "health check failed for $SHA" >&2
if [ -n "$previous" ] && activate "$previous"; then
  lb register target-in-service
  echo "rolled back to ${previous##*:}" >&2
fi
exit 1
