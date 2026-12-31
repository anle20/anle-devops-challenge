#!/usr/bin/env bash
# Runs on the EC2 instance (through SSM). Usage: deploy.sh <git-sha> <artifact-bucket>
set -euo pipefail

SHA=$1
BUCKET=$2
APP_DIR=${APP_DIR:-/opt/backend}
HEALTH_URL=${HEALTH_URL:-http://127.0.0.1:3000/healthz}
ENV_FILE=${ENV_FILE:-/etc/backend.env}
RETRIES=${RETRIES:-30}

# TARGET_GROUP_ARN comes from the instance's env file; empty means no load balancer
TARGET_GROUP_ARN=""
if [ -f "$ENV_FILE" ]; then
  TARGET_GROUP_ARN=$(sed -n 's/^TARGET_GROUP_ARN=//p' "$ENV_FILE")
fi

release="$APP_DIR/releases/$SHA"
previous=""
if [ -L "$APP_DIR/current" ]; then previous=$(readlink -f "$APP_DIR/current"); fi

mkdir -p "$release"
aws s3 cp "s3://$BUCKET/backend/$SHA/app.tgz" - | tar -xzf - -C "$release"

lb() { # lb <register|deregister> <waiter>
  [ -n "$TARGET_GROUP_ARN" ] || return 0
  local token id
  token=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
  id=$(curl -fsS -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/instance-id)
  aws elbv2 "$1-targets" --target-group-arn "$TARGET_GROUP_ARN" --targets "Id=$id"
  aws elbv2 wait "$2" --target-group-arn "$TARGET_GROUP_ARN" --targets "Id=$id"
}

activate() { # activate <release-dir>: switch symlink, restart, check the running version
  ln -sfn "$1" "$APP_DIR/current" || return 1
  systemctl restart backend || return 1
  local body
  for _ in $(seq "$RETRIES"); do
    body=$(curl -fsS --max-time 2 "$HEALTH_URL") || body=""
    if [[ $body == *"\"version\":\"$(basename "$1")\""* ]]; then
      return 0
    fi
    sleep 2
  done
  return 1
}

lb deregister target-deregistered

if activate "$release"; then
  lb register target-in-service
  echo "deployed $SHA"
  # keep the 5 newest releases, never the live or the previous one
  find "$APP_DIR/releases" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn |
    awk 'NR>5 {print $2}' | { grep -vxF -e "$release" -e "${previous:-none}" || true; } | xargs -r rm -rf
  exit 0
fi

echo "health check failed for $SHA" >&2
if [ -n "$previous" ] && activate "$previous"; then
  lb register target-in-service
  echo "rolled back to $(basename "$previous")" >&2
fi
exit 1
