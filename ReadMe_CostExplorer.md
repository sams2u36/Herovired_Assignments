# Automated Daily AWS Cost Alert (Cost Explorer API + SNS)

## Overview
This project implements a serverless daily AWS spend monitor using **AWS Lambda (Python 3.12+)**, the **AWS Cost Explorer API (`ce:GetCostAndUsage`)**, **Amazon SNS**, and **Amazon EventBridge**. Unlike the legacy CloudWatch `Billing` metric (which is restricted to `us-east-1` and requires manual billing alert activation), this solution programmatically queries month-to-date `UnblendedCost` and triggers an email notification when spending exceeds a configurable threshold.

---

## Architecture
1. **Amazon EventBridge Scheduler** triggers the Lambda function once per day.
2. **AWS Lambda (Boto3)** queries the Cost Explorer endpoint (`us-east-1`) for month-to-date `UnblendedCost`.
3. **Threshold Check** compares the retrieved spend against `COST_THRESHOLD` (default: `$0.01`).
4. **Amazon SNS** publishes an email alert to confirmed subscribers when the threshold is breached.

---

## IAM Least-Privilege Policy
Attached as an inline policy to the Lambda execution role (alongside `AWSLambdaBasicExecutionRole`):

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "AllowCostExplorerRead",
            "Effect": "Allow",
            "Action": "ce:GetCostAndUsage",
            "Resource": "*"
        },
        {
            "Sid": "AllowSNSPublish",
            "Effect": "Allow",
            "Action": "sns:Publish",
            "Resource": "arn:aws:sns:ap-south-1:683872723526:DailySNSNotificationAWSCostExplorer_Swami"
        }
    ]
}
```

---

## Environment Variables

| Variable | Description | Production Value | Test Value |
| :--- | :--- | :--- | :--- |
| `SNS_TOPIC_ARN` | Target Amazon SNS Topic ARN | `arn:aws:sns:ap-south-1:683872723526:DailySNSNotificationAWSCostExplorer_Swami` | Same |
| `COST_THRESHOLD` | Spend alert threshold in USD | `50.0` | `0.01` |

---

## Testing & Validation
1. Temporarily set `COST_THRESHOLD` to `0.01` in Lambda environment variables.
2. Invoked the Lambda function manually with a test event (`{}`).
3. Verified the logged month-to-date spend in **Amazon CloudWatch Logs** and confirmed receipt of the alert email via **Amazon SNS**.
4. Restored `COST_THRESHOLD` to `50.0` for production configuration.

---

## Design Discussion: Custom Lambda vs. AWS Budgets

| Feature | Custom Lambda + Cost Explorer API | AWS Budgets (Managed Service) |
| :--- | :--- | :--- |
| **Cost** | **$0.01 per `GetCostAndUsage` API request** (~$0.30/month for daily runs) | **Free** for the first 2 budgets ($0.02/day per additional budget) |
| **Granularity & Filtering** | Full programmatic control (filter by tags, linked accounts, services, or custom formulas) | Supports filtering by service, tag, region, and account out of the box |
| **Alerting & Actions** | Custom formatting, multi-channel routing (Slack, Jira, PagerDuty), or automated remediation (e.g., stopping EC2 instances) | Email, SNS topics, Chatbot (Slack/Teams), and AWS Budget Actions (IAM/SCP/EC2 stop) |
| **Anomaly Detection** | Requires custom statistical logic in code | Built-in **AWS Cost Anomaly Detection** using ML baselines |
| **When to Use** | When custom alert formatting, complex cross-service logic, or automated remediation workflows are needed | Standard threshold alerts, forecasted spend alerts, and zero-maintenance cost governance |
