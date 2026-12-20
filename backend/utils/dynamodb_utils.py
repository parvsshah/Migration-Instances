import boto3
import os
from botocore.exceptions import ClientError
from typing import Optional

def get_dynamodb_client():
    return boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "ap-south-1"))

def get_table(table_name: str = None):
    table_name = table_name or os.environ.get("TABLE_NAME", "cloud-instance-mapper-jobs")
    db = get_dynamodb_client()
    return db.Table(table_name)

def put_item(item: dict, table_name: str = None) -> bool:
    try:
        table = get_table(table_name)
        table.put_item(Item=item)
        return True
    except ClientError as e:
        print(f"DynamoDB put_item error: {e.response['Error']['Message']}")
        return False

def get_item(key: dict, table_name: str = None) -> Optional[dict]:
    try:
        table = get_table(table_name)
        response = table.get_item(Key=key)
        return response.get("Item")
    except ClientError as e:
        print(f"DynamoDB get_item error: {e.response['Error']['Message']}")
        return None

def update_item(key: dict, update_expression: str, expression_values: dict, table_name: str = None) -> bool:
    try:
        table = get_table(table_name)
        table.update_item(
            Key=key,
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values,
        )
        return True
    except ClientError as e:
        print(f"DynamoDB update_item error: {e.response['Error']['Message']}")
        return False

def query_by_user(user_id: str, limit: int = 20, table_name: str = None) -> list:
    try:
        table = get_table(table_name)
        response = table.query(
            IndexName="user-id-index",
            KeyConditionExpression="user_id = :uid",
            ExpressionAttributeValues={":uid": user_id},
            Limit=limit,
            ScanIndexForward=False,
        )
        return response.get("Items", [])
    except ClientError as e:
        print(f"DynamoDB query error: {e.response['Error']['Message']}")
        return []
