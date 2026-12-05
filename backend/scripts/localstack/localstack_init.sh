
#!/usr/bin/env bash

set -euo pipefail

# Configuration
LOCALSTACK_ENDPOINT="${LOCALSTACK_ENDPOINT:-http://localhost:4566}"
AWS_REGION="${AWS_REGION:-ap-south-1}"
BUCKET_NAME="${BUCKET_NAME:-requirements}"

export AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-test}"
export AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-test}"
export AWS_DEFAULT_REGION="$AWS_REGION"

echo "Checking LocalStack availability..."

if ! curl -fsS "${LOCALSTACK_ENDPOINT}/_localstack/health" > /dev/null; then
    echo "ERROR: LocalStack is not available at ${LOCALSTACK_ENDPOINT}"
    exit 1
fi

echo "LocalStack is available."

# Check if bucket already exists
echo "Checking bucket: ${BUCKET_NAME}"

if aws --endpoint-url="$LOCALSTACK_ENDPOINT" \
    s3api head-bucket --bucket "$BUCKET_NAME" 2>/dev/null; then

    echo "Bucket already exists: ${BUCKET_NAME}"

else
    echo "Creating bucket: ${BUCKET_NAME}"

    aws --endpoint-url="$LOCALSTACK_ENDPOINT" \
        s3api create-bucket \
        --bucket "$BUCKET_NAME" \
        --region "$AWS_REGION" \
        --create-bucket-configuration LocationConstraint="$AWS_REGION"

    echo "Bucket created successfully."
fi

# Verify bucket existence
echo "Verifying bucket..."

if aws --endpoint-url="$LOCALSTACK_ENDPOINT" \
    s3api head-bucket --bucket "$BUCKET_NAME"; then

    echo "SUCCESS: Bucket '${BUCKET_NAME}' exists in LocalStack."
else
    echo "ERROR: Bucket verification failed."
    exit 1
fi
