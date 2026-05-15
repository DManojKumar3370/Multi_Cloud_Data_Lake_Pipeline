#!/bin/bash
#
# Setup helper script for first-time configuration
#
# This script guides you through the initial setup:
# - Creating directories
# - Validating Docker installation
# - Setting up credentials
#

set -e

echo "=========================================="
echo "Multi-Cloud Data Lake Pipeline Setup"
echo "=========================================="
echo ""

# Check Docker
echo "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo "✗ Docker is not installed"
    echo "Please install Docker from https://docs.docker.com/get-docker/"
    exit 1
fi
echo "✓ Docker found: $(docker --version)"

if ! command -v docker-compose &> /dev/null; then
    echo "✗ Docker Compose is not installed"
    echo "Please install Docker Compose from https://docs.docker.com/compose/install/"
    exit 1
fi
echo "✓ Docker Compose found: $(docker-compose --version)"

echo ""

# Create directories
echo "Creating project directories..."
mkdir -p output/raw
mkdir -p output/processed
mkdir -p credentials
echo "✓ Directories created"

echo ""

# Setup .env
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env created"
    echo ""
    echo "⚠ You must configure .env with your cloud credentials:"
    echo "  GCP_PROJECT_ID"
    echo "  GCS_BUCKET"
    echo "  AWS_ACCESS_KEY_ID"
    echo "  AWS_SECRET_ACCESS_KEY"
    echo "  S3_BUCKET"
    echo "  REDSHIFT_HOST, REDSHIFT_USER, REDSHIFT_PASSWORD"
    echo ""
    echo "Edit .env now and rerun this script when ready"
    exit 0
else
    echo "✓ .env already exists"
fi

echo ""

# Check .env configuration
echo "Validating .env configuration..."

required_vars=(
    "GCP_PROJECT_ID"
    "GCS_BUCKET"
    "OUTPUT_RAW_PATH"
    "OUTPUT_PROCESSED_PATH"
)

missing_vars=()
for var in "${required_vars[@]}"; do
    if ! grep -q "^${var}=" .env || grep "^${var}=.*your-" .env > /dev/null; then
        missing_vars+=("$var")
    fi
done

if [ ${#missing_vars[@]} -gt 0 ]; then
    echo "⚠ The following variables need to be configured in .env:"
    printf '%s\n' "${missing_vars[@]}"
    exit 1
fi

echo "✓ Configuration validated"

echo ""

# Build Docker image
echo "Building Docker image (this may take a few minutes)..."
docker-compose build --quiet
echo "✓ Docker image built"

echo ""
echo "=========================================="
echo "✓ Setup completed successfully!"
echo "=========================================="
echo ""
echo "You can now run the pipeline:"
echo "  ./run_pipeline.sh"
echo ""
echo "Or run individual stages:"
echo "  docker-compose run --rm app python scripts/generate_events.py"
echo "  docker-compose run --rm app python scripts/transform_data.py"
echo "  docker-compose run --rm app python scripts/run_validation.py"
echo "  docker-compose run --rm app bash scripts/sync_to_s3.sh"
echo ""
