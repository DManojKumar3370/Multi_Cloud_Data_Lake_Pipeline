#!/usr/bin/env bash
"""
End-to-End Multi-Cloud Data Pipeline Deployment

This script orchestrates the complete pipeline:
1. Generate clickstream events
2. Transform JSON to Parquet
3. Validate data quality
4. Upload to GCS
5. Sync from GCS to S3
6. Deploy Redshift Spectrum tables
7. Test queries

Prerequisites:
- Docker Desktop running
- .env file configured with credentials
- GCP project with GCS bucket
- AWS account with S3 bucket
- Redshift cluster deployed
"""

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

check_docker() {
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed or not in PATH"
        exit 1
    fi
    
    if ! docker ps &> /dev/null; then
        log_error "Docker daemon is not running. Please start Docker Desktop."
        exit 1
    fi
    
    log_info "Docker is running"
}

check_env() {
    if [ ! -f "$ENV_FILE" ]; then
        log_error ".env file not found at $ENV_FILE"
        log_info "Run: cp .env.example .env"
        exit 1
    fi
    
    log_info ".env file found"
}

build_image() {
    log_info "Building Docker image..."
    make build
    log_info "Docker image built successfully"
}

run_pipeline_stage() {
    local stage=$1
    local command=$2
    
    log_info "Running: $stage"
    make "$command"
    log_info "$stage completed successfully"
}

main() {
    echo "========================================================================"
    echo "Multi-Cloud Data Lake Pipeline - End-to-End Deployment"
    echo "========================================================================"
    echo ""
    
    # Validate prerequisites
    log_info "Checking prerequisites..."
    check_docker
    check_env
    echo ""
    
    # Build Docker image
    log_info "Building Docker image..."
    build_image
    echo ""
    
    # Run pipeline stages
    log_info "Starting pipeline stages..."
    echo ""
    
    run_pipeline_stage "Stage 1: Event Generation" "generate"
    echo ""
    
    run_pipeline_stage "Stage 2: Data Transformation" "transform"
    echo ""
    
    run_pipeline_stage "Stage 3: Data Quality Validation" "validate"
    echo ""
    
    run_pipeline_stage "Stage 4: Upload to GCS" "upload"
    echo ""
    
    run_pipeline_stage "Stage 5: Sync GCS to S3" "sync"
    echo ""
    
    run_pipeline_stage "Stage 6: Deploy Redshift Spectrum" "deploy"
    echo ""
    
    # Success
    echo "========================================================================"
    echo -e "${GREEN}✓ End-to-end pipeline deployment completed successfully!${NC}"
    echo "========================================================================"
    echo ""
    echo "Next steps:"
    echo "  1. Verify data in GCS: gsutil ls -r gs://YOUR_BUCKET/processed/"
    echo "  2. Verify data in S3: aws s3 ls s3://YOUR_BUCKET/processed/ --recursive"
    echo "  3. Query Redshift Spectrum:"
    echo "     SELECT COUNT(*) FROM spectrum_schema.clickstream_processed;"
    echo ""
}

main "$@"
