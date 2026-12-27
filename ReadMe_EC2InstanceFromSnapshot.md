# Automated EC2 Disaster Recovery from EBS Snapshot (AWS Lambda & Boto3)

## Overview
This project automates disaster recovery (DR) for an Amazon EC2 instance using **AWS Lambda** and **Boto3 (Python 3.12)**. When triggered, the Lambda function locates the most recent completed EBS snapshot for a source root volume, registers a bootable HVM AMI from that snapshot, launches a new `t3.micro` EC2 instance into a target VPC subnet, and tags both the AMI and restored instance for traceability (`RestoredFrom=<snapshot-id>`).

---

## Architecture & Workflow
1. **Snapshot Lookup (`ec2:DescribeSnapshots`):** Queries completed EBS snapshots owned by the account (`OwnerIds=["self"]`), filters by `SOURCE_VOLUME_ID` when provided, and sorts by `StartTime` descending to select the newest snapshot.
2. **AMI Registration (`ec2:RegisterImage`):** Registers an `x86_64` HVM EBS-backed AMI with ENA support mapped to `/dev/xvda` (`gp3`, `DeleteOnTermination=True`), tags it, and waits via `image_available` waiter until the AMI is ready.
3. **Instance Provisioning (`ec2:RunInstances` & `ec2:CreateTags`):** Launches a replacement `t3.micro` instance from the newly registered AMI into the configured VPC subnet and security group, applying `Name` and `RestoredFrom` tags to the instance and root volume.
4. **Verification & Logging:** Outputs the selected snapshot ID, registered AMI ID, and launched EC2 instance ID to Amazon CloudWatch Logs.

---

## Prerequisites
* **AWS Region:** `ap-south-1` (Mumbai)
* **Runtime:** Python 3.12+ (`boto3`)
* **Source Snapshot:** At least one completed EBS snapshot of the source instance's root volume.
* **Networking:** A valid VPC Subnet ID (`SUBNET_ID`) and matching Security Group ID (`SECURITY_GROUP_ID`) in the target region (required if no default VPC exists).

---

## IAM Permissions (Least Privilege)
Attach the AWS managed policy **`AWSLambdaBasicExecutionRole`** (for CloudWatch Logs) along with the following inline policy (`Ec2DrSnapshotRestorePolicy`) to the Lambda execution role (`LambdaEc2DrRestoreRole`):

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "DescribeSnapshotsAndImages",
            "Effect": "Allow",
            "Action": [
                "ec2:DescribeSnapshots",
                "ec2:DescribeImages"
            ],
            "Resource": "*"
        },
        {
            "Sid": "RegisterAmiFromSnapshot",
            "Effect": "Allow",
            "Action": [
                "ec2:RegisterImage"
            ],
            "Resource": [
                "arn:aws:ec2:ap-south-1::image/*",
                "arn:aws:ec2:ap-south-1::snapshot/*"
            ]
        },
        {
            "Sid": "LaunchAndTagRestoredInstance",
            "Effect": "Allow",
            "Action": [
                "ec2:RunInstances",
                "ec2:CreateTags"
            ],
            "Resource": [
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:instance/*",
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:volume/*",
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:network-interface/*",
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:security-group/*",
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:subnet/*",
                "arn:aws:ec2:ap-south-1:<ACCOUNT_ID>:key-pair/*",
                "arn:aws:ec2:ap-south-1::image/*"
            ]
        }
    ]
}
```

---

## Configuration & Setup

### 1. Lambda Settings
* **Function Name:** `Ec2DrRestoreFromSnapshot`
* **Runtime:** Python 3.12
* **Timeout:** `1 minute` (allows sufficient time for AMI registration and `image_available` polling)

### 2. Environment Variables

| Variable | Required | Description | Example |
| :--- | :--- | :--- | :--- |
| `SOURCE_VOLUME_ID` | Recommended | EBS Volume ID of the source root volume | `vol-0abc12345def67890` |
| `INSTANCE_TYPE` | Optional | EC2 instance type to launch (defaults to `t3.micro`) | `t3.micro` |
| `SUBNET_ID` | Required (if no default VPC) | Target VPC Subnet ID for the restored instance | `subnet-0abc12345def67890` |
| `SECURITY_GROUP_ID` | Required (if no default VPC) | Security Group ID within the same VPC | `sg-0abc12345def67890` |
| `KEY_NAME` | Optional | EC2 Key Pair name (without `.pem`) for SSH verification | `my-aws-key` |

---

## Testing & Verification
1. **Manual Trigger:** Invoked the Lambda function via the AWS Console using an empty test event (`{}`).
2. **CloudWatch Logs:** Verified that the logs printed the selected snapshot ID, registered AMI ID, and the newly launched EC2 instance ID.
3. **EC2 Console Verification:**
   * Confirmed the restored `t3.micro` instance booted into the **Running** state and passed `2/2` status checks.
   * Confirmed the `RestoredFrom=<snapshot-id>` tag was applied to both the instance and its root EBS volume.
   * Connected to the restored instance and verified that files written prior to snapshot creation were intact.

---

## Design Comparison: Custom Lambda vs. Managed AWS DR Services

| Feature | Custom Lambda + Boto3 (This Project) | AWS Backup / AWS Elastic Disaster Recovery (AWS DRS) |
| :--- | :--- | :--- |
| **Setup & Cost** | Lightweight; pay only per Lambda invocation and EBS storage | Managed service fees (per-server replication/backup storage costs) |
| **RPO / RTO** | Depends on snapshot schedule (RPO) and AMI boot time (RTO: ~1–3 mins) | Sub-second to minute RPO with continuous block-level replication (AWS DRS) |
| **Customization** | Full programmatic control over tagging, VPC routing, and post-boot hooks | Standardized recovery plans, compliance reporting, and cross-region orchestration |
| **Best Use Case** | Cost-effective single-instance recovery, custom DR drills, and automation learning | Enterprise workloads requiring strict SLAs, multi-tier orchestration, and compliance audits |

---

## Resource Cleanup (Cost Management)
After capturing verification screenshots, the following resources were cleaned up in order to prevent ongoing AWS charges:
1. Terminated both the source and restored EC2 instances.
2. Deregistered the custom DR AMI(s) in **EC2 → AMIs**.
3. Deleted the test EBS snapshot(s) in **EC2 → Snapshots**.
4. Removed the Lambda function (`Ec2DrRestoreFromSnapshot`), CloudWatch log group, and IAM role (`LambdaEc2DrRestoreRole`).
