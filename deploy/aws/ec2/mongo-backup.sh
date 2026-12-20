#!/usr/bin/env bash
# Nightly MongoDB backup from the EC2 box to S3. Credentials come from the instance role
# (iam/ec2-backup-policy.json): no access keys live on the server.
#   crontab: 30 2 * * * /opt/yatra/deploy/aws/ec2/mongo-backup.sh >> /var/log/yatra-backup.log 2>&1
set -euo pipefail

BUCKET="${BACKUP_BUCKET:?set BACKUP_BUCKET}"
COMPOSE_DIR="${COMPOSE_DIR:-/opt/yatra}"
STAMP="$(date -u +%Y-%m-%dT%H%MZ)"

cd "$COMPOSE_DIR"
# Stream the dump straight to S3; nothing large is written to the instance's disk.
docker compose exec -T mongo mongodump --archive --gzip --db yatra_ai \
  | aws s3 cp - "s3://${BUCKET}/backups/yatra_ai-${STAMP}.archive.gz"
echo "${STAMP} backup ok"
