# AWS Setup & Deployment Instructions

This guide provides step-by-step instructions for setting up AWS infrastructure and deploying the **Resume Generation Service** using Terraform and GitHub Actions.

---

## Architecture Overview

The application deploys to the following AWS stack:

* **VPC**: Isolated network with public subnets (for the Application Load Balancer) and private subnets (for ECS tasks).
* **Application Load Balancer (ALB)**: Terminates SSL/TLS and routes requests to the ECS service using path-based health probes (`/health/ready`).
* **Amazon ECS (Fargate)**: CPU-bound containers running in private subnets with auto-scaling configured on average CPU utilization.
* **Amazon ECR**: Container registry to hold Docker images.
* **AWS Secrets Manager**: Provisioned for secure injection of application secrets (e.g., in future database integrations).
* **GitHub OIDC Federation**: IAM Identity Provider enabling GitHub Actions to authenticate securely using short-lived tokens without storing static AWS access keys.

---

## Setup Steps

### Step 1: Initialize Terraform Remote State (S3 Bucket)

Before deploying with Terraform, you must set up an S3 bucket to securely host the remote state file.

1. **Create the S3 Bucket**:
   * Create an S3 bucket in your target AWS region (e.g., `us-east-1`).
   * Enable **Bucket Versioning** and **Server-Side Encryption** (select **SSE-S3**, which uses Amazon S3 managed AES-256 keys) on the bucket.

   > [!CAUTION]
   > Do **not** select SSE-KMS encryption unless you also grant your IAM user KMS key permissions. Use SSE-S3 to avoid access denied errors on state file read/write.

2. **Configure Backend Settings**:
   * Open `infra/terraform/environments/staging/backend.tf` (and/or `production/backend.tf`).
   * Replace `"CHANGE-ME-terraform-state"` on line 5 with the name of the S3 bucket you created:

     ```hcl
     terraform {
       backend "s3" {
         bucket       = "your-custom-s3-state-bucket-name"
         key          = "resume-service/staging/terraform.tfstate"
         region       = "us-east-1"
         encrypt      = true
         use_lockfile = true
       }
     }
     ```

   > [!IMPORTANT]
   > The `region` in `backend.tf` **must exactly match the AWS region where you created the S3 bucket**. If your bucket is in `us-east-2`, set `region = "us-east-2"` here. A mismatch will cause a `301 redirect` error on `terraform init`.

### Step 2: Custom Domain & ACM Certificate (Optional)

You do **not** need a custom domain to host this application on AWS. 
* **If you do not have a domain**:
  * You can skip this step. Both the staging and production environments can run in **HTTP-only mode** (serving traffic on port 80).
  * You can access the application directly via the auto-generated **Application Load Balancer (ALB) DNS Name** (e.g., `http://resume-service-staging-123456789.us-east-1.elb.amazonaws.com`) which is output by Terraform in Step 4.
* **If you have a custom domain and want HTTPS**:
  1. Navigate to the **AWS Certificate Manager (ACM)** console.
  2. Request a public certificate for your application domain (e.g., `api.yourdomain.com`).
  3. Complete the DNS validation steps.
  4. Note down the **ACM Certificate ARN** once the certificate status shows *Issued*.

### Step 3: Attach IAM Permissions to Your AWS User

Your IAM user needs permissions to provision all the resources Terraform creates (VPC, ECS, ECR, ALB, IAM roles, CloudWatch, Secrets Manager).

Go to **AWS Console → IAM → Policies → Create Policy**, paste the JSON below, and name it `TerraformDeployPolicy`. Then go to **IAM → Users → your-user → Add permissions → Attach policies directly** and attach it.

