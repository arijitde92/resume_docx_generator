# Remote state. Create the bucket once (versioned, encrypted), then:
#   terraform init
terraform {
  backend "s3" {
    bucket       = "resume-docx-gen-bucket"
    key          = "resume-service/production/terraform.tfstate"
    region       = "us-east-2"
    encrypt      = true
    use_lockfile = true
  }
}
