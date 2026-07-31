# Production environment: HA NAT per AZ, larger tasks, HTTPS required.

terraform {
  required_version = ">= 1.7"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "resume-generation-service"
      Environment = "production"
      ManagedBy   = "terraform"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "github_repository" {
  description = "org/repo allowed to deploy via OIDC"
  type        = string
}

variable "certificate_arn" {
  description = "ACM certificate ARN (required in production)"
  type        = string
  default     = ""
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "alarm_sns_topic_arn" {
  type    = string
  default = ""
}

locals {
  name = "resume-service-production"
}

module "network" {
  source             = "../../modules/network"
  name               = local.name
  single_nat_gateway = false
}

module "ecr" {
  source           = "../../modules/ecr"
  name             = "resume-generation-service-production"
  keep_last_images = 20
}

module "alb" {
  source            = "../../modules/alb"
  name              = local.name
  vpc_id            = module.network.vpc_id
  public_subnet_ids = module.network.public_subnet_ids
  certificate_arn   = var.certificate_arn
}

module "observability" {
  source                  = "../../modules/observability"
  name                    = local.name
  log_retention_days      = 90
  alb_arn_suffix          = module.alb.alb_arn_suffix
  target_group_arn_suffix = module.alb.target_group_arn_suffix
  alarm_sns_topic_arn     = var.alarm_sns_topic_arn
}

resource "aws_secretsmanager_secret" "app" {
  name_prefix             = "${local.name}/app-"
  description             = "Application secrets for the resume generation service"
  recovery_window_in_days = 0
}

module "iam" {
  source             = "../../modules/iam"
  name               = local.name
  ecr_repository_arn = module.ecr.repository_arn
  secrets_arns       = [aws_secretsmanager_secret.app.arn]
  github_repository  = var.github_repository
}

module "ecs" {
  source                = "../../modules/ecs"
  name                  = local.name
  vpc_id                = module.network.vpc_id
  private_subnet_ids    = module.network.private_subnet_ids
  alb_security_group_id = module.alb.alb_security_group_id
  target_group_arn      = module.alb.target_group_arn
  image                 = "${module.ecr.repository_url}:${var.image_tag}"
  cpu                   = 512
  memory                = 1024
  desired_count         = 2
  max_count             = 6
  execution_role_arn    = module.iam.execution_role_arn
  task_role_arn         = module.iam.task_role_arn
  log_group_name        = module.observability.log_group_name
  aws_region            = var.aws_region

  environment = {
    LOG_LEVEL               = "INFO"
    AWS_REGION              = var.aws_region
    MAX_CONCURRENT_REQUESTS = "4"
    DEFAULT_TEMPLATE        = "modern"
    MAX_REQUEST_SIZE_MB     = "2"
  }
}

output "alb_dns_name" {
  value = module.alb.alb_dns_name
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "deploy_role_arn" {
  value = module.iam.deploy_role_arn
}
