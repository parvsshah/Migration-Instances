"""Execution role for the read-only EC2 instance catalog endpoint."""
from aws_cdk import aws_iam as iam
from constructs import Construct
from .role_base import create_lambda_execution_role


class CatalogExecutionRole(Construct):
    def __init__(self, scope: Construct, construct_id: str) -> None:
        super().__init__(scope, construct_id)
        self.role = create_lambda_execution_role(self, "Role", "cloud-instance-mapper-catalog-role")
        self.role.add_to_policy(
            iam.PolicyStatement(
                sid="DescribeEC2Catalog",
                actions=["ec2:DescribeInstanceTypes", "ec2:DescribeInstanceTypeOfferings"],
                resources=["*"],
            )
        )
