import os
import time
import boto3
from botocore.exceptions import ClientError

ec2 = boto3.client("ec2")

# Set these via Lambda Environment Variables (or pass in the test event)
DEFAULT_VOLUME_ID = os.environ.get("SOURCE_VOLUME_ID", "")
INSTANCE_TYPE = os.environ.get("INSTANCE_TYPE", "t3.micro")
SUBNET_ID = os.environ.get("SUBNET_ID", "")           # Optional: uses default VPC subnet if blank
SECURITY_GROUP_ID = os.environ.get("SECURITY_GROUP_ID", "")  # Optional: uses default SG if blank
KEY_NAME = os.environ.get("KEY_NAME", "")             # Optional: leave blank if not using SSH key


def get_latest_snapshot(volume_id: str) -> dict:
    """Fetch completed snapshots for the source volume and return the newest one."""
    filters = [{"Name": "status", "Values": ["completed"]}]
    if volume_id:
        filters.append({"Name": "volume-id", "Values": [volume_id]})

    response = ec2.describe_snapshots(OwnerIds=["self"], Filters=filters)
    snapshots = response.get("Snapshots", [])

    if not snapshots:
        raise ValueError(f"No completed snapshots found (volume_id={volume_id or 'ANY'}).")

    # Sort by StartTime descending so index 0 is the most recent snapshot
    snapshots.sort(key=lambda snap: snap["StartTime"], reverse=True)
    return snapshots[0]


def register_ami_from_snapshot(snapshot: dict) -> str:
    """Register an HVM x86_64 EBS-backed AMI from the given snapshot."""
    snapshot_id = snapshot["SnapshotId"]
    volume_size = snapshot.get("VolumeSize", 8)
    ami_name = f"dr-restore-{snapshot_id}-{int(time.time())}"

    resp = ec2.register_image(
        Name=ami_name,
        Description=f"DR AMI auto-registered from {snapshot_id}",
        Architecture="x86_64",
        VirtualizationType="hvm",
        EnaSupport=True,
        RootDeviceName="/dev/xvda",
        BlockDeviceMappings=[
            {
                "DeviceName": "/dev/xvda",
                "Ebs": {
                    "SnapshotId": snapshot_id,
                    "VolumeSize": volume_size,
                    "VolumeType": "gp3",
                    "DeleteOnTermination": True,
                },
            }
        ],
    )
    ami_id = resp["ImageId"]
    print(f"Registered AMI: {ami_id} from Snapshot: {snapshot_id}")

    # Tag the newly created AMI
    ec2.create_tags(
        Resources=[ami_id],
        Tags=[
            {"Key": "Name", "Value": ami_name},
            {"Key": "RestoredFrom", "Value": snapshot_id},
        ],
    )

    # Wait until AMI is available before launching
    waiter = ec2.get_waiter("image_available")
    waiter.wait(ImageIds=[ami_id], WaiterConfig={"Delay": 5, "MaxAttempts": 12})
    return ami_id


def lambda_handler(event, context):
    volume_id = event.get("volume_id") or DEFAULT_VOLUME_ID

    try:
        latest_snap = get_latest_snapshot(volume_id)
        snapshot_id = latest_snap["SnapshotId"]
        print(
            f"Selected latest snapshot: {snapshot_id} "
            f"(StartTime={latest_snap['StartTime'].isoformat()}, VolumeId={latest_snap.get('VolumeId')})"
        )

        ami_id = register_ami_from_snapshot(latest_snap)

        run_params = {
            "ImageId": ami_id,
            "InstanceType": INSTANCE_TYPE,
            "MinCount": 1,
            "MaxCount": 1,
            "TagSpecifications": [
                {
                    "ResourceType": "instance",
                    "Tags": [
                        {"Key": "Name", "Value": f"DR-Restored-{snapshot_id}"},
                        {"Key": "RestoredFrom", "Value": snapshot_id},
                    ],
                },
                {
                    "ResourceType": "volume",
                    "Tags": [
                        {"Key": "RestoredFrom", "Value": snapshot_id},
                    ],
                },
            ],
        }

        if SUBNET_ID:
            run_params["SubnetId"] = SUBNET_ID
        if SECURITY_GROUP_ID:
            run_params["SecurityGroupIds"] = [SECURITY_GROUP_ID]
        if KEY_NAME:
            run_params["KeyName"] = KEY_NAME

        instance_resp = ec2.run_instances(**run_params)
        new_instance_id = instance_resp["Instances"][0]["InstanceId"]

        print(f"New Instance ID: {new_instance_id}")

        return {
            "statusCode": 200,
            "snapshotId": snapshot_id,
            "amiId": ami_id,
            "newInstanceId": new_instance_id,
        }

    except (ClientError, ValueError) as exc:
        print(f"DR restore failed: {exc}")
        raise
