# Automated S3 Public Access Audit & SNS Alerting

An automated security compliance workflow built using **AWS Lambda (Python 3.12+)**, **Boto3**, **Amazon SNS**, and **Amazon EventBridge**. This solution periodically scans all Amazon S3 buckets in the AWS account for public exposure across Block Public Access settings, bucket policies, and ACL grants, sending an immediate email alert if any misconfiguration is detected.

---

## Architecture Overview

1. **Amazon EventBridge** triggers the Lambda function on a daily schedule (`rate(1 day)`).
2. **AWS Lambda (Python 3.12 + Boto3)** lists all S3 buckets in the account and evaluates three security layers per bucket:
   - **Block Public Access (`get_public_access_block`)**: Verifies that all four flags (`BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets`) are enabled.
   - **Bucket Policy Status (`get_bucket_policy_status`)**: Checks whether the attached bucket policy evaluates to `IsPublic: True`.
   - **Access Control Lists (`get_bucket_acl`)**: Inspects grants for `AllUsers` or `AuthenticatedUsers` URIs.
3. **Amazon SNS** publishes a consolidated security report listing every non-compliant bucket and its specific vulnerability to a subscribed email endpoint.

---

## Prerequisites

- AWS Account (`ap-south-1` region)
- Python 3.12 or later
- Confirmed email subscription on an Amazon SNS Topic

---

## Implementation Steps

### 1. Amazon SNS Setup
1. Created a Standard SNS topic named `S3PublicAccessAlertTopic` in `ap-south-1`.
2. Created an **Email** subscription pointing to the notification email address and confirmed the subscription via email.

### 2. Least-Privilege IAM Role & Inline Policy
1. Created an IAM execution role named `S3PublicAccessAuditRole` for AWS Lambda with `AWSLambdaBasicExecutionRole` attached for CloudWatch logging.
2. Attached the following least-privilege inline policy (`S3PublicAccessAuditPolicy`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3AuditReadPermissions",
      "Effect": "Allow",
      "Action": [
        "s3:ListAllMyBuckets",
        "s3:GetBucketPublicAccessBlock",
        "s3:GetBucketPolicyStatus",
        "s3:GetBucketAcl"
      ],
      "Resource": "*"
    },
    {
      "Sid": "PublishAlertToSNSTopic",
      "Effect": "Allow",
      "Action": "sns:Publish",
      "Resource": "arn:aws:sns:ap-south-1:<YOUR_ACCOUNT_ID>:S3PublicAccessAlertTopic"
    }
  ]
}
```

### 3. AWS Lambda Configuration
- **Function Name:** `AuditS3PublicAccess`
- **Runtime:** Python 3.12
- **Execution Role:** `S3PublicAccessAuditRole`
- **Timeout:** `30 seconds`
- **Environment Variable:** `SNS_TOPIC_ARN` set to the ARN of `S3PublicAccessAlertTopic`
- **Source Code:** [`lambda_function.py`](./lambda_function.py)

### 4. EventBridge Schedule
1. Created an EventBridge rule named `DailyS3PublicAccessAuditRule` with a schedule pattern of `rate(1 day)`.
2. Configured `AuditS3PublicAccess` as the target Lambda function.

---

## Testing & Remediation

1. **Simulated Public Exposure:**
   - Created a temporary test S3 bucket and disabled **Block all public access**.
   - Attached a public-read bucket policy (`Principal: "*"`, `Action: "s3:GetObject"`).
2. **Verification:**
   - Invoked the `AuditS3PublicAccess` Lambda function manually.
   - Confirmed the function detected the weakened Block Public Access flags and `IsPublic=True` policy status, logged the findings in CloudWatch Logs, and delivered the SNS alert email.
3. **Remediation & Cleanup:**
   - Removed the public bucket policy, re-enabled Block Public Access, and deleted the test bucket immediately after verification.
   - Re-ran the audit function to verify all buckets reported as private and secure.

---

## Screenshots

> *Update the image paths below to match your uploaded screenshot filenames.*

### 1. IAM Role & Least-Privilege Policy
![IAM Role](screenshots/iam_role.png)

### 2. Lambda Function Configuration & Environment Variables
![Lambda Configuration](screenshots/lambda_config.png)

### 3. Lambda Test Execution & Output
![Test Output](screenshots/test_output.png)

### 4. CloudWatch Logs
![CloudWatch Logs](screenshots/cloudwatch_logs.png)

### 5. Final Result (SNS Email Alert)
![SNS Email Alert](screenshots/sns_email_alert.png)

---

## Architectural Note: Custom Lambda vs. AWS Config

- **Custom Lambda + Boto3 (This Solution):** Lightweight, near-zero cost, requires no additional governance services, and allows full customization of alert formatting and multi-check logic.
- **AWS Config (`s3-bucket-public-read-prohibited` / `s3-bucket-level-public-access-prohibited`):** Ideal for enterprise multi-account compliance requiring continuous configuration history, compliance dashboards, and automated remediation via AWS Systems Manager, at the trade-off of per-rule and per-evaluation AWS Config charges.
