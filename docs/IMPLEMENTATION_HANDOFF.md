# Cloud Instance Mapper — Implementation Handoff

## Current architecture (authoritative)

Cloud Instance Mapper is a public, no-login React application backed by **one
Python 3.11 AWS Lambda function and one Lambda Function URL**. The Lambda
contains four internal operations, selected by HTTP path:

- `POST /upload` — create a job and return a presigned S3 upload URL.
- `POST /analysis` — queue analysis asynchronously on the same Lambda.
- `POST /results` — check job status and retrieve completed results.
- `POST /catalog` — retrieve the regional EC2 instance catalog.

The asynchronous analysis invocation uses an internal event marker and invokes
the same Lambda function ARN. This keeps the browser request short without
creating a second worker function.

Infrastructure is organized into three CDK stacks and separate resource files:

- `StorageStack`: S3 bucket and DynamoDB jobs table.
- `ComputeStack`: one Lambda function, one shared execution role, and the
  dependency Layer.
- `ApiStack`: one public Lambda Function URL.

No Cognito, API Gateway, VPC, NAT Gateway, Docker, or frontend AWS credentials
are part of the selected architecture. The browser uses the Function URL; the
Lambda execution role provides AWS service permissions.

## Important implementation decisions

- No login, signup, or OTP flow.
- One Lambda deployment unit; upload, analysis, results, and catalog remain
  separate Python handler modules for code organization, not separate AWS
  Lambda resources.
- Analysis is asynchronously invoked on the same Lambda. Its execution role
  must retain `lambda:InvokeFunction` permission on its own function ARN.
- Lambda is configured for 2048 MB memory and a 900-second timeout to support
  the analysis workload. All routes share these settings.
- One Function URL routes requests by `rawPath`: `/upload`, `/analysis`,
  `/results`, and `/catalog`.
- Frontend configuration uses only `VITE_LAMBDA_FUNCTION_URL`.
- The Lambda dependency Layer is packaged locally; Docker is not required.
- Default AWS region is `ap-south-1`.
- The shared IAM role is retained for this learning project. It is broader than
  least privilege and should be reviewed before production.
- The public Function URL uses `AuthType.NONE`. CORS is not authentication.
  Capability tokens protect job-specific reads and writes, but do not prevent
  endpoint abuse or unexpected AWS charges. Add rate limiting/abuse controls,
  monitoring, and AWS Budgets alerts before broad public launch.
- No AWS resources have been deployed as part of this implementation.

## Current validation

- Backend unit tests: run from `backend/` with `PYTHONPATH=. pytest -q`.
- Infrastructure Python compilation: `python -m compileall -q infrastructure`.
- CDK synthesis must be run in the user's infrastructure virtual environment
  after building the local dependency Layer.
- Do not deploy until the synthesized templates and permissions are reviewed.

## Local commands

```bash
cd infrastructure
source .venv/bin/activate
./scripts/build_lambda_layer.sh
cdk synth -c frontendOrigin=http://localhost:5173
```

Frontend `.env`:

```env
VITE_LAMBDA_FUNCTION_URL=https://<function-url-id>.lambda-url.<region>.on.aws/
```

The frontend appends the operation path to this base URL.

## Remaining checks before deployment

1. Run CDK synthesis in the user's environment and inspect all three templates.
2. Run `npm install` and `npm run build` in `frontend/`.
3. Verify the single Function URL routes and asynchronous self-invocation in an
   AWS test environment before public release.
4. Review Lambda timeout, memory, reserved concurrency, and cost implications.
5. Add robust abuse controls and monitoring for the unauthenticated endpoint.
