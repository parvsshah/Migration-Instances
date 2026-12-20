#!/usr/bin/env python3
"""Cloud Instance Mapper CDK application."""
import os
import aws_cdk as cdk

from stacks.api_stack import ApiStack
from stacks.compute_stack import ComputeStack
from stacks.storage_stack import StorageStack

app = cdk.App()
account = os.environ.get("CDK_DEFAULT_ACCOUNT") or os.environ.get("AWS_ACCOUNT_ID")
region = (
    os.environ.get("CDK_DEFAULT_REGION")
    or os.environ.get("AWS_DEFAULT_REGION")
    or "us-east-1"
)
environment = cdk.Environment(account=account, region=region)

frontend_origin = app.node.try_get_context("frontendOrigin") or "http://localhost:5173"
if not isinstance(frontend_origin, str) or not frontend_origin.startswith(("http://", "https://")):
    raise ValueError("CDK context frontendOrigin must be a single http:// or https:// origin")

storage_stack = StorageStack(
    app, "CloudInstanceMapperStorageStack", frontend_origin=frontend_origin,
    env=environment, description="S3 and DynamoDB storage for Cloud Instance Mapper",
)
compute_stack = ComputeStack(
    app, "CloudInstanceMapperComputeStack",
    inventory_bucket=storage_stack.inventory_bucket,
    jobs_table=storage_stack.jobs_table,
    env=environment,
    description="Four backend Lambdas and SQS analysis processing for Cloud Instance Mapper",
)
api_stack = ApiStack(
    app, "CloudInstanceMapperApiStack", frontend_origin=frontend_origin,
    upload_function=compute_stack.upload_function,
    analysis_function=compute_stack.analysis_function,
    results_function=compute_stack.results_function,
    catalog_function=compute_stack.catalog_function,
    env=environment,
    description="Public Function URLs for Cloud Instance Mapper API functions",
)
compute_stack.add_dependency(storage_stack)
api_stack.add_dependency(compute_stack)

app.synth()
