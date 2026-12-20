"""Public Function URL with one explicitly configured frontend CORS origin."""
from aws_cdk import aws_lambda as lambda_
from constructs import Construct


class PublicFunctionUrl(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, function: lambda_.IFunction, frontend_origin: str) -> None:
        super().__init__(scope, construct_id)
        self.url = lambda_.CfnUrl(
            self,
            "Url",
            auth_type="NONE",
            target_function_arn=function.function_arn,
            cors=lambda_.CfnUrl.CorsProperty(
                allow_origins=[frontend_origin],
                allow_methods=["POST"],
                allow_headers=["content-type"],
                max_age=3600,
            ),
        )
        lambda_.CfnPermission(
            self,
            "PublicUrlInvokePermission",
            action="lambda:InvokeFunctionUrl",
            function_name=function.function_arn,
            principal="*",
            function_url_auth_type="NONE",
        )
        lambda_.CfnPermission(
            self,
            "PublicFunctionInvokePermission",
            action="lambda:InvokeFunction",
            function_name=function.function_arn,
            principal="*",
            invoked_via_function_url=True,
        )
