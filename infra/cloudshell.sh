#!/usr/bin/env bash
# Set up Offerbound's AWS hosting from AWS CloudShell (already signed in: no access keys needed),
# or from a Mac/Linux terminal where the AWS CLI is already configured.
#
#   curl -fsSL https://raw.githubusercontent.com/kubradogmus/offerbound/main/infra/cloudshell.sh | BUDGET_EMAIL=you@example.com bash
#
# Creates: a private S3 bucket + CloudFront (HTTPS, security headers), a deploy role that only
# GitHub Actions on this repo's main branch can use, a monthly budget alert, and an encrypted
# S3 bucket for Terraform's state. Safe to run again: it only changes what differs.
set -euo pipefail

REGION="${REGION:-eu-west-1}"
REPO="${REPO:-kubradogmus/offerbound}"
TF_VERSION="1.10.5"
: "${BUDGET_EMAIL:?Set BUDGET_EMAIL to the address that should get budget alerts}"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

say "1/5 Checking your AWS account"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
echo "Account ${ACCOUNT}, region ${REGION}"

say "2/5 Installing Terraform ${TF_VERSION}"
mkdir -p "$HOME/bin"; export PATH="$HOME/bin:$PATH"
if ! terraform version 2>/dev/null | grep -q "v${TF_VERSION}"; then
  case "$(uname -m)" in aarch64|arm64) ARCH=arm64 ;; *) ARCH=amd64 ;; esac
  case "$(uname -s)" in Darwin) OS=darwin ;; *) OS=linux ;; esac   # CloudShell is Linux; this also runs on a Mac
  curl -fsSLo /tmp/tf.zip "https://releases.hashicorp.com/terraform/${TF_VERSION}/terraform_${TF_VERSION}_${OS}_${ARCH}.zip"
  unzip -oq /tmp/tf.zip -d "$HOME/bin" && rm /tmp/tf.zip
fi
terraform version | head -1

say "3/5 State bucket for Terraform"
STATE="offerbound-tfstate-${ACCOUNT}"
if ! aws s3api head-bucket --bucket "$STATE" 2>/dev/null; then
  aws s3api create-bucket --bucket "$STATE" --region "$REGION" --create-bucket-configuration "LocationConstraint=${REGION}" >/dev/null
fi
aws s3api put-public-access-block --bucket "$STATE" --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$STATE" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$STATE" --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
echo "$STATE"

say "4/5 Getting the code"
if [ -d "$HOME/offerbound/.git" ]; then git -C "$HOME/offerbound" pull -q; else git clone -q "https://github.com/${REPO}.git" "$HOME/offerbound"; fi
cd "$HOME/offerbound/infra"

# An account can have only one GitHub OIDC provider: reuse it if it already exists.
OIDC_ARN="$(aws iam list-open-id-connect-providers --query "OpenIDConnectProviderList[?ends_with(Arn, 'token.actions.githubusercontent.com')].Arn | [0]" --output text)"
[ "$OIDC_ARN" = "None" ] && OIDC_ARN=""

terraform init -input=false -reconfigure \
  -backend-config="bucket=${STATE}" -backend-config="key=offerbound/site.tfstate" -backend-config="region=${REGION}" >/dev/null

# If this Terraform state created the provider itself, keep managing it here: passing its ARN in
# as "existing" would make Terraform delete it, and GitHub deploys would then fail to sign in.
if terraform state list 2>/dev/null | grep -q '^aws_iam_openid_connect_provider.github'; then OIDC_ARN=""; fi

say "5/5 Creating the site (this shows the plan, then applies it)"
terraform apply -input=false -auto-approve \
  -var "region=${REGION}" -var "github_repo=${REPO}" -var "budget_email=${BUDGET_EMAIL}" \
  -var "github_oidc_provider_arn=${OIDC_ARN}"

say "Done. Copy these lines back to Claude (they are not secrets):"
echo "AWS_DEPLOY_ROLE_ARN=$(terraform output -raw deploy_role_arn)"
echo "SITE_BUCKET=$(terraform output -raw bucket_name)"
echo "CF_DISTRIBUTION_ID=$(terraform output -raw distribution_id)"
echo "AGENT_ECR_REPOSITORY=$(terraform output -raw agent_ecr_repository)"
echo
echo "Site address (live after the first deploy): $(terraform output -raw site_url)"
