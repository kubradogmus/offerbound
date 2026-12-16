# ---------- Daily application agent: runs on Fargate once a day, no computer needed ----------
# Private data (profile, CVs, screenshots, reports) lives only in the agent bucket below.
# The Anthropic API key lives only in Secrets Manager. Nothing personal goes into git.

locals {
  agent_name = "${var.project}-agent"
}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

# --- private bucket: config/profile.json, config/watchlist.yaml, config/applied_seed.json, cv/*.pdf, runs/ ---
resource "aws_s3_bucket" "agent" {
  bucket = "${local.agent_name}-${data.aws_caller_identity.me.account_id}"
}

resource "aws_s3_bucket_public_access_block" "agent" {
  bucket                  = aws_s3_bucket.agent.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "agent" {
  bucket = aws_s3_bucket.agent.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "agent" {
  bucket = aws_s3_bucket.agent.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "agent" {
  bucket = aws_s3_bucket.agent.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "agent" {
  bucket = aws_s3_bucket.agent.id
  rule {
    id     = "old-runs"
    status = "Enabled"
    filter {
      prefix = "runs/"
    }
    expiration {
      days = 90
    }
    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

# --- memory: every job looked at and every application made ---
resource "aws_dynamodb_table" "agent" {
  name         = local.agent_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pk"
  attribute {
    name = "pk"
    type = "S"
  }
  ttl {
    attribute_name = "expires"
    enabled        = true
  }
  point_in_time_recovery {
    enabled = true
  }
}

# --- Anthropic API key: created empty here; agent/setup.sh asks for the value on your own machine ---
resource "aws_secretsmanager_secret" "anthropic" {
  name                    = "${var.project}/anthropic-api-key"
  recovery_window_in_days = 7
}

# --- container image ---
resource "aws_ecr_repository" "agent" {
  name                 = local.agent_name
  image_tag_mutability = "MUTABLE"
  force_delete         = true
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "agent" {
  repository = aws_ecr_repository.agent.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "keep the last 5 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_cloudwatch_log_group" "agent" {
  name              = "/${var.project}/agent"
  retention_in_days = 30
}

resource "aws_ecs_cluster" "agent" {
  name = local.agent_name
}

# --- roles ---
data "aws_iam_policy_document" "ecs_tasks_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "agent_exec" {
  name               = "${local.agent_name}-exec"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

resource "aws_iam_role_policy_attachment" "agent_exec" {
  role       = aws_iam_role.agent_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "agent_task" {
  name               = "${local.agent_name}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

data "aws_iam_policy_document" "agent_task" {
  statement {
    sid       = "Bucket"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.agent.arn, "${aws_s3_bucket.agent.arn}/*"]
  }
  statement {
    sid       = "Memory"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Scan"]
    resources = [aws_dynamodb_table.agent.arn]
  }
  statement {
    sid       = "ApiKey"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.anthropic.arn]
  }
  statement {
    sid       = "Report"
    actions   = ["ses:SendEmail"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "ses:FromAddress"
      values   = [var.budget_email]
    }
  }
}

resource "aws_iam_role_policy" "agent_task" {
  name   = "agent"
  role   = aws_iam_role.agent_task.id
  policy = data.aws_iam_policy_document.agent_task.json
}

# --- task: 1 vCPU / 3 GB is enough for headless Chromium ---
resource "aws_ecs_task_definition" "agent" {
  family                   = local.agent_name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "1024"
  memory                   = "3072"
  execution_role_arn       = aws_iam_role.agent_exec.arn
  task_role_arn            = aws_iam_role.agent_task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([{
    name      = "agent"
    image     = "${aws_ecr_repository.agent.repository_url}:latest"
    essential = true

    environment = [
      { name = "AGENT_BUCKET", value = aws_s3_bucket.agent.bucket },
      { name = "AGENT_TABLE", value = aws_dynamodb_table.agent.name },
      { name = "ANTHROPIC_SECRET_ID", value = aws_secretsmanager_secret.anthropic.arn },
      { name = "AWS_REGION", value = var.region },
      { name = "MAX_APPLY", value = tostring(var.agent_max_apply) },
      { name = "MAX_ASSESS", value = "40" },
    ]

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.agent.name
        awslogs-region        = var.region
        awslogs-stream-prefix = "run"
      }
    }
  }])
}

resource "aws_security_group" "agent" {
  name        = local.agent_name
  description = "Outbound only, for the daily agent task"
  vpc_id      = data.aws_vpc.default.id
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# --- schedule: every day in Dublin time ---
data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "agent_scheduler" {
  name               = "${local.agent_name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_trust.json
}

data "aws_iam_policy_document" "agent_scheduler" {
  statement {
    actions   = ["ecs:RunTask"]
    resources = ["${aws_ecs_task_definition.agent.arn_without_revision}:*"]
  }
  statement {
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.agent_exec.arn, aws_iam_role.agent_task.arn]
  }
}

resource "aws_iam_role_policy" "agent_scheduler" {
  name   = "run-agent"
  role   = aws_iam_role.agent_scheduler.id
  policy = data.aws_iam_policy_document.agent_scheduler.json
}

resource "aws_scheduler_schedule" "agent" {
  name                         = local.agent_name
  schedule_expression          = var.agent_schedule
  schedule_expression_timezone = "Europe/Dublin"
  state                        = var.agent_enabled ? "ENABLED" : "DISABLED"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_ecs_cluster.agent.arn
    role_arn = aws_iam_role.agent_scheduler.arn
    ecs_parameters {
      task_definition_arn = aws_ecs_task_definition.agent.arn
      launch_type         = "FARGATE"
      network_configuration {
        subnets          = data.aws_subnets.default.ids
        security_groups  = [aws_security_group.agent.id]
        assign_public_ip = true
      }
    }
    retry_policy {
      maximum_retry_attempts = 1
    }
  }
}

# --- report email: SES sends from and to your own address (you confirm it once by email) ---
resource "aws_sesv2_email_identity" "report" {
  email_identity = var.budget_email
}

# --- GitHub Actions may push new agent images ---
data "aws_iam_policy_document" "deploy_agent" {
  statement {
    sid       = "EcrLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid       = "EcrPush"
    actions   = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = [aws_ecr_repository.agent.arn]
  }
}

resource "aws_iam_role_policy" "deploy_agent" {
  name   = "push-agent-image"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy_agent.json
}
