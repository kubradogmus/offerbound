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

output "agent_bucket" {
  description = "Private bucket for the agent's profile, CVs and reports."
  value       = aws_s3_bucket.agent.bucket
}

output "agent_ecr_repository" {
  description = "Put this in the GitHub repository variable AGENT_ECR_REPOSITORY."
  value       = aws_ecr_repository.agent.repository_url
}

output "agent_secret_id" {
  description = "Secrets Manager secret that holds the Anthropic API key."
  value       = aws_secretsmanager_secret.anthropic.name
}

output "agent_run_command" {
  description = "Start one run by hand (agent/setup.sh uses this)."
  value       = join(" ", [
    "aws ecs run-task --cluster ${aws_ecs_cluster.agent.name} --launch-type FARGATE",
    "--task-definition ${aws_ecs_task_definition.agent.family}",
    "--network-configuration 'awsvpcConfiguration={subnets=[${join(",", data.aws_subnets.default.ids)}],securityGroups=[${aws_security_group.agent.id}],assignPublicIp=ENABLED}'",
  ])
}
