# AWS Manual Setup & Deployment Instructions

This guide provides step-by-step instructions for **manually** setting up AWS infrastructure (without Terraform) and deploying the **Resume Generation Service** using GitHub Actions CI/CD.

> [!NOTE]
> This guide uses the **AWS CLI** for most steps. You can also perform these steps via the AWS Console. Ensure `aws configure` is set up with appropriate credentials before proceeding.

---

## Architecture Overview

```
Client → ALB (public subnets) → ECS Fargate Tasks (private subnets) → CloudWatch Logs
                                         ↑
GitHub Actions → OIDC → ECR (push image) → ECS (update service)
```

| Resource | Purpose |
|---|---|
| **VPC** (2 AZ, public + private subnets) | Network isolation; ALB public, tasks private |
| **ALB** | Health checks (`/health/ready`), optional TLS termination |
| **ECS Fargate** | Runs containers; 1 uvicorn worker per task, scale = more tasks |
| **Application Auto Scaling** | Target-tracking on CPU 60% |
| **ECR** | Docker image registry |
| **CloudWatch** | Log group for container stdout |
| **IAM** | Task-execution role, task role, GitHub-OIDC deploy role |

---

## Prerequisites

- **AWS CLI v2** installed and configured (`aws configure`)
- **Docker** installed locally
- A **GitHub repository** (e.g., `arijitde92/resume_docx_generator`)

Set these shell variables — they are referenced throughout the guide:

```bash
export AWS_REGION="us-east-1"
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export APP_NAME="resume-service"
export ECR_REPO_NAME="resume-generation-service"
export GITHUB_ORG_REPO="arijitde92/resume_docx_generator"  # change to your repo
```

---

## Step 1: Create an ECR Repository

```bash
aws ecr create-repository \
  --repository-name "$ECR_REPO_NAME" \
  --region "$AWS_REGION" \
  --image-scanning-configuration scanOnPush=true \
  --image-tag-mutability MUTABLE
```

Note the `repositoryUri` from the output — you'll need it later.

```bash
export ECR_REPO_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO_NAME}"
```

### Add a lifecycle policy (keep last 20 images)

```bash
aws ecr put-lifecycle-policy \
  --repository-name "$ECR_REPO_NAME" \
  --region "$AWS_REGION" \
  --lifecycle-policy-text '{
    "rules": [
      {
        "rulePriority": 1,
        "description": "Keep last 20 images",
        "selection": {
          "tagStatus": "any",
          "countType": "imageCountMoreThan",
          "countNumber": 20
        },
        "action": { "type": "expire" }
      }
    ]
  }'
```

---

## Step 2: Create the VPC and Networking

### 2a. Create the VPC

```bash
VPC_ID=$(aws ec2 create-vpc \
  --cidr-block 10.0.0.0/16 \
  --tag-specifications "ResourceType=vpc,Tags=[{Key=Name,Value=${APP_NAME}-vpc}]" \
  --query 'Vpc.VpcId' --output text)

aws ec2 modify-vpc-attribute --vpc-id "$VPC_ID" --enable-dns-support
aws ec2 modify-vpc-attribute --vpc-id "$VPC_ID" --enable-dns-hostnames
echo "VPC_ID=$VPC_ID"
```

### 2b. Create subnets (2 AZs)

```bash
# Public subnets (for ALB)
PUB_SUBNET_1=$(aws ec2 create-subnet \
  --vpc-id "$VPC_ID" --cidr-block 10.0.1.0/24 \
  --availability-zone "${AWS_REGION}a" \
  --tag-specifications "ResourceType=subnet,Tags=[{Key=Name,Value=${APP_NAME}-public-1}]" \
  --query 'Subnet.SubnetId' --output text)

PUB_SUBNET_2=$(aws ec2 create-subnet \
  --vpc-id "$VPC_ID" --cidr-block 10.0.2.0/24 \
  --availability-zone "${AWS_REGION}b" \
  --tag-specifications "ResourceType=subnet,Tags=[{Key=Name,Value=${APP_NAME}-public-2}]" \
  --query 'Subnet.SubnetId' --output text)

# Private subnets (for ECS tasks)
PRIV_SUBNET_1=$(aws ec2 create-subnet \
  --vpc-id "$VPC_ID" --cidr-block 10.0.3.0/24 \
  --availability-zone "${AWS_REGION}a" \
  --tag-specifications "ResourceType=subnet,Tags=[{Key=Name,Value=${APP_NAME}-private-1}]" \
  --query 'Subnet.SubnetId' --output text)

PRIV_SUBNET_2=$(aws ec2 create-subnet \
  --vpc-id "$VPC_ID" --cidr-block 10.0.4.0/24 \
  --availability-zone "${AWS_REGION}b" \
  --tag-specifications "ResourceType=subnet,Tags=[{Key=Name,Value=${APP_NAME}-private-2}]" \
  --query 'Subnet.SubnetId' --output text)

echo "Public:  $PUB_SUBNET_1, $PUB_SUBNET_2"
echo "Private: $PRIV_SUBNET_1, $PRIV_SUBNET_2"
```

