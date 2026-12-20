"""Public read-only EC2 catalog Lambda handler."""
import json
import logging
import os

from services.ec2_catalog_service import EC2CatalogError, get_instance_catalog
from functions.http_utils import parse_function_url_payload
from utils.constants import DEFAULT_REGION
from utils.response_utils import error_response, success_response

logger = logging.getLogger(__name__)
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


def lambda_handler(event, context):
    event, http_error = parse_function_url_payload(event or {})
    if http_error:
        return http_error
    region = event.get("region") or os.getenv("DEFAULT_REGION", DEFAULT_REGION)
    refresh = event.get("refresh") is True
    try:
        instances = get_instance_catalog(region, refresh=refresh)
        return success_response({
            "region": region,
            "count": len(instances),
            "instances": [instance.to_dict() for instance in instances],
        })
    except ValueError as exc:
        return error_response(str(exc), 400)
    except EC2CatalogError as exc:
        logger.warning("EC2 catalog request failed: %s", exc)
        return error_response(str(exc), 502)
    except Exception:
        logger.exception("Unexpected catalog handler failure")
        return error_response("Unable to retrieve the EC2 catalog right now.", 500)
