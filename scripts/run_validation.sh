#!/bin/bash
#
# Run Great Expectations validation against processed Parquet data
#
# This script executes the validation pipeline and generates a report.
# It exits with code 0 on success, 1 on failure.
#

set -e

echo "========================================"
echo "Data Quality Validation Pipeline"
echo "========================================"

# Source environment variables
if [ -f .env ]; then
    echo "Loading environment from .env"
    set -a
    source .env
    set +a
fi

# Set defaults
OUTPUT_PROCESSED_PATH="${OUTPUT_PROCESSED_PATH:=./output/processed/}"
GE_DIR="${GE_DIR:=./great_expectations}"

echo "Configuration:"
echo "  Output Path: $OUTPUT_PROCESSED_PATH"
echo "  GE Dir: $GE_DIR"

# Check if processed data exists
if [ ! -d "$OUTPUT_PROCESSED_PATH" ] || [ -z "$(find "$OUTPUT_PROCESSED_PATH" -type f -name "*.parquet" 2>/dev/null)" ]; then
    echo "Error: No processed Parquet files found at $OUTPUT_PROCESSED_PATH"
    echo "Please run transform_data.py first"
    exit 1
fi

echo ""
echo "Running validation..."
python scripts/run_validation.py

VALIDATION_EXIT_CODE=$?

echo ""
if [ $VALIDATION_EXIT_CODE -eq 0 ]; then
    echo "✓ Validation passed successfully"
    echo "Data is ready for synchronization to S3"
    exit 0
else
    echo "✗ Validation failed"
    echo "Please review the validation report for details"
    exit 1
fi