### 2c. Create and attach an Internet Gateway

```bash
IGW_ID=$(aws ec2 create-internet-gateway \
  --tag-specifications "ResourceType=internet-gateway,Tags=[{Key=Name,Value=${APP_NAME}-igw}]" \
  --query 'InternetGateway.InternetGatewayId' --output text)

aws ec2 attach-internet-gateway --internet-gateway-id "$IGW_ID" --vpc-id "$VPC_ID"
```

### 2d. Create route tables

**Public route table** (routes to the Internet Gateway):

```bash
PUB_RT=$(aws ec2 create-route-table \
  --vpc-id "$VPC_ID" \
  --tag-specifications "ResourceType=route-table,Tags=[{Key=Name,Value=${APP_NAME}-public-rt}]" \
  --query 'RouteTable.RouteTableId' --output text)

aws ec2 create-route --route-table-id "$PUB_RT" \
  --destination-cidr-block 0.0.0.0/0 --gateway-id "$IGW_ID"

aws ec2 associate-route-table --route-table-id "$PUB_RT" --subnet-id "$PUB_SUBNET_1"
aws ec2 associate-route-table --route-table-id "$PUB_RT" --subnet-id "$PUB_SUBNET_2"
```

**NAT Gateway** (so private-subnet ECS tasks can pull images from ECR):

```bash
EIP_ALLOC=$(aws ec2 allocate-address --domain vpc --query 'AllocationId' --output text)

NAT_GW=$(aws ec2 create-nat-gateway \
  --subnet-id "$PUB_SUBNET_1" \
  --allocation-id "$EIP_ALLOC" \
  --tag-specifications "ResourceType=natgateway,Tags=[{Key=Name,Value=${APP_NAME}-nat}]" \
  --query 'NatGateway.NatGatewayId' --output text)

echo "Waiting for NAT Gateway to become available..."
aws ec2 wait nat-gateway-available --nat-gateway-ids "$NAT_GW"
```

**Private route table** (routes to the NAT Gateway):

```bash
PRIV_RT=$(aws ec2 create-route-table \
  --vpc-id "$VPC_ID" \
  --tag-specifications "ResourceType=route-table,Tags=[{Key=Name,Value=${APP_NAME}-private-rt}]" \
  --query 'RouteTable.RouteTableId' --output text)

aws ec2 create-route --route-table-id "$PRIV_RT" \
  --destination-cidr-block 0.0.0.0/0 --nat-gateway-id "$NAT_GW"

aws ec2 associate-route-table --route-table-id "$PRIV_RT" --subnet-id "$PRIV_SUBNET_1"
aws ec2 associate-route-table --route-table-id "$PRIV_RT" --subnet-id "$PRIV_SUBNET_2"
```

> [!TIP]
> To save costs, you can use a single NAT Gateway. For production high-availability, create one per AZ.

---

## Step 3: Create Security Groups

### ALB Security Group

```bash
ALB_SG=$(aws ec2 create-security-group \
  --group-name "${APP_NAME}-alb-sg" \
  --description "ALB security group" \
  --vpc-id "$VPC_ID" \
  --query 'GroupId' --output text)

# Allow inbound HTTP (80) from anywhere
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --protocol tcp --port 80 --cidr 0.0.0.0/0

# Allow inbound HTTPS (443) from anywhere (if using TLS)
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --protocol tcp --port 443 --cidr 0.0.0.0/0
```

### ECS Tasks Security Group

```bash
ECS_SG=$(aws ec2 create-security-group \
  --group-name "${APP_NAME}-ecs-sg" \
  --description "ECS tasks security group" \
  --vpc-id "$VPC_ID" \
  --query 'GroupId' --output text)

# Allow inbound on port 8000 ONLY from the ALB security group
aws ec2 authorize-security-group-ingress --group-id "$ECS_SG" \
  --protocol tcp --port 8000 --source-group "$ALB_SG"
```

