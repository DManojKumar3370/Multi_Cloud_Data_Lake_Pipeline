.PHONY: help setup build generate transform validate upload sync deploy run clean test docker-clean

help:
	@echo "Multi-Cloud Data Lake Pipeline - Make Targets"
	@echo ""
	@echo "Setup & Build:"
	@echo "  make setup          - Initial setup and validation"
	@echo "  make build          - Build Docker image"
	@echo "  make test           - Test Docker build"
	@echo ""
	@echo "Pipeline Stages:"
	@echo "  make generate       - Generate clickstream events"
	@echo "  make transform      - Transform JSON to Parquet"
	@echo "  make validate       - Run data quality validation"
	@echo "  make upload         - Upload Parquet to GCS"
	@echo "  make sync           - Sync from GCS to S3"
	@echo "  make deploy         - Deploy Redshift Spectrum tables"
	@echo "  make run            - Run complete pipeline"
	@echo ""
	@echo "Development:"
	@echo "  make shell          - Open interactive shell in Docker"
	@echo "  make logs           - Show container logs"
	@echo "  make clean          - Clean output and build artifacts"
	@echo "  make docker-clean   - Remove Docker images/containers"
	@echo ""

setup:
	@bash setup.sh

build:
	@docker-compose build

test:
	@echo "Testing Docker image..."
	@docker-compose run --rm app python -c "import pandas; import pyarrow; import gcsfs; print('✓ All dependencies loaded')"
	@echo "✓ Docker test passed"

generate:
	@docker-compose run --rm app python scripts/generate_events.py

transform:
	@docker-compose run --rm app python scripts/transform_data.py

validate:
	@docker-compose run --rm app python scripts/run_validation.py

upload:
	@docker-compose run --rm app python scripts/upload_to_gcs.py

sync:
	@docker-compose run --rm app python scripts/sync_gcs_to_s3.py

deploy:
	@docker-compose run --rm app python scripts/deploy_redshift.py

run:
	@bash run_pipeline.sh

shell:
	@docker-compose run --rm app bash

logs:
	@docker-compose logs -f

test:
	@echo "Running tests..."
	@docker-compose run --rm app python -m pytest tests/ -v

clean:
	@echo "Cleaning local output..."
	@rm -rf output/raw/*.json output/processed/event_date_*
	@rm -rf great_expectations/uncommitted/
	@echo "✓ Cleaned"

docker-clean:
	@echo "Cleaning Docker..."
	@docker-compose down -v
	@docker rmi multicloud-datalake:latest 2>/dev/null || true
	@echo "✓ Cleaned"

# Development targets
format:
	@docker-compose run --rm app black scripts/

lint:
	@docker-compose run --rm app flake8 scripts/

verify-structure:
	@echo "Verifying project structure..."
	@test -f Dockerfile && echo "✓ Dockerfile exists" || (echo "✗ Dockerfile missing"; exit 1)
	@test -f docker-compose.yml && echo "✓ docker-compose.yml exists" || (echo "✗ docker-compose.yml missing"; exit 1)
	@test -f requirements.txt && echo "✓ requirements.txt exists" || (echo "✗ requirements.txt missing"; exit 1)
	@test -f .env.example && echo "✓ .env.example exists" || (echo "✗ .env.example missing"; exit 1)
	@test -f scripts/generate_events.py && echo "✓ generate_events.py exists" || (echo "✗ generate_events.py missing"; exit 1)
	@test -f scripts/transform_data.py && echo "✓ transform_data.py exists" || (echo "✗ transform_data.py missing"; exit 1)
	@test -f scripts/run_validation.py && echo "✓ run_validation.py exists" || (echo "✗ run_validation.py missing"; exit 1)
	@test -f scripts/sync_to_s3.sh && echo "✓ sync_to_s3.sh exists" || (echo "✗ sync_to_s3.sh missing"; exit 1)
	@test -f sql/create_external_table.sql && echo "✓ create_external_table.sql exists" || (echo "✗ create_external_table.sql missing"; exit 1)
	@test -f sql/create_funnel_view.sql && echo "✓ create_funnel_view.sql exists" || (echo "✗ create_funnel_view.sql missing"; exit 1)
	@test -f great_expectations/expectations/clickstream_processed.json && echo "✓ clickstream_processed.json exists" || (echo "✗ clickstream_processed.json missing"; exit 1)
	@test -f DESIGN_DOC.md && echo "✓ DESIGN_DOC.md exists" || (echo "✗ DESIGN_DOC.md missing"; exit 1)
	@test -f README.md && echo "✓ README.md exists" || (echo "✗ README.md missing"; exit 1)
	@echo "✓ All required files present"
