"""Results API Lambda resource."""
from pathlib import Path
from aws_cdk import aws_iam as iam, aws_lambda as lambda_
from constructs import Construct
from .function_base import create_backend_function


class ResultsFunction(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, backend_path: Path, role: iam.IRole, layer: lambda_.ILayerVersion, environment: dict[str, str]) -> None:
        super().__init__(scope, construct_id)
        self.function = create_backend_function(
            self, "Function", backend_path=backend_path,
            function_name="cloud-instance-mapper-results",
            handler="functions.results.handler.lambda_handler", role=role, layer=layer,
            environment=environment, timeout_seconds=30, memory_mb=512,
            description="Retrieve job status and capability-protected analysis results",
        )
