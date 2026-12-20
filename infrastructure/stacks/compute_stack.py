"""Compute resources: four independently deployed Lambda functions and SQS."""
from pathlib import Path

from aws_cdk import CfnOutput, Stack, aws_lambda_event_sources as event_sources
from constructs import Construct

from resources.iam.analysis_execution_role import AnalysisExecutionRole
from resources.iam.catalog_execution_role import CatalogExecutionRole
from resources.iam.results_execution_role import ResultsExecutionRole
from resources.iam.upload_execution_role import UploadExecutionRole
from resources.lambda_resources.analysis_function import AnalysisFunction
from resources.lambda_resources.catalog_function import CatalogFunction
from resources.lambda_resources.dependency_layer import DependencyLayer
from resources.lambda_resources.results_function import ResultsFunction
from resources.lambda_resources.upload_function import UploadFunction
from resources.queues.analysis_queue import AnalysisQueue


class ComputeStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, inventory_bucket, jobs_table, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        project_root = Path(__file__).resolve().parents[2]
        backend_path = project_root / "backend"
        layer_path = backend_path / "lambda-layer"

        common_environment = {
            "BUCKET_NAME": inventory_bucket.bucket_name,
            "TABLE_NAME": jobs_table.table_name,
            "DEFAULT_REGION": self.region,
            "MAX_UPLOAD_BYTES": str(10 * 1024 * 1024),
            "MAX_RECORDS_PER_JOB": "100",
            "JOB_TTL_SECONDS": str(24 * 60 * 60),
            "MAPPER_MAX_PRICED_CANDIDATES": "40",
            "LOG_LEVEL": "INFO",
        }

        queue_resource = AnalysisQueue(self, "AnalysisQueue")
        self.analysis_queue = queue_resource.queue
        self.dead_letter_queue = queue_resource.dead_letter_queue

        layer_resource = DependencyLayer(self, "PythonDependenciesLayer", layer_path=layer_path)
        self.dependency_layer = layer_resource.layer

        upload_role = UploadExecutionRole(
            self, "UploadExecutionRole", bucket=inventory_bucket, table=jobs_table
        ).role
        analysis_role = AnalysisExecutionRole(
            self, "AnalysisExecutionRole", bucket=inventory_bucket,
            table=jobs_table, queue=self.analysis_queue,
        ).role
        results_role = ResultsExecutionRole(
            self, "ResultsExecutionRole", bucket=inventory_bucket, table=jobs_table
        ).role
        catalog_role = CatalogExecutionRole(self, "CatalogExecutionRole").role

        self.upload_function = UploadFunction(
            self, "UploadFunction", backend_path=backend_path, role=upload_role,
            layer=self.dependency_layer, environment=common_environment,
        ).function
        # Keep the original construct path and physical name for the existing
        # analysis Lambda so the API stack's current Function URL target ARN
        # remains stable during this stack migration.
        self.analysis_function = AnalysisFunction(
            self, "MapperFunction", backend_path=backend_path, role=analysis_role,
            layer=self.dependency_layer,
            environment={
                **common_environment,
                "ANALYSIS_QUEUE_URL": self.analysis_queue.queue_url,
                "MAX_ANALYSIS_ATTEMPTS": "5",
                "ANALYSIS_LEASE_SECONDS": "1800",
            },
        ).function
        self.results_function = ResultsFunction(
            self, "ResultsFunction", backend_path=backend_path, role=results_role,
            layer=self.dependency_layer, environment=common_environment,
        ).function
        self.catalog_function = CatalogFunction(
            self, "CatalogFunction", backend_path=backend_path, role=catalog_role,
            layer=self.dependency_layer, environment=common_environment,
        ).function

        # The same analysis function has an HTTP Function URL for enqueueing and
        # an SQS event source for processing. No Lambda self-invocation permission
        # is required anywhere in this architecture.
        self.analysis_function.add_event_source(
            event_sources.SqsEventSource(
                self.analysis_queue,
                batch_size=1,
                report_batch_item_failures=True,
            )
        )

        # Preserve the existing output ID consumed by deployment scripts.
        CfnOutput(self, "MapperFunctionName", value=self.analysis_function.function_name)
        CfnOutput(self, "UploadFunctionName", value=self.upload_function.function_name)
        CfnOutput(self, "AnalysisFunctionName", value=self.analysis_function.function_name)
        CfnOutput(self, "ResultsFunctionName", value=self.results_function.function_name)
        CfnOutput(self, "CatalogFunctionName", value=self.catalog_function.function_name)
        CfnOutput(self, "AnalysisQueueUrl", value=self.analysis_queue.queue_url)
        CfnOutput(self, "AnalysisDeadLetterQueueUrl", value=self.dead_letter_queue.queue_url)
