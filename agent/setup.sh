#!/usr/bin/env bash
# Give the daily agent its private files and the Anthropic API key, then start one practice run.
# Run it after infra/cloudshell.sh, from a terminal where the AWS CLI is signed in to the same account.
#
#   bash setup.sh <private-folder> [--submit]
#
# <private-folder> holds:  config/profile.json   config/applied_seed.json (optional)
#                          config/watchlist.yaml (optional)   cv/<Name>.pdf (the files named in profile.json)
# Nothing in it is ever committed to git: it goes straight to your own private bucket.
set -euo pipefail
DIR="${1:?usage: bash setup.sh <private-folder> [--submit]}"
FIRST_RUN_SUBMITS="${2:-}"
REGION="${AWS_REGION:-eu-west-1}"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="offerbound-agent-${ACCOUNT}"
SECRET="offerbound/anthropic-api-key"
say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

say "1/4 Checking the agent's bucket in account ${ACCOUNT}"
aws s3api head-bucket --bucket "$BUCKET" --region "$REGION" \
  || { echo "Bucket $BUCKET not found: run infra/cloudshell.sh first."; exit 1; }

say "2/4 Uploading your profile, duplicate list and CVs (private bucket, encrypted)"
[ -f "$DIR/config/profile.json" ] || { echo "Missing $DIR/config/profile.json"; exit 1; }
python3 -c "import json,sys; json.load(open(sys.argv[1]))" "$DIR/config/profile.json"
for f in profile.json applied_seed.json watchlist.yaml; do
  [ -f "$DIR/config/$f" ] && aws s3 cp --only-show-errors --sse AES256 "$DIR/config/$f" "s3://$BUCKET/config/$f" && echo "config/$f"
done
for f in "$DIR"/cv/*.pdf; do
  [ -f "$f" ] && aws s3 cp --only-show-errors --sse AES256 "$f" "s3://$BUCKET/cv/$(basename "$f")" && echo "cv/$(basename "$f")"
done

say "3/4 Anthropic API key (console.anthropic.com > API keys). It is typed here, stored only in AWS Secrets Manager."
if aws secretsmanager get-secret-value --secret-id "$SECRET" --region "$REGION" >/dev/null 2>&1; then
  read -r -p "A key is already stored. Replace it? [y/N] " yn
else
  yn=y
fi
if [[ "$yn" =~ ^[Yy] ]]; then
  read -r -s -p "Paste the key (input hidden) and press Enter: " KEY; echo
  [ -n "$KEY" ] || { echo "No key given"; exit 1; }
  aws secretsmanager put-secret-value --secret-id "$SECRET" --secret-string "$KEY" --region "$REGION" >/dev/null
  unset KEY
  echo "stored"
fi

say "4/4 Starting one practice run now"
SUBNETS="$(aws ec2 describe-subnets --region "$REGION" --filters Name=default-for-az,Values=true --query 'Subnets[].SubnetId' --output text | tr '\t' ',')"
SG="$(aws ec2 describe-security-groups --region "$REGION" --filters Name=group-name,Values=offerbound-agent --query 'SecurityGroups[0].GroupId' --output text)"
if [ "$FIRST_RUN_SUBMITS" = "--submit" ]; then OVR='{"containerOverrides":[]}'
else OVR='{"containerOverrides":[{"name":"agent","command":["--no-submit","--limit","5"]}]}'; fi
aws ecs run-task --region "$REGION" --cluster offerbound-agent --launch-type FARGATE \
  --task-definition offerbound-agent --overrides "$OVR" \
  --network-configuration "awsvpcConfiguration={subnets=[${SUBNETS}],securityGroups=[${SG}],assignPublicIp=ENABLED}" \
  --query 'tasks[0].taskArn' --output text

cat <<MSG

Done.
- Check your inbox for an "Amazon Web Services – Email Address Verification Request" and click the link once,
  otherwise the daily report email cannot be sent.
- The practice run fills up to 5 forms without submitting. In about 10 minutes the report is in
  s3://$BUCKET/runs/ (and in your inbox once the address is verified); screenshots are in runs/<date>/shots/.
- From tomorrow it runs every day by itself (see agent_schedule in infra/variables.tf).
- Logs: aws logs tail /offerbound/agent --since 1h --region $REGION
MSG
