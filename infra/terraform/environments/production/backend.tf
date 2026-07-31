# Remote state. Create the bucket once (versioned, encrypted), then:
#   terraform init
terraform {
  backend "s3" {
    bucket       = "CHANGE-ME-terraform-state"
    key          = "resume-service/production/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
