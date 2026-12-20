"""Execution role for the SQS-backed analysis worker."""
from aws_cdk import aws_dynamodb as dynamodb, aws_iam as iam, aws_s3 as s3, aws_sqs as sqs
from constructs import Construct
from .role_base import create_lambda_execution_role


class AnalysisExecutionRole(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        bucket: s3.IBucket,
        table: dynamodb.ITable,
        queue: sqs.IQueue,
    ) -> None:
        super().__init__(scope, construct_id)
        self.role = create_lambda_execution_role(self, "Role", "cloud-instance-mapper-analysis-role")
        bucket.grant_read(self.role, "uploads/*")
        bucket.grant_put(self.role, "results/*")
        table.grant_read_write_data(self.role)
        queue.grant_send_messages(self.role)
        queue.grant_consume_messages(self.role)
        self.role.add_to_policy(
            iam.PolicyStatement(
                sid="DescribeEC2Catalog",
                actions=["ec2:DescribeInstanceTypes", "ec2:DescribeInstanceTypeOfferings"],
                resources=["*"],
            )
        )
        self.role.add_to_policy(
            iam.PolicyStatement(
                sid="ReadEC2OnDemandPricing",
                actions=["pricing:GetProducts"],
                resources=["*"],
            )
        )
