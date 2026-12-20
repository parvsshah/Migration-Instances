"""Read-only execution role for job status and completed results retrieval."""
from aws_cdk import aws_dynamodb as dynamodb, aws_s3 as s3
from constructs import Construct
from .role_base import create_lambda_execution_role


class ResultsExecutionRole(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, bucket: s3.IBucket, table: dynamodb.ITable) -> None:
        super().__init__(scope, construct_id)
        self.role = create_lambda_execution_role(self, "Role", "cloud-instance-mapper-results-role")
        bucket.grant_read(self.role, "results/*")
        table.grant_read_data(self.role)
