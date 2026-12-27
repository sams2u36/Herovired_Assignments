import os
import json
from datetime import datetime, timezone, timedelta
import boto3


def get_month_to_date_range():
    """Returns (start_date, end_date) in YYYY-MM-DD format for Cost Explorer."""
    now = datetime.now(timezone.utc)
    start_date = now.replace(day=1).strftime("%Y-%m-%d")
    # Cost Explorer End date is exclusive, so use tomorrow's date to include today
    end_date = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    return start_date, end_date


def lambda_handler(event, context):
    sns_topic_arn = os.environ["SNS_TOPIC_ARN"]
    threshold = float(os.environ.get("COST_THRESHOLD", "0.01"))

    # Cost Explorer API endpoint resides in us-east-1
    ce_client = boto3.client("ce", region_name="us-east-1")
    sns_client = boto3.client("sns")

    start_date, end_date = get_month_to_date_range()

    response = ce_client.get_cost_and_usage(
        TimePeriod={"Start": start_date, "End": end_date},
        Granularity="MONTHLY",
        Metrics=["UnblendedCost"],
    )

    results = response.get("ResultsByTime", [])
    current_spend = 0.0
    unit = "USD"

    if results:
        amount_str = results[0]["Total"]["UnblendedCost"]["Amount"]
        unit = results[0]["Total"]["UnblendedCost"]["Unit"]
        current_spend = float(amount_str)

    print(
        f"Month-to-Date AWS Spend ({start_date} to {end_date}): "
        f"${current_spend:.4f} {unit} | Threshold: ${threshold:.2f}"
    )

    if current_spend > threshold:
        subject = f"AWS Cost Alert: Spend Exceeded ${threshold:.2f}"
        message = (
            f"Your month-to-date AWS spend has exceeded the configured threshold.\n\n"
            f"Billing Period: {start_date} to {end_date} (UTC)\n"
            f"Current Spend:  ${current_spend:.2f} {unit}\n"
            f"Threshold:      ${threshold:.2f} {unit}\n"
        )
        sns_response = sns_client.publish(
            TopicArn=sns_topic_arn,
            Subject=subject,
            Message=message,
        )
        print(f"Threshold exceeded! SNS alert sent. MessageId: {sns_response['MessageId']}")
        status = "ALERT_SENT"
    else:
        print("Spend is within threshold. No alert triggered.")
        status = "WITHIN_THRESHOLD"

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "status": status,
                "current_spend": round(current_spend, 4),
                "threshold": threshold,
                "period": f"{start_date} to {end_date}",
            }
        ),
    }
