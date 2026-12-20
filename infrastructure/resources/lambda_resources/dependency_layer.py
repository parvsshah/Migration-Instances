"""Pre-packaged Python dependency layer; no Docker bundling is used."""
from pathlib import Path
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

class DependencyLayer(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, layer_path: Path) -> None:
        super().__init__(scope, construct_id)
        python_dir = layer_path / "python"
        python_dir.mkdir(parents=True, exist_ok=True)
        (python_dir / ".gitkeep").touch(exist_ok=True)
        self.layer = lambda_.LayerVersion(
            self,
            "Layer",
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_11],
            description="XLSX parsing dependencies (openpyxl) for Cloud Instance Mapper",
            code=lambda_.Code.from_asset(str(layer_path)),
        )