> [!IMPORTANT]
> Replace `<YOUR_ACCOUNT_ID>` in the policy with your 12-digit AWS account ID. You can find it by running `aws sts get-caller-identity`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "EC2",
      "Effect": "Allow",
      "Action": [
        "ec2:Describe*",
        "ec2:Create*",
        "ec2:Delete*",
        "ec2:Attach*",
        "ec2:Detach*",
        "ec2:Associate*",
        "ec2:Disassociate*",
        "ec2:Allocate*",
        "ec2:Release*",
        "ec2:Authorize*",
        "ec2:Revoke*",
        "ec2:Modify*"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ECS",
      "Effect": "Allow",
      "Action": ["ecs:*"],
      "Resource": "*"
    },
    {
      "Sid": "ECR",
      "Effect": "Allow",
      "Action": ["ecr:*"],
      "Resource": "*"
    },
    {
      "Sid": "ELB",
      "Effect": "Allow",
      "Action": ["elasticloadbalancing:*"],
      "Resource": "*"
    },
    {
      "Sid": "IAMReadAndManage",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole", "iam:DeleteRole", "iam:GetRole",
        "iam:AttachRolePolicy", "iam:DetachRolePolicy",
        "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy",
        "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
        "iam:CreateOpenIDConnectProvider", "iam:DeleteOpenIDConnectProvider",
        "iam:GetOpenIDConnectProvider", "iam:UpdateOpenIDConnectProviderThumbprint",
        "iam:TagRole", "iam:TagOpenIDConnectProvider", "iam:ListInstanceProfilesForRole"
      ],
      "Resource": "*"
    },
    {
      "Sid": "IAMPassRoleToECSOnly",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": "arn:aws:iam::<YOUR_ACCOUNT_ID>:role/resume-service-production-*",
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": "ecs-tasks.amazonaws.com"
        }
      }
    },
    {
      "Sid": "IAMServiceLinkedRoles",
      "Effect": "Allow",
      "Action": "iam:CreateServiceLinkedRole",
      "Resource": "arn:aws:iam::<YOUR_ACCOUNT_ID>:role/aws-service-role/*",
      "Condition": {
        "StringLike": {
          "iam:AWSServiceName": [
            "elasticloadbalancing.amazonaws.com",
            "ecs.amazonaws.com"
          ]
        }
      }
    },
    {
      "Sid": "CloudWatch",
      "Effect": "Allow",
      "Action": ["logs:*", "cloudwatch:*"],
      "Resource": "*"
    },
    {
      "Sid": "SecretsManager",
      "Effect": "Allow",
      "Action": [
        "secretsmanager:CreateSecret",
        "secretsmanager:DeleteSecret",
        "secretsmanager:RestoreSecret",
        "secretsmanager:DescribeSecret",
        "secretsmanager:GetSecretValue",
        "secretsmanager:GetResourcePolicy",
        "secretsmanager:TagResource"
      ],
      "Resource": "*"
    },
    {
      "Sid": "AppAutoScaling",
      "Effect": "Allow",
      "Action": ["application-autoscaling:*"],
      "Resource": "*"
    }
  ]
}
```

### Step 4: Run Terraform to Provision Infrastructure

Run the Terraform script to provision all required network, ECS, IAM, and log group resources.

```bash
# Navigate to the environment directory (staging or production)
cd infra/terraform/environments/staging

# Initialize Terraform (downloads providers and configs S3 backend)
terraform init

