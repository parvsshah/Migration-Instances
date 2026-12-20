# Cloud Instance Mapper — four Lambda + SQS architecture

This CDK app deploys the no-login Cloud Instance Mapper backend as **four independently deployed Python 3.11 Lambda functions**, one SQS analysis queue with a dead-letter queue, a shared private S3 bucket, and a DynamoDB jobs table. It intentionally does not create API Gateway, Cognito, a VPC, or a NAT Gateway.

## Architecture

```text
React + Vite
  |-- Upload Function URL   --> Upload Lambda --> S3 presigned PUT + DynamoDB job
  |-- Analysis Function URL --> Analysis Lambda --SendMessage--> SQS analysis queue
  |                                                         |
  |                                                         +--> Analysis Lambda (SQS event source)
  |                                                               |-- S3 inventory read
  |                                                               |-- EC2 instance catalog
  |                                                               |-- AWS Pricing API
  |                                                               |-- S3 result JSON + DynamoDB status
  |-- Results Function URL  --> Results Lambda --> DynamoDB + S3 result JSON
  |-- Catalog Function URL  --> Catalog Lambda --> EC2 Describe APIs
```

The Analysis Lambda is deliberately used in two ways: its Function URL enqueues a job, while its SQS event-source mapping processes the queue message. **It does not invoke itself or any other Lambda.** SQS triggers the worker through the Lambda event source mapping, so the application execution roles need no `lambda:InvokeFunction` permission.

## Four Lambda functions

| Function | HTTP responsibility | Runtime responsibility | IAM access |
|---|---|---|---|
| `cloud-instance-mapper-upload` | Create upload job and presigned S3 PUT URL | None | S3 `PutObject` under `uploads/`; DynamoDB write |
| `cloud-instance-mapper-backend` (retains its existing physical name for stack-update compatibility) | Verify job capability token and enqueue message | Consume SQS, parse inventory, size servers, query EC2/Pricing, save results | SQS send/consume; S3 upload read/result write; DynamoDB read/write; EC2 describe; Pricing `GetProducts` |
| `cloud-instance-mapper-results` | Return queued/running/completed/failed status and results | None | DynamoDB read; S3 result read |
| `cloud-instance-mapper-catalog` | Return the EC2 catalog for a target region | None | EC2 describe only |

Each function has its own Function URL and CORS configuration. Set the exact frontend origin at synthesis/deployment time. Function URLs are public (`AuthType.NONE`); job capability tokens restrict access to a specific job, but they do not prevent public endpoint abuse. CORS is not authentication.

## Queue behavior

