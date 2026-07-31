# Staging environment: single NAT, small tasks, HTTP-only ALB by default.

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
      Environment = "staging"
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
  type    = string
  default = ""
}

variable "image_tag" {
  type    = string
  default = "latest"
}

locals {
  name = "resume-service-staging"
}

module "network" {
  source             = "../../modules/network"
  name               = local.name
  single_nat_gateway = true
}

module "ecr" {
  source = "../../modules/ecr"
  name   = "resume-generation-service"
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
  log_retention_days      = 14
  alb_arn_suffix          = module.alb.alb_arn_suffix
  target_group_arn_suffix = module.alb.target_group_arn_suffix
}

# Forward provision: the service needs no secrets today, but the wiring
# (Secrets Manager -> task definition) is in place for when it does.
resource "aws_secretsmanager_secret" "app" {
  name                    = "${local.name}/app"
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
  cpu                   = 256
  memory                = 512
  desired_count         = 1
  max_count             = 2
  execution_role_arn    = module.iam.execution_role_arn
  task_role_arn         = module.iam.task_role_arn
  log_group_name        = module.observability.log_group_name
  aws_region            = var.aws_region

  environment = {
    LOG_LEVEL               = "DEBUG"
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
