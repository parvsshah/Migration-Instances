"""Common packaging and defaults for the four independently deployed Lambdas."""
from pathlib import Path
from aws_cdk import Duration, aws_iam as iam, aws_lambda as lambda_
from constructs import Construct


def create_backend_function(
    scope: Construct,
    construct_id: str,
    *,
    backend_path: Path,
    function_name: str,
    handler: str,
    role: iam.IRole,
    layer: lambda_.ILayerVersion,
    environment: dict[str, str],
    timeout_seconds: int,
    memory_mb: int,
    description: str,
) -> lambda_.Function:
    return lambda_.Function(
        scope,
        construct_id,
        function_name=function_name,
        runtime=lambda_.Runtime.PYTHON_3_11,
        handler=handler,
        code=lambda_.Code.from_asset(
            str(backend_path),
            exclude=[
                "tests/**",
                "lambda-layer/**",
                "**/__pycache__/**",
                "**/*.pyc",
                ".pytest_cache/**",
                ".venv/**",
                "venv/**",
                "dist/**",
            ],
        ),
        role=role,
        layers=[layer],
        environment=environment,
        timeout=Duration.seconds(timeout_seconds),
        memory_size=memory_mb,
        description=description,
    )