---

## Step 4: Create the Application Load Balancer

```bash
ALB_ARN=$(aws elbv2 create-load-balancer \
  --name "${APP_NAME}-alb" \
  --subnets "$PUB_SUBNET_1" "$PUB_SUBNET_2" \
  --security-groups "$ALB_SG" \
  --scheme internet-facing \
  --type application \
  --query 'LoadBalancers[0].LoadBalancerArn' --output text)

ALB_DNS=$(aws elbv2 describe-load-balancers \
  --load-balancer-arns "$ALB_ARN" \
  --query 'LoadBalancers[0].DNSName' --output text)

echo "ALB DNS: $ALB_DNS"
```

### Create Target Group

```bash
TG_ARN=$(aws elbv2 create-target-group \
  --name "${APP_NAME}-tg" \
  --protocol HTTP \
  --port 8000 \
  --vpc-id "$VPC_ID" \
  --target-type ip \
  --health-check-path "/health/ready" \
  --health-check-interval-seconds 30 \
  --health-check-timeout-seconds 5 \
  --healthy-threshold-count 2 \
  --unhealthy-threshold-count 3 \
  --query 'TargetGroups[0].TargetGroupArn' --output text)
```

### Create Listener (HTTP on port 80)

```bash
aws elbv2 create-listener \
  --load-balancer-arn "$ALB_ARN" \
  --protocol HTTP \
  --port 80 \
  --default-actions Type=forward,TargetGroupArn="$TG_ARN"
```

> [!NOTE]
> For HTTPS, request an ACM certificate first, then create a listener on port 443 with `--certificates CertificateArn=<your-cert-arn>` and optionally redirect port 80 to 443.

---

## Step 5: Create IAM Roles

### 5a. ECS Task Execution Role

This role allows ECS to pull images from ECR and write logs to CloudWatch.

```bash
# Create the trust policy
cat > /tmp/ecs-trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "ecs-tasks.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

aws iam create-role \
  --role-name "${APP_NAME}-ecs-execution-role" \
  --assume-role-policy-document file:///tmp/ecs-trust-policy.json

aws iam attach-role-policy \
  --role-name "${APP_NAME}-ecs-execution-role" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
```

### 5b. ECS Task Role (minimal — for the application itself)

```bash
aws iam create-role \
  --role-name "${APP_NAME}-ecs-task-role" \
  --assume-role-policy-document file:///tmp/ecs-trust-policy.json
```

> [!TIP]
> Attach additional policies to the task role later if the application needs access to S3, Secrets Manager, etc.

### 5c. GitHub Actions OIDC Deploy Role

**Create the OIDC Identity Provider** (only once per AWS account):

```bash
# Check if the provider already exists
aws iam list-open-id-connect-providers | grep token.actions.githubusercontent.com

# If NOT found, create it:
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 1c58a3a8518e8759bf075b76b750d4f2df264fcd 74f3a68f16524f15424927704c9506f55a9316bd

# If ALREADY exists, update its thumbprint list to ensure all GitHub OIDC thumbprints are present:
aws iam update-open-id-connect-provider-thumbprint \
  --open-id-connect-provider-arn "arn:aws:iam::${AWS_ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com" \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 1c58a3a8518e8759bf075b76b750d4f2df264fcd 74f3a68f16524f15424927704c9506f55a9316bd
```

**Create the deploy role:**

```bash
cat > /tmp/github-oidc-trust.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::${AWS_ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:${GITHUB_ORG_REPO}:*"
        }
      }
    }
  ]
}
EOF

aws iam create-role \
  --role-name "${APP_NAME}-github-deploy" \
  --assume-role-policy-document file:///tmp/github-oidc-trust.json
```

**Attach permissions for ECR push + ECS deploy:**