- Standard SQS queue with server-side SQS-managed encryption.
- Dedicated dead-letter queue (DLQ), 5 receives before redrive.
- Main-queue retention: 4 days; DLQ retention: 14 days.
- Batch size 1 and `ReportBatchItemFailures` enabled.
- Visibility timeout: 5,400 seconds (six times the analysis Lambda's 900-second timeout).
- The SQS body contains only the job ID; the caller's capability token is not placed on the queue.
- The analysis endpoint transitions the job to `queued` before sending. If the send fails, it attempts to return the job to `awaiting_upload`.
- The worker uses a conditional DynamoDB lease to reduce duplicate processing. Invalid inventory is marked failed; unexpected processing exceptions are retried and ultimately placed in the DLQ.

## Storage

- S3 bucket blocks public access, uses S3-managed encryption, enforces SSL, and is retained on stack deletion.
- Browser upload CORS permits the configured frontend origin and the `PUT` method.
- Uploaded inventories expire after 7 days; result documents expire after 30 days.
- DynamoDB uses on-demand billing, composite key (`job_id`, `user_id`), TTL, AWS-managed encryption, and point-in-time recovery. The existing storage stack IDs and table schema are preserved.

## Repository layout

```text
infrastructure/
├── app.py
├── cdk.json
├── requirements.txt
├── stacks/
│   ├── storage_stack.py
│   ├── compute_stack.py
│   └── api_stack.py
├── resources/
│   ├── api/function_url.py
│   ├── iam/
│   │   ├── role_base.py
│   │   ├── upload_execution_role.py
│   │   ├── analysis_execution_role.py
│   │   ├── results_execution_role.py
│   │   └── catalog_execution_role.py
│   ├── lambda_resources/
│   │   ├── function_base.py
│   │   ├── dependency_layer.py
│   │   ├── upload_function.py
│   │   ├── analysis_function.py
│   │   ├── results_function.py
│   │   └── catalog_function.py
│   ├── queues/analysis_queue.py
│   └── storage/
│       ├── inventory_bucket.py
│       └── jobs_table.py
└── scripts/build_lambda_layer.sh
```

## Prerequisites

- Node.js/npm for the React frontend.
- Python 3.11+ and AWS CDK v2 for infrastructure synthesis/deployment.
- AWS CLI configured for account access.
- AWS CDK bootstrap completed in the target account and region.
- No Docker is required. `openpyxl` and `et-xmlfile` are packaged in a local Lambda Layer.

## Build and validate locally

### 1. Build the Lambda dependency layer

From the project root:

```bash
cd infrastructure
chmod +x scripts/build_lambda_layer.sh
./scripts/build_lambda_layer.sh
cd ..
```

The script uses `python3` by default. To select another Python interpreter:

```bash
cd infrastructure
PYTHON_BIN=python3.11 ./scripts/build_lambda_layer.sh
cd ..
```

### 2. Install CDK dependencies and synthesize in us-east-1

```bash
cd infrastructure
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export AWS_DEFAULT_REGION=us-east-1
export CDK_DEFAULT_REGION=us-east-1
cdk synth --all -c frontendOrigin=http://localhost:5173
```

Review all three synthesized stack templates in `infrastructure/cdk.out/` before deployment. Synthesis does not create AWS resources.

### 3. Deploy (only after reviewing the diff)

```bash
cdk diff --all -c frontendOrigin=http://localhost:5173
cdk deploy --all -c frontendOrigin=http://localhost:5173
```

The app defaults to `us-east-1`; the explicit exports above make the intended region unambiguous. This updates the existing storage stack in place (the stack IDs and table/bucket construct IDs are retained), replaces the previous single-Lambda compute design with four functions and SQS, and updates the API stack to publish four Function URLs.

### 4. Configure the frontend

Copy the example file:

```bash
cd ../frontend
cp .env.example .env
```

Fill in the four Function URL outputs from `CloudInstanceMapperApiStack`:

- `UploadFunctionUrlOutput`
- `BackendFunctionUrlOutput` (Analysis)
- `ResultsFunctionUrlOutput`
- `CatalogFunctionUrlOutput`

Keep the trailing slash or omit it; both are accepted. Then run:

```bash
npm install
npm run dev
```

Open `http://localhost:5173`. Restart Vite after changing `.env`.

### 5. Verify the deployed resources

```bash
aws lambda list-functions --region us-east-1 \
  --query "Functions[?starts_with(FunctionName, 'cloud-instance-mapper-')].[FunctionName,Runtime,Timeout,MemorySize,Role]" \
  --output table

aws sqs get-queue-attributes \
  --queue-url <AnalysisQueueUrl-output> \
  --attribute-names VisibilityTimeout RedrivePolicy QueueArn \
  --region us-east-1
```

Then upload a small inventory, start analysis, and inspect:

```bash
aws logs tail /aws/lambda/cloud-instance-mapper-upload --since 10m --region us-east-1
aws logs tail /aws/lambda/cloud-instance-mapper-backend --since 10m --region us-east-1
aws logs tail /aws/lambda/cloud-instance-mapper-results --since 10m --region us-east-1
aws logs tail /aws/lambda/cloud-instance-mapper-catalog --since 10m --region us-east-1
```

## Frontend environment variables

```env
VITE_UPLOAD_FUNCTION_URL=https://<upload-id>.lambda-url.us-east-1.on.aws/
VITE_ANALYSIS_FUNCTION_URL=https://<analysis-id>.lambda-url.us-east-1.on.aws/
VITE_RESULTS_FUNCTION_URL=https://<results-id>.lambda-url.us-east-1.on.aws/
VITE_CATALOG_FUNCTION_URL=https://<catalog-id>.lambda-url.us-east-1.on.aws/
VITE_DEFAULT_REGION=ap-south-1
```

## Notes and operational cautions

- The package includes code and infrastructure, not deployed AWS resources or real Function URL values.
- No source change can guarantee that an AWS deployment will never fail: account quotas, bootstrap state, existing resource drift, IAM/SCP policies, API availability, and AWS service throttling are account/runtime dependent. The supplied validation steps are intended to catch code and template errors before deployment.
- Public Function URLs are not protected by CORS from non-browser callers. Add rate limiting/abuse controls and AWS Budgets alerts before broad public use.
- The queue/DLQ should be monitored. The DLQ is not a substitute for retry alarms or operational alerting.
- The worker uses On-Demand pricing in USD and the existing 730-hour monthly estimate. Missing or ambiguous prices remain unavailable rather than being fabricated.
