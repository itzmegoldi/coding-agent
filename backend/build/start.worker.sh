
#!/bin/bash
set -euo pipefail

exec celery \
    --app=src.worker.celery_app:celery_app \
    worker \
    --loglevel="${CELERY_LOG_LEVEL:-INFO}" \
    --pool="${CELERY_POOL:-prefork}" \
    --concurrency="${CELERY_CONCURRENCY:-2}" \
    --queues="${CELERY_QUEUES:-default,requirement,planning,build}"
