"""EC2 catalog API Lambda resource."""
from pathlib import Path
from aws_cdk import aws_iam as iam, aws_lambda as lambda_
from constructs import Construct
from .function_base import create_backend_function


class CatalogFunction(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, backend_path: Path, role: iam.IRole, layer: lambda_.ILayerVersion, environment: dict[str, str]) -> None:
        super().__init__(scope, construct_id)
        self.function = create_backend_function(
            self, "Function", backend_path=backend_path,
            function_name="cloud-instance-mapper-catalog",
            handler="functions.catalog.handler.lambda_handler", role=role, layer=layer,
            environment=environment, timeout_seconds=180, memory_mb=1024,
            description="Return the EC2 instance catalog for a selected AWS region",
        )
