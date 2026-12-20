
"""API stack: public Function URLs for all four backend Lambdas."""

from aws_cdk import CfnOutput, Stack
from constructs import Construct

from resources.api.function_url import PublicFunctionUrl


class ApiStack(Stack):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        frontend_origin: str,
        upload_function,
        analysis_function,
        results_function,
        catalog_function,
        **kwargs,
    ) -> None:

        super().__init__(scope, construct_id, **kwargs)

        # -------------------------------------------------
        # ANALYSIS FUNCTION URL
        # Preserve the existing construct ID and output ID.
        # -------------------------------------------------

        analysis_url_construct = PublicFunctionUrl(
            self,
            "BackendFunctionUrl",
            function=analysis_function,
            frontend_origin=frontend_origin,
        )

        self.analysis_url = (
            analysis_url_construct.url.attr_function_url
        )

        CfnOutput(
            self,
            "BackendFunctionUrlOutput",
            value=self.analysis_url,
        )

        # -------------------------------------------------
        # OTHER THREE FUNCTION URLS
        # -------------------------------------------------

        functions = {
            "Upload": upload_function,
            "Results": results_function,
            "Catalog": catalog_function,
        }

        self.function_urls = {
            "analysis": self.analysis_url,
        }

        for name, function in functions.items():

            url_construct = PublicFunctionUrl(
                self,
                f"{name}FunctionUrl",
                function=function,
                frontend_origin=frontend_origin,
            )

            function_url = (
                url_construct.url.attr_function_url
            )

            self.function_urls[name.lower()] = function_url

            CfnOutput(
                self,
                f"{name}FunctionUrlOutput",
                value=function_url,
            )
