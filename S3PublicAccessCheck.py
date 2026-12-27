import os
import boto3
from botocore.exceptions import ClientError

s3_client = boto3.client("s3")
sns_client = boto3.client("sns")

PUBLIC_ACL_URIS = {
    "http://amazonaws.com",
    "http://amazonaws.com",
}


def check_public_access_block(bucket_name: str) -> list[str]:
    """Verify all four Block Public Access settings are enabled."""
    issues = []
    try:
        resp = s3_client.get_public_access_block(Bucket=bucket_name)
        config = resp.get("PublicAccessBlockConfiguration", {})
        required_flags = [
            "BlockPublicAcls",
            "IgnorePublicAcls",
            "BlockPublicPolicy",
            "RestrictPublicBuckets",
        ]
        disabled = [flag for flag in required_flags if not config.get(flag, False)]
        if disabled:
            issues.append(f"Block Public Access disabled for: {', '.join(disabled)}")
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "NoSuchPublicAccessBlockConfiguration":
            issues.append("No Block Public Access configuration found")
        else:
            issues.append(f"Error checking PublicAccessBlock: {error_code}")
    return issues


def check_bucket_policy_status(bucket_name: str) -> list[str]:
    """Check if the bucket policy grants public access (IsPublic flag)."""
    issues = []
    try:
        resp = s3_client.get_bucket_policy_status(Bucket=bucket_name)
        if resp.get("PolicyStatus", {}).get("IsPublic", False):
            issues.append("Bucket policy allows public access (IsPublic=True)")
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        # NoSuchBucketPolicy is expected and safe when no policy is attached
        if error_code != "NoSuchBucketPolicy":
            issues.append(f"Error checking PolicyStatus: {error_code}")
    return issues


def check_bucket_acl(bucket_name: str) -> list[str]:
    """Check ACL grants for AllUsers or AuthenticatedUsers."""
    issues = []
    try:
        resp = s3_client.get_bucket_acl(Bucket=bucket_name)
        for grant in resp.get("Grants", []):
            grantee = grant.get("Grantee", {})
            uri = grantee.get("URI", "")
            if uri in PUBLIC_ACL_URIS:
                group_name = uri.split("/")[-1]
                permission = grant.get("Permission", "UNKNOWN")
                issues.append(f"Public ACL grant detected: {group_name} ({permission})")
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        issues.append(f"Error checking ACL: {error_code}")
    return issues


def lambda_handler(event, context):
    sns_topic_arn = os.environ["SNS_TOPIC_ARN"]
    response = s3_client.list_buckets()
    buckets = response.get("Buckets", [])

    findings = {}

    for bucket in buckets:
        name = bucket["Name"]
        bucket_issues = []
        bucket_issues.extend(check_public_access_block(name))
        bucket_issues.extend(check_bucket_policy_status(name))
        bucket_issues.extend(check_bucket_acl(name))

        if bucket_issues:
            findings[name] = bucket_issues

    if findings:
        lines = ["SECURITY ALERT: The following S3 buckets have public access or weakened Block Public Access settings:\n"]
        for bucket_name, issues in findings.items():
            lines.append(f"Bucket: {bucket_name}")
            for issue in issues:
                lines.append(f"  - {issue}")
            lines.append("")

        message = "\n".join(lines)
        sns_client.publish(
            TopicArn=sns_topic_arn,
            Subject="AWS Security Alert: Public S3 Bucket Detected",
            Message=message,
        )
        print(message)
        return {"statusCode": 200, "public_buckets_found": list(findings.keys())}

    print("Audit complete: All S3 buckets are private and properly blocked.")
    return {"statusCode": 200, "public_buckets_found": []}
