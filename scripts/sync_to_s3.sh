#!/bin/bash
#
# Synchronize processed data from GCS to S3 using rclone
#
# This script uses rclone to sync data from Google Cloud Storage (GCS)
# to Amazon S3, preserving the Hive-style partition structure.
#
# Prerequisites:
#   - rclone installed and configured
#   - rclone remotes 'gcs' and 's3' configured
#   - AWS and GCP credentials available

set -e

echo "========================================"
echo "Cross-Cloud Data Synchronization"
echo "========================================"

# Source environment variables
if [ -f .env ]; then
    echo "Loading environment from .env"
    set -a
    source .env
    set +a
fi

# Set defaults
GCS_PROCESSED_PATH="${GCS_PROCESSED_PATH:=gs://your-bucket/processed/}"
S3_LANDING_PATH="${S3_LANDING_PATH:=s3://your-bucket/processed/}"
LOCAL_PROCESSED_PATH="${OUTPUT_PROCESSED_PATH:=./output/processed/}"

echo "Configuration:"
echo "  GCS Source: $GCS_PROCESSED_PATH"
echo "  S3 Destination: $S3_LANDING_PATH"
echo "  Local Path: $LOCAL_PROCESSED_PATH"

# Check if rclone is installed
if ! command -v rclone &> /dev/null; then
    echo "Error: rclone is not installed"
    echo "Please install rclone from https://rclone.org/install/"
    exit 1
fi

echo ""
echo "rclone version: $(rclone version | head -n 1)"

# Determine source and destination
# If GCS_PROCESSED_PATH starts with gs://, use it; otherwise use local path
SOURCE_PATH="$GCS_PROCESSED_PATH"
if [[ ! "$GCS_PROCESSED_PATH" =~ ^gs:// ]]; then
    echo "GCS path not configured, using local path for sync"
    SOURCE_PATH="$LOCAL_PROCESSED_PATH"
fi

DEST_PATH="$S3_LANDING_PATH"
if [[ ! "$S3_LANDING_PATH" =~ ^s3:// ]]; then
    echo "Error: S3 destination path not configured"
    exit 1
fi

echo ""
echo "Synchronizing data from $SOURCE_PATH to $DEST_PATH"
echo "This may take a few minutes..."
echo ""

# Perform the sync
# --delete: Remove files in destination that don't exist in source
# -v: Verbose output
# -P: Show progress
rclone sync "$SOURCE_PATH" "$DEST_PATH" \
    --delete \
    -v \
    -P \
    --transfers 4 \
    --checkers 8 \
    2>&1

SYNC_EXIT_CODE=$?

echo ""
if [ $SYNC_EXIT_CODE -eq 0 ]; then
    echo "✓ Synchronization completed successfully"
    echo "Data is now available in S3 at $DEST_PATH"
    
    # Show sync statistics
    echo ""
    echo "Running verification..."
    rclone check "$SOURCE_PATH" "$DEST_PATH" -v 2>&1 | head -20
    
    exit 0
else
    echo "✗ Synchronization failed"
    echo "Check your rclone configuration and AWS/GCP credentials"
    exit 1
fi