# Apply the configuration
# Replace "your-org/your-repo" with your GitHub repo path (e.g., "arijitde92/resume_docx_generator")
terraform apply -var github_repository="your-org/your-repo"
```

> [!NOTE]
> If deploying to **Production** without a custom domain, you can run:
> ```bash
> cd infra/terraform/environments/production
> terraform init
> terraform apply -var github_repository="your-org/your-repo"
> ```
> However, if you *do* want to enable HTTPS using a custom domain, pass the `certificate_arn` parameter:
> ```bash
> terraform apply -var github_repository="your-org/your-repo" -var certificate_arn="arn:aws:acm:..."
> ```

#### Record the Outputs

On successful completion, Terraform outputs:

* `ecr_repository_url`: The endpoint of the Amazon ECR repository.
* `deploy_role_arn`: The IAM role assumed by GitHub Actions to deploy.
* `alb_dns_name`: The public DNS hostname of the Application Load Balancer.

### Step 5: Bootstrap the ECR Registry (First-Time Deploy Only)

Because ECS Fargate task startup attempts to pull the image immediately and the ECR repository is initially empty, the ECS service will fail to stabilize. To fix this "cold start" issue, push an initial image:

1. **Authenticate Docker** to the ECR registry:

   ```bash
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ecr_repository_url>
   ```

   > [!IMPORTANT]
   > The `--region` flag must match the region **in the ECR URL** (`dkr.ecr.<region>.amazonaws.com`), not your S3 bucket region. Your ECR registry lives in `us-east-1` (where Terraform deployed it). Using a different region returns a `400 Bad Request` error.

2. **Build and Tag** a bootstrap image locally:

   ```bash
   # Make sure you are in the project root directory
   docker build -t resume-generation-service:latest .
   docker tag resume-generation-service:latest <ecr_repository_url>:latest
   ```

3. **Push** the bootstrap image:

   ```bash
   docker push <ecr_repository_url>:latest
   ```

### Step 6: Configure GitHub Secrets and Variables

Ensure GitHub Actions has permission and details to perform builds and deployments. Go to your repository on GitHub and navigate to **Settings > Secrets and variables > Actions**.

#### 1. Repository Secrets

| Secret Name | Value | Description |
|---|---|---|
| `AWS_DEPLOY_ROLE_ARN` | *`<deploy_role_arn>`* | The deployment IAM role ARN output by Terraform in Step 4. |

#### 2. Repository Variables

| Variable Name | Value (Staging) | Value (Production) |
| --- | --- | --- |
| `AWS_REGION` | `us-east-1` (or your chosen region) | `us-east-1` (or your chosen region) |
| `ECR_REPOSITORY` | `resume-generation-service` | `resume-generation-service-production` |
| `ECS_CLUSTER` | `resume-service-staging` | `resume-service-production` |
| `ECS_SERVICE` | `resume-service-staging` | `resume-service-production` |
| `ECS_TASK_FAMILY` | `resume-service-staging` | `resume-service-production` |
| `CONTAINER_NAME` | `resume-service-staging` | `resume-service-production` |

---

## CI/CD Pipeline Flow

1. **Continuous Integration (`ci.yml`)**:
   Runs on every pull request and push to `main`. It executes code formatting checks (`black` + `ruff`), static type checking (`mypy`), and test suites with coverage validation, followed by a vulnerability scan (`Trivy`).
2. **Continuous Deployment (`deploy.yml`)**:
   Triggered automatically once CI completes successfully on the `main` branch. It authenticates with AWS via GitHub OIDC, pushes the built image with the Git commit SHA to ECR, updates the ECS task definition, and triggers a rolling update of the ECS Fargate service.

---

## Troubleshooting

### `InvalidClientTokenId: The security token included in the request is invalid`

**Cause**: Terraform is picking up stale or invalid AWS credentials from environment variables, which take priority over `~/.aws/credentials`.

**Fix**:
1. Verify your AWS CLI credentials are valid:
   ```bash
   aws sts get-caller-identity
   ```
2. If that works but Terraform still fails, stale environment variables are overriding the valid config. Clear them:
   ```bash
   unset AWS_ACCESS_KEY_ID
   unset AWS_SECRET_ACCESS_KEY
   unset AWS_SESSION_TOKEN
   ```
3. Re-run `terraform init`.

---

### `301 Redirect` on `terraform init` — Wrong S3 Region

**Error**: `Unable to list objects in S3 bucket ... requested bucket from "us-east-1", actual location "us-east-2"`

**Cause**: The `region` in `backend.tf` does not match the actual region where your S3 bucket was created.

**Fix**: Update `region` in both `infra/terraform/environments/staging/backend.tf` and `production/backend.tf` to match the bucket's actual region:
```hcl
backend "s3" {
  bucket  = "your-bucket-name"
  region  = "us-east-2"   # ← must match actual bucket region
  ...
}
```

---

### `403 Forbidden` on `HeadObject` — S3 Access Denied

**Error**: `Unable to access object ... api error Forbidden`

**Cause**: Either the IAM user lacks S3 permissions, or the bucket uses **SSE-KMS** encryption and the user does not have KMS key permissions.

**Fix**:
* Ensure your IAM user has `s3:ListBucket`, `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` on the bucket.
* If the bucket uses SSE-KMS, switch it to **SSE-S3**: go to the S3 console → **Bucket → Properties → Default encryption → Edit → SSE-S3**. SSE-S3 requires no additional KMS configuration.

---

### `ec2:DescribeAvailabilityZones` — Missing EC2 Permissions

**Error**: `User ... is not authorized to perform: ec2:DescribeAvailabilityZones`

**Cause**: The IAM user is missing EC2 permissions that Terraform needs to inspect and create VPC resources.

**Fix**: Attach the `TerraformDeployPolicy` defined in Step 3. It covers all EC2 read and write actions required by the network, ALB, and ECS modules.

---

### `iam:CreateServiceLinkedRole` — ALB and ECS First-Time Setup

**Error**: `User ... is not authorized to perform: iam:CreateServiceLinkedRole on resource: .../AWSServiceRoleForElasticLoadBalancing`

**Cause**: When the ALB or ECS service is created for the first time in an AWS account, AWS tries to create a service-linked IAM role. Your user must be permitted to do this.

**Fix**: The `IAMServiceLinkedRoles` statement in `TerraformDeployPolicy` (Step 3) covers this. The ECS service failure that follows is a **cascade failure** from the ALB error — re-running `terraform apply` after fixing permissions resolves both.

---

### `secretsmanager:GetResourcePolicy` — Secrets Manager Read Permission

**Error**: `User ... is not authorized to perform: secretsmanager:GetResourcePolicy`

**Cause**: Terraform reads the resource policy of the Secrets Manager secret it created in order to track state. `GetResourcePolicy` was missing from the user's permissions.

**Fix**: The `SecretsManager` statement in `TerraformDeployPolicy` (Step 3) includes `secretsmanager:GetResourcePolicy`. Ensure you are using the latest version of the policy.

---

### `Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity`

**Cause**: GitHub Actions failed to exchange its OIDC token for AWS temporary credentials.

**Fix Checklist**:
1. **Secret Value**: Verify `AWS_DEPLOY_ROLE_ARN` in **Settings > Secrets and variables > Actions > Secrets** matches the exact IAM role ARN (`arn:aws:iam::<ACCOUNT_ID>:role/resume-service-production-github-deploy`).
2. **Environment Scope**: Ensure `AWS_DEPLOY_ROLE_ARN` is added as a **Repository Secret** (accessible by all jobs) OR under the `production` **Environment Secret**. Both jobs in `deploy.yml` (`push-to-ecr` and `deploy-ecs`) use `environment: production`.
3. **Environment Exists**: Go to GitHub **Settings > Environments** and ensure an environment named `production` exists. If referenced in a workflow but missing in repo settings, GitHub blocks OIDC token generation.
