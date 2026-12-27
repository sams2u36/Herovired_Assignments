import os
import boto3
from datetime import datetime, timezone, timedelta

ec2 = boto3.client('ec2')

# Retrieve Volume ID from Environment Variables
VOLUME_ID = os.environ.get('VOLUME_ID', 'vol-06169c46b65f6a253')
TAG_KEY = 'CreatedBy'
TAG_VALUE = 'Lambda-Backup'

# Set to 30 days for final submission (use timedelta(minutes=2) during testing)
RETENTION_DAYS = 30

def lambda_handler(event, context):
    now_utc = datetime.now(timezone.utc)
    cutoff_time = now_utc - timedelta(days=RETENTION_DAYS)
    
    created_snapshot_id = None
    deleted_snapshots = []

    try:
        # 1. Create a new snapshot with tags applied immediately upon creation
        description = f"Automated backup for {VOLUME_ID} on {now_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        response = ec2.create_snapshot(
            VolumeId=VOLUME_ID,
            Description=description,
            TagSpecifications=[
                {
                    'ResourceType': 'snapshot',
                    'Tags': [
                        {'Key': TAG_KEY, 'Value': TAG_VALUE},
                        {'Key': 'SourceVolume', 'Value': VOLUME_ID},
                        {'Key': 'Name', 'Value': f"AutoBackup-{VOLUME_ID}"}
                    ]
                }
            ]
        )
        created_snapshot_id = response['SnapshotId']
        print(f"[CREATED] Snapshot ID: {created_snapshot_id} for Volume: {VOLUME_ID}")

        # 2. List snapshots owned by this account with the specific automation tag
        paginator = ec2.get_paginator('describe_snapshots')
        page_iterator = paginator.paginate(
            OwnerIds=['self'],
            Filters=[
                {'Name': f'tag:{TAG_KEY}', 'Values': [TAG_VALUE]}
            ]
        )

        print(f"Checking for snapshots older than (UTC): {cutoff_time.isoformat()}")

        for page in page_iterator:
            for snapshot in page.get('Snapshots', []):
                snap_id = snapshot['SnapshotId']
                start_time = snapshot['StartTime']  # Timezone-aware UTC datetime

                # Skip the snapshot we just created in this execution
                if snap_id == created_snapshot_id:
                    continue

                if start_time < cutoff_time:
                    ec2.delete_snapshot(SnapshotId=snap_id)
                    deleted_snapshots.append(snap_id)
                    print(f"[DELETED] Snapshot ID: {snap_id} (StartTime: {start_time.isoformat()})")
                else:
                    print(f"[KEPT] Snapshot ID: {snap_id} (StartTime: {start_time.isoformat()})")

        summary = {
            'statusCode': 200,
            'volume_id': VOLUME_ID,
            'created_snapshot_id': created_snapshot_id,
            'deleted_count': len(deleted_snapshots),
            'deleted_snapshots': deleted_snapshots
        }
        print(f"Execution Summary: {summary}")
        return summary

    except Exception as e:
        print(f"Error managing snapshots for {VOLUME_ID}: {str(e)}")
        raise e