```bash
cat > /tmp/deploy-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ECRAuth",
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    },
    {
      "Sid": "ECRPush",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:PutImage",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload"
      ],
      "Resource": "arn:aws:ecr:${AWS_REGION}:${AWS_ACCOUNT_ID}:repository/${ECR_REPO_NAME}"
    },
    {
      "Sid": "ECS",
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeServices",
        "ecs:UpdateService",
        "ecs:DescribeTaskDefinition",
        "ecs:RegisterTaskDefinition",
        "ecs:ListTasks",
        "ecs:DescribeTasks"
      ],
      "Resource": "*"
    },
    {
      "Sid": "PassRole",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": [
        "arn:aws:iam::${AWS_ACCOUNT_ID}:role/${APP_NAME}-ecs-execution-role",
        "arn:aws:iam::${AWS_ACCOUNT_ID}:role/${APP_NAME}-ecs-task-role"
      ]
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name "${APP_NAME}-github-deploy" \
  --policy-name "${APP_NAME}-deploy-permissions" \
  --policy-document file:///tmp/deploy-policy.json

DEPLOY_ROLE_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:role/${APP_NAME}-github-deploy"
echo "Deploy Role ARN: $DEPLOY_ROLE_ARN"
```

---

## Step 6: Create CloudWatch Log Group

```bash
aws logs create-log-group \
  --log-group-name "/ecs/${APP_NAME}" \
  --region "$AWS_REGION"

aws logs put-retention-policy \
  --log-group-name "/ecs/${APP_NAME}" \
  --retention-in-days 30
```

---

## Step 7: Create the ECS Cluster

```bash
aws ecs create-cluster \
  --cluster-name "$APP_NAME" \
  --region "$AWS_REGION"
```

---

## Step 8: Register a Task Definition

```bash
cat > /tmp/task-definition.json << EOF
{
  "family": "${APP_NAME}",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::${AWS_ACCOUNT_ID}:role/${APP_NAME}-ecs-execution-role",
  "taskRoleArn": "arn:aws:iam::${AWS_ACCOUNT_ID}:role/${APP_NAME}-ecs-task-role",
  "containerDefinitions": [
    {
      "name": "${APP_NAME}",
      "image": "${ECR_REPO_URI}:latest",
      "essential": true,
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        { "name": "LOG_LEVEL", "value": "INFO" },
        { "name": "AWS_REGION", "value": "${AWS_REGION}" },
        { "name": "MAX_CONCURRENT_REQUESTS", "value": "4" }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/${APP_NAME}",
          "awslogs-region": "${AWS_REGION}",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "healthCheck": {
        "command": ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)\""],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 10
      }
    }
  ]
}
EOF

aws ecs register-task-definition \
  --cli-input-json file:///tmp/task-definition.json
```

---

## Step 9: Push a Bootstrap Image to ECR

The ECS service needs an image to start. Build and push one before creating the service.

```bash
# Authenticate Docker to ECR
aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin "$ECR_REPO_URI"

# Build and push (run from project root)
docker build -t "${ECR_REPO_URI}:latest" .
docker push "${ECR_REPO_URI}:latest"
```

---

## Step 10: Create the ECS Service

```bash
aws ecs create-service \
  --cluster "$APP_NAME" \
  --service-name "$APP_NAME" \
  --task-definition "$APP_NAME" \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$PRIV_SUBNET_1,$PRIV_SUBNET_2],securityGroups=[$ECS_SG],assignPublicIp=DISABLED}" \
  --load-balancers "targetGroupArn=$TG_ARN,containerName=$APP_NAME,containerPort=8000" \
  --deployment-configuration "minimumHealthyPercent=50,maximumPercent=200" \
  --health-check-grace-period-seconds 60

echo "Waiting for service to stabilize..."
aws ecs wait services-stable --cluster "$APP_NAME" --services "$APP_NAME"
echo "Service is stable! Access at: http://$ALB_DNS"
```

---

## Step 11: Configure Auto Scaling (Optional)

```bash
# Register the ECS service as a scalable target
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --scalable-dimension ecs:service:DesiredCount \
  --resource-id "service/${APP_NAME}/${APP_NAME}" \
  --min-capacity 2 \
  --max-capacity 6

# Create a target-tracking scaling policy on CPU utilization
aws application-autoscaling put-scaling-policy \
  --service-namespace ecs \
  --scalable-dimension ecs:service:DesiredCount \
  --resource-id "service/${APP_NAME}/${APP_NAME}" \
  --policy-name "${APP_NAME}-cpu-scaling" \
  --policy-type TargetTrackingScaling \
  --target-tracking-scaling-policy-configuration '{
    "TargetValue": 60.0,
    "PredefinedMetricSpecification": {
      "PredefinedMetricType": "ECSServiceAverageCPUUtilization"
    },
    "ScaleInCooldown": 300,
    "ScaleOutCooldown": 60
  }'
```

