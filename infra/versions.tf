terraform {
  required_version = ">= 1.10"
  # State lives in an encrypted, versioned S3 bucket with native locking.
  # infra/cloudshell.sh creates the bucket and passes bucket/key/region here.
  backend "s3" {
    use_lockfile = true
    encrypt      = true
  }
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
    }
  }
}
