"""Storage resources: S3 inventory bucket and DynamoDB jobs table."""
from aws_cdk import CfnOutput, Stack
from constructs import Construct
from resources.storage.inventory_bucket import InventoryBucket
from resources.storage.jobs_table import JobsTable

class StorageStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, frontend_origin: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        bucket_resource = InventoryBucket(self, "InventoryBucket", frontend_origin=frontend_origin)
        table_resource = JobsTable(self, "JobsTable")
        self.inventory_bucket = bucket_resource.bucket
        self.jobs_table = table_resource.table
        CfnOutput(self, "BucketName", value=self.inventory_bucket.bucket_name)
        CfnOutput(self, "TableName", value=self.jobs_table.table_name)
