import boto3
from datetime import datetime, timedelta, timezone

BUCKET_NAME = 'swami-test1082726'  # Replace with your bucket name
DELETE_AFTER_DAYS = 30


def lambda_handler(event, context):
    s3_client = boto3.client('s3')
    cutoff_time = datetime.now(timezone.utc) - timedelta(days=DELETE_AFTER_DAYS)

    response = s3_client.list_objects_v2(Bucket=BUCKET_NAME)
    objects = response.get('Contents', [])

    expired_objects = []
    fresh_objects = []

    for obj in objects:
        last_modified = obj.get('LastModified')
        if last_modified is None:
            continue
        if last_modified < cutoff_time:
            expired_objects.append({'Key': obj['Key']})
            print(f"Expired: {obj['Key']} | {last_modified}")
        else:
            fresh_objects.append(obj)
            print(f"Fresh: {obj['Key']} | {last_modified}")

    if expired_objects:
        result = s3_client.delete_objects(
            Bucket=BUCKET_NAME,
            Delete={
                'Objects': expired_objects,
                'Quiet': True
            }
        )
        print(f"Deleted {len(expired_objects)} object(s) older than {DELETE_AFTER_DAYS} days.")
        return {
            'statusCode': 200,
            'body': result,
            'deletedObjects': expired_objects
        }

    print(f"No objects older than {DELETE_AFTER_DAYS} days were found.")
    return {
        'statusCode': 200,
        'body': 'No objects found older than 30 days',
        'deletedObjects': []
    }

