# Hosting on AWS

## Quickest way: AWS CloudShell (no access keys)

1. Sign in to the AWS console and open **CloudShell** (the `>_` icon at the top, region **Europe (Ireland)**).
2. Paste one line, with your email for budget alerts:

```bash
curl -fsSL https://raw.githubusercontent.com/kubradogmus/offerbound/main/infra/cloudshell.sh | BUDGET_EMAIL=you@example.com bash
```

3. It prints three lines (`AWS_DEPLOY_ROLE_ARN`, `SITE_BUCKET`, `CF_DISTRIBUTION_ID`). Add them as **repository variables** in GitHub (Settings → Secrets and variables → Actions → Variables). They are not secrets.
4. Run the **Deploy site to AWS** workflow once (Actions tab), or push to `main`. Tests run first; the site is uploaded only if they pass.

Terraform state is kept in an encrypted, versioned S3 bucket (`offerbound-tfstate-<account>`) with locking, so you can run the script again from anywhere.

# Deploying to AWS (phase 0: static site)

What this creates in `eu-west-1`:
- a private, encrypted, versioned S3 bucket for the site
- CloudFront in front of it: HTTPS, caching, security headers; only CloudFront can read the bucket
- an IAM role GitHub Actions assumes with OIDC, so no AWS keys are stored in GitHub; it can only upload to this bucket and refresh this distribution
- a monthly budget alert

## Steps
```bash
cd infra
cp terraform.tfvars.example terraform.tfvars   # set budget_email and github_repo
terraform init
terraform plan        # read it: about 12 resources to add, nothing to change or destroy
terraform apply
terraform output
```
In GitHub: repository Settings → Secrets and variables → Actions → **Variables**, add
`AWS_DEPLOY_ROLE_ARN`, `SITE_BUCKET`, `CF_DISTRIBUTION_ID` from the outputs.
Then run the "Deploy site to AWS" workflow once (Actions tab → Run workflow). Every push to `main` that changes `index.html` deploys again.

If `terraform apply` says the GitHub OIDC provider already exists, import it:
`terraform import aws_iam_openid_connect_provider.github arn:aws:iam::<account-id>:oidc-provider/token.actions.githubusercontent.com`

To remove everything: `terraform destroy`.

## What runs where
Outside Claude the page saves to the browser, reads questions aloud with the browser voice and transcribes with the browser's speech recognition. Account sync, Claude-powered STAR conversion and translation, and the Gmail scan come with the next phases (Cognito, API Gateway + Lambda, DynamoDB, Bedrock, SES inbound).
