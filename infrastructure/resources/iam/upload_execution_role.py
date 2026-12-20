"""Execution role for upload URL creation and job metadata creation."""
from aws_cdk import aws_dynamodb as dynamodb, aws_s3 as s3
from constructs import Construct
from .role_base import create_lambda_execution_role


class UploadExecutionRole(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, bucket: s3.IBucket, table: dynamodb.ITable) -> None:
        super().__init__(scope, construct_id)
        self.role = create_lambda_execution_role(self, "Role", "cloud-instance-mapper-upload-role")
        bucket.grant_put(self.role, "uploads/*")
        table.grant_write_data(self.role)
