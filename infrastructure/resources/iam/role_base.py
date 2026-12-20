"""Shared factory for narrowly scoped Lambda execution roles."""
from aws_cdk import aws_iam as iam
from constructs import Construct


def create_lambda_execution_role(scope: Construct, construct_id: str, role_name: str) -> iam.Role:
    return iam.Role(
        scope,
        construct_id,
        role_name=role_name,
        assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        managed_policies=[
            iam.ManagedPolicy.from_aws_managed_policy_name(
                "service-role/AWSLambdaBasicExecutionRole"
            )
        ],
    )
