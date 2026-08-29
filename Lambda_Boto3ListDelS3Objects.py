import boto3
from datetime import datetime, timedelta, timezone

BUCKET_NAME = 'swami-test1082726'  # Replace with your S3 bucket name
DELETE_AFTER_MINUTES = 5


def lambda_handler(event, context):
    s3_client = boto3.client('s3')
    cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=DELETE_AFTER_MINUTES)

    response = s3_client.list_objects_v2(Bucket=BUCKET_NAME)
    objects = response.get('Contents', [])

    expired_objects = []
    fresh_objects = []
    for obj in objects:
        last_modified = obj.get('LastModified')
        if last_modified is None:
            continue
        if last_modified < cutoff_time:
            expired_objects.append(obj)
        else:
            fresh_objects.append(obj)

    print(f"Objects older than {DELETE_AFTER_MINUTES} minutes in bucket '{BUCKET_NAME}':")
    if expired_objects:
        for obj in expired_objects:
            print(obj['Key'], obj['LastModified'])
    else:
        print("No objects older than 5 minutes found.")

    print(f"\nObjects not older than {DELETE_AFTER_MINUTES} minutes in bucket '{BUCKET_NAME}':")
    if fresh_objects:
        for obj in fresh_objects:
            print(obj['Key'], obj['LastModified'])
    else:
        print("No objects newer than 5 minutes found.")

    result = None
    expired_objects = []
    for obj in objects:
        last_modified = obj.get('LastModified')
        if last_modified and last_modified < cutoff_time:
            expired_objects.append({'Key': obj['Key']})

    if expired_objects:
        result = s3_client.delete_objects(
            Bucket=BUCKET_NAME,
            Delete={
                'Objects': expired_objects,
                'Quiet': True
            }
        )
        print(f"Deleted {len(expired_objects)} expired object(s): {expired_objects}")
        return {
            'statusCode': 200,
            'body': result,
            'deletedObjects': expired_objects
        }

    print(f"No objects older than {DELETE_AFTER_MINUTES} minutes were found. Listing only for test run.")
    return {
        'statusCode': 200,
        'body': 'Listing completed; deletion is commented out for testing',
        'deletedObjects': []
    }

