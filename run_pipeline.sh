#!/bin/bash
#
# Complete pipeline orchestration script
# Runs all stages of the multi-cloud data lake pipeline
#
# Usage: ./run_pipeline.sh [--skip-generation]
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
SKIP_GENERATION=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-generation)
            SKIP_GENERATION=true
            shift
            ;;
        *)
            echo "Unknown argument: $1"
            exit 1
            ;;
    esac
done

echo -e "${GREEN}==========================================${NC}"
echo -e "${GREEN}Multi-Cloud Data Lake Pipeline Orchestration${NC}"
echo -e "${GREEN}==========================================${NC}"
echo ""

# Load environment
if [ -f .env ]; then
    echo "Loading environment configuration..."
    set -a
    source .env
    set +a
    echo -e "${GREEN}✓ Environment loaded${NC}"
else
    echo -e "${RED}✗ .env file not found${NC}"
    echo "Please copy .env.example to .env and configure your settings"
    exit 1
fi

# Check Docker
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}✗ Docker Compose is not installed${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}Building Docker image...${NC}"
docker-compose build --quiet
echo -e "${GREEN}✓ Docker image built${NC}"

echo ""

# Stage 1: Generate Events
if [ "$SKIP_GENERATION" = false ]; then
    echo -e "${YELLOW}[1/4] Generating clickstream events...${NC}"
    docker-compose run --rm app python scripts/generate_events.py
    GENERATION_EXIT=$?
    if [ $GENERATION_EXIT -ne 0 ]; then
        echo -e "${RED}✗ Event generation failed${NC}"
        exit 1
    fi
    echo -e "${GREEN}✓ Event generation completed${NC}"
else
    echo -e "${YELLOW}[1/4] Skipping event generation${NC}"
fi

echo ""

# Stage 2: Transform Data
echo -e "${YELLOW}[2/4] Transforming data to Parquet...${NC}"
docker-compose run --rm app python scripts/transform_data.py
TRANSFORM_EXIT=$?
if [ $TRANSFORM_EXIT -ne 0 ]; then
    echo -e "${RED}✗ Data transformation failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Data transformation completed${NC}"

echo ""

# Stage 3: Validate Quality
echo -e "${YELLOW}[3/4] Running data quality validation...${NC}"
docker-compose run --rm app python scripts/run_validation.py
VALIDATION_EXIT=$?
if [ $VALIDATION_EXIT -ne 0 ]; then
    echo -e "${RED}✗ Data validation failed${NC}"
    echo "Please review the validation report before proceeding"
    exit 1
fi
echo -e "${GREEN}✓ Data validation passed${NC}"

echo ""

# Stage 4: Sync to S3
echo -e "${YELLOW}[4/4] Syncing data to S3...${NC}"

# Check if rclone is configured
if [ -z "$GCS_PROCESSED_PATH" ] || [ -z "$S3_LANDING_PATH" ]; then
    echo -e "${YELLOW}⚠ Cloud credentials not fully configured${NC}"
    echo "Skipping S3 sync. To enable:"
    echo "  1. Configure .env with GCS_PROCESSED_PATH and S3_LANDING_PATH"
    echo "  2. Run: docker-compose run --rm app bash scripts/sync_to_s3.sh"
    SYNC_EXIT=0
else
    docker-compose run --rm app bash scripts/sync_to_s3.sh
    SYNC_EXIT=$?
    if [ $SYNC_EXIT -ne 0 ]; then
        echo -e "${RED}✗ S3 sync failed${NC}"
        echo "Verify rclone configuration and AWS credentials"
        exit 1
    fi
fi
echo -e "${GREEN}✓ S3 sync completed${NC}"

echo ""
echo -e "${GREEN}==========================================${NC}"
echo -e "${GREEN}✓ Pipeline completed successfully!${NC}"
echo -e "${GREEN}==========================================${NC}"
echo ""
echo "Next steps:"
echo "  1. Data is ready in output/processed/ (local)"
if [ $SYNC_EXIT -eq 0 ]; then
    echo "  2. Data is synced to S3: $S3_LANDING_PATH"
    echo "  3. Run SQL on Redshift:"
    echo "     - Execute: sql/create_external_table.sql"
    echo "     - Execute: sql/create_funnel_view.sql"
    echo "     - Query: SELECT * FROM clickstream_gcs.funnel_analysis;"
fi
echo ""
