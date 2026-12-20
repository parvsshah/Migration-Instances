"""Private S3 bucket for uploaded inventories and generated results."""
from aws_cdk import Duration, RemovalPolicy, aws_s3 as s3
from constructs import Construct

class InventoryBucket(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, frontend_origin: str) -> None:
        super().__init__(scope, construct_id)
        self.bucket = s3.Bucket(
            self,
            "Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            removal_policy=RemovalPolicy.RETAIN,
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.PUT],
                    allowed_origins=[frontend_origin],
                    allowed_headers=["Content-Type"],
                    exposed_headers=["ETag"],
                    max_age=3000,
                )
            ],
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="ExpireUploadedInventories",
                    prefix="uploads/",
                    expiration=Duration.days(7),
                ),
                s3.LifecycleRule(
                    id="ExpireAnalysisResults",
                    prefix="results/",
                    expiration=Duration.days(30),
                ),
            ],
        )
