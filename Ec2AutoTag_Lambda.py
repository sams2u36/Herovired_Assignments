import boto3
from datetime import datetime, timezone

ec2 = boto3.client('ec2')

def lambda_handler(event, context):
    print(f"Received EventBridge event: {event}")

    try:
        # 1. Extract instance ID and state from the EventBridge event
        detail = event.get('detail', {})
        instance_id = detail.get('instance-id')
        state = detail.get('state')

        if not instance_id:
            raise ValueError("No instance-id found in event payload.")

        # 2. Describe the instance to log current metadata and confirm existence
        desc_response = ec2.describe_instances(InstanceIds=[instance_id])
        instance_info = desc_response['Reservations'][0]['Instances'][0]
        instance_type = instance_info.get('InstanceType', 'unknown')

        # 3. Prepare tags with current UTC date and custom tracking tags
        launch_date = datetime.now(timezone.utc).strftime('%Y-%m-%d')
        tags_to_apply = [
            {'Key': 'LaunchDate', 'Value': launch_date},
            {'Key': 'Environment', 'Value': 'Development'},
            {'Key': 'ManagedBy', 'Value': 'Lambda-AutoTag'}
        ]

        # 4. Apply tags to the EC2 instance
        ec2.create_tags(
            Resources=[instance_id],
            Tags=tags_to_apply
        )

        confirmation = (
            f"[TAGGED] Successfully applied tags {tags_to_apply} "
            f"to EC2 Instance {instance_id} (Type: {instance_type}, State: {state})"
        )
        print(confirmation)

        return {
            'statusCode': 200,
            'instance_id': instance_id,
            'applied_tags': tags_to_apply,
            'message': confirmation
        }

    except Exception as e:
        print(f"Error auto-tagging instance: {str(e)}")
        raise e