---

## Step 12: Configure GitHub Secrets and Variables

Go to your GitHub repository → **Settings → Secrets and variables → Actions**.

### Secrets

| Secret Name | Value |
|---|---|
| `AWS_DEPLOY_ROLE_ARN` | `arn:aws:iam::<ACCOUNT_ID>:role/resume-service-github-deploy` |

### Variables

| Variable Name | Value |
|---|---|
| `AWS_REGION` | `us-east-1` (or your chosen region) |
| `ECR_REPOSITORY` | `resume-generation-service` |
| `ECS_CLUSTER` | `resume-service` |
| `ECS_SERVICE` | `resume-service` |
| `ECS_TASK_FAMILY` | `resume-service` |
| `CONTAINER_NAME` | `resume-service` |

### GitHub Environment

1. Go to **Settings → Environments → New environment**
2. Create an environment named `production`
3. Optionally add required reviewers for manual deployment approval

---

## CI/CD Pipeline Flow

1. **CI** (`ci.yml`): Runs on every PR and push to `main` — lint, type check, tests, Docker build, and Trivy vulnerability scan.
2. **Deploy** (`deploy.yml`): Triggered after CI succeeds on `main` — authenticates via OIDC, pushes image to ECR, updates the ECS task definition, and performs a rolling deployment.

---

## Troubleshooting

### `Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity`

**Fix checklist:**
1. Verify `AWS_DEPLOY_ROLE_ARN` secret matches the exact role ARN.
2. Ensure the OIDC provider exists in IAM (`aws iam list-open-id-connect-providers`).
3. Check the trust policy's `sub` condition matches your repo (`repo:<org>/<repo>:*`).
4. Ensure a GitHub environment named `production` exists in your repo settings.

### ECS tasks fail to start / stuck in PROVISIONING

**Possible causes:**
- ECR image not found → push a bootstrap image (Step 9).
- Private subnet has no route to the internet → verify NAT Gateway and private route table.
- Security group blocks traffic → ensure ECS SG allows inbound on 8000 from ALB SG.

### ALB returns 502 Bad Gateway

- Tasks are starting but health checks fail → check the health check path (`/health/ready`) and port (8000).
- Container is crashing → check CloudWatch logs: `aws logs tail /ecs/resume-service --follow`.

### `InvalidClientTokenId` on AWS CLI commands

```bash
aws sts get-caller-identity   # verify credentials are valid
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN  # clear stale env vars
```

---

## Cleanup

To tear down all resources (run in reverse order):

```bash
# Delete ECS service and cluster
aws ecs update-service --cluster "$APP_NAME" --service "$APP_NAME" --desired-count 0
aws ecs delete-service --cluster "$APP_NAME" --service "$APP_NAME" --force
aws ecs delete-cluster --cluster "$APP_NAME"

# Delete ALB, target group, listener
LISTENER_ARN=$(aws elbv2 describe-listeners --load-balancer-arn "$ALB_ARN" --query 'Listeners[0].ListenerArn' --output text)
aws elbv2 delete-listener --listener-arn "$LISTENER_ARN"
aws elbv2 delete-target-group --target-group-arn "$TG_ARN"
aws elbv2 delete-load-balancer --load-balancer-arn "$ALB_ARN"

# Delete NAT Gateway and release EIP
aws ec2 delete-nat-gateway --nat-gateway-id "$NAT_GW"
sleep 60  # wait for NAT to delete
aws ec2 release-address --allocation-id "$EIP_ALLOC"

# Delete subnets, route tables, IGW, security groups, VPC
# (delete associations first, then resources — see AWS docs)

# Delete ECR repository
aws ecr delete-repository --repository-name "$ECR_REPO_NAME" --force

# Delete IAM roles and policies
aws iam delete-role-policy --role-name "${APP_NAME}-github-deploy" --policy-name "${APP_NAME}-deploy-permissions"
aws iam delete-role --role-name "${APP_NAME}-github-deploy"
aws iam detach-role-policy --role-name "${APP_NAME}-ecs-execution-role" --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam delete-role --role-name "${APP_NAME}-ecs-execution-role"
aws iam delete-role --role-name "${APP_NAME}-ecs-task-role"

# Delete CloudWatch log group
aws logs delete-log-group --log-group-name "/ecs/${APP_NAME}"
```
