output "site_url" {
  description = "Public address of the site."
  value       = "https://${aws_cloudfront_distribution.site.domain_name}"
}

output "bucket_name" {
  description = "Put this in the GitHub repository variable SITE_BUCKET."
  value       = aws_s3_bucket.site.bucket
}

output "distribution_id" {
  description = "Put this in the GitHub repository variable CF_DISTRIBUTION_ID."
  value       = aws_cloudfront_distribution.site.id
}

output "deploy_role_arn" {
  description = "Put this in the GitHub repository variable AWS_DEPLOY_ROLE_ARN."
  value       = aws_iam_role.deploy.arn
}
