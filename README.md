# Multi-Cloud Data Lake Pipeline

An end-to-end, production-grade data pipeline that ingests clickstream events into Google Cloud Storage, transforms them into optimized Parquet format, validates data quality, and exposes them for analytics via Amazon Redshift Spectrum.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Setup Instructions](#setup-instructions)
- [Running the Pipeline](#running-the-pipeline)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Design Decisions](#design-decisions)

## Overview

This project demonstrates a realistic, multi-cloud data engineering scenario where:

- **Data Source**: Google Cloud Platform (GCP) - generates raw clickstream events
- **Processing**: Local Docker environment - transforms JSON to Parquet
- **Storage**: Google Cloud Storage (GCS) - stores raw and processed data
- **Analytics Database**: Amazon Redshift - queries data via Spectrum
- **Quality Assurance**: Great Expectations - validates data quality

### Use Cases

✓ E-commerce clickstream analysis
✓ User funnel conversion tracking
✓ Event-based product recommendation training
✓ Real-time dashboard feeds
✓ Compliance and audit logging

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Local Environment                        │
│                       (Docker)                              │
│                                                             │
│  generate_events.py → output/raw/ (JSON)                  │
│         ↓                                                   │
│  transform_data.py → output/processed/ (Parquet)          │
│         ↓                                                   │
│  run_validation.py → Validation Report (✓ or ✗)          │
│         ↓                                                   │
│  [If ✓] sync_to_s3.sh → rclone sync                       │
└─────────────────────────────────────────────────────────────┘
                         ↓
        ┌────────────────────────────────────┐
        │    Google Cloud Storage (GCS)      │
        │                                    │
        │  /raw/                             │
        │  /processed/ (Parquet, partitioned)│
        └────────────────────────────────────┘
                         ↓
                    rclone sync
                         ↓
        ┌────────────────────────────────────┐
        │  Amazon S3                         │
        │                                    │
        │  /processed/ (Parquet, partitioned)│
        └────────────────────────────────────┘
                         ↓
        ┌────────────────────────────────────┐
        │  Amazon Redshift Spectrum          │
        │                                    │
        │  CREATE EXTERNAL TABLE ...         │
        │  SELECT * FROM events              │
        └────────────────────────────────────┘
```

## Prerequisites

### Required

- **Docker** (v20.10+): [Install Docker](https://docs.docker.com/get-docker/)
- **Docker Compose** (v1.29+): Usually included with Docker Desktop
- **Python 3.11+**: For running scripts outside Docker (optional if using Docker)
- **GCP Account** with:
  - GCS bucket created
  - Service account with Storage Admin role
  - Service account JSON key file
- **AWS Account** with:
  - S3 bucket created
  - IAM role for Redshift Spectrum (with S3 read permissions)
  - Redshift Serverless workgroup (or DC2 cluster)

### Optional

- **rclone** (v1.60+): For manual sync operations - [Install rclone](https://rclone.org/install/)
- **psql**: For direct Redshift queries - [PostgreSQL client](https://www.postgresql.org/download/)
- **Git**: For version control

## Quick Start

1. **Clone the repository**:
   ```bash
   git clone https://github.com/yourname/multi-cloud-datalake.git
   cd multi-cloud-datalake
   ```

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your GCP/AWS credentials
   nano .env
   ```

3. **Build Docker image**:
   ```bash
   docker-compose build
   ```

4. **Run the pipeline** (local demonstration):
   ```bash
   # Generate events
   docker-compose run --rm app python scripts/generate_events.py
   
   # Transform to Parquet
   docker-compose run --rm app python scripts/transform_data.py
   
   # Validate quality
   docker-compose run --rm app python scripts/run_validation.py
   ```

5. **View results**:
   ```bash
   ls -la output/processed/
   # Should show: event_date=YYYY-MM-DD/event_type=*/data.parquet
   ```

## Setup Instructions

### 1. GCP Setup

#### 1.1 Create GCS Bucket

```bash
# Set your project ID and bucket name
export PROJECT_ID="your-gcp-project-id"
export BUCKET_NAME="your-unique-bucket-name"

# Create bucket
gsutil mb -p $PROJECT_ID gs://$BUCKET_NAME/

# Create folder structure
gsutil -m mkdir gs://$BUCKET_NAME/raw gs://$BUCKET_NAME/processed
```

#### 1.2 Create Service Account

```bash
# Create service account
gcloud iam service-accounts create datalake-pipeline \
  --display-name="Multi-Cloud Data Lake Pipeline"

# Grant Storage Admin role
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:datalake-pipeline@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/storage.admin"

# Create and download JSON key
gcloud iam service-accounts keys create credentials/gcp-service-account.json \
  --iam-account=datalake-pipeline@$PROJECT_ID.iam.gserviceaccount.com
```

#### 1.3 Update .env

```bash
GCP_PROJECT_ID=your-gcp-project-id
GCS_BUCKET=your-unique-bucket-name
GOOGLE_APPLICATION_CREDENTIALS=/app/credentials/gcp-service-account.json
```

### 2. AWS Setup

#### 2.1 Create S3 Bucket

```bash
export AWS_BUCKET_NAME="your-unique-s3-bucket"

aws s3 mb s3://$AWS_BUCKET_NAME --region us-east-1
aws s3api put-object --bucket $AWS_BUCKET_NAME --key "processed/"
```

#### 2.2 Create IAM Role for Redshift

```bash
# Create trust policy
cat > trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "redshift.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

# Create role
aws iam create-role \
  --role-name RedshiftSpectrumRole \
  --assume-role-policy-document file://trust-policy.json

# Attach inline policy
cat > spectrum-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::YOUR_BUCKET_NAME/*",
        "arn:aws:s3:::YOUR_BUCKET_NAME"
      ]
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name RedshiftSpectrumRole \
  --policy-name RedshiftSpectrumS3 \
  --policy-document file://spectrum-policy.json
```

#### 2.3 Create Redshift Serverless

In the AWS Console:
1. Navigate to Amazon Redshift
2. Click "Create → Redshift Serverless"
3. Choose "Quick launch"
4. Configure:
   - Namespace name: `datalake-namespace`
   - Workgroup name: `datalake-workgroup`
   - Admin username: `awsuser`
   - Admin password: (generate strong password)
5. Click "Create workgroup"
6. Note the endpoint (e.g., `default.123456789.us-east-1.redshift-serverless.amazonaws.com`)

#### 2.4 Update .env

```bash
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
S3_BUCKET=your-unique-s3-bucket
REDSHIFT_HOST=your-redshift-endpoint.us-east-1.redshift-serverless.amazonaws.com
REDSHIFT_DATABASE=dev
REDSHIFT_USER=awsuser
REDSHIFT_PASSWORD=your-redshift-password
REDSHIFT_IAM_ROLE=arn:aws:iam::ACCOUNT_ID:role/RedshiftSpectrumRole
```

### 3. rclone Configuration

```bash
# Configure rclone (interactive)
rclone config

# When prompted:
# For GCS:
#   - Name: gcs
#   - Type: google cloud storage
#   - Enter JSON key path

# For S3:
#   - Name: s3
#   - Type: s3
#   - Enter AWS access key and secret

# Verify configuration
rclone lsd gcs:
rclone lsd s3:
```

## Running the Pipeline

### Step 1: Generate Events

```bash
docker-compose run --rm app python scripts/generate_events.py
```

**Output**:
```
Generating 50000 clickstream events...
  Batch 1: ./output/raw/events_batch_001.json (1000 events)
  Batch 2: ./output/raw/events_batch_002.json (1000 events)
  ...
Successfully generated 50000 events in 50 batches
Output location: ./output/raw/
```

### Step 2: Transform Data

```bash
docker-compose run --rm app python scripts/transform_data.py
```

**Output**:
```
============================================================
Multi-Cloud Data Lake - Transformation Pipeline
============================================================
Reading JSON files from ./output/raw/
Found 50 JSON files
Total records read: 50000
Transforming data...
Data transformed successfully: 50000 records
Writing partitioned Parquet data to ./output/processed/
Partitioned Parquet data written successfully
Found 8 Parquet files
```

### Step 3: Validate Quality

```bash
docker-compose run --rm app python scripts/run_validation.py
```

**Output**:
```
============================================================
Running Great Expectations Validation
============================================================
Found 50 Parquet file(s)
  Loading ./output/processed/event_date=2023-10-27/event_type=page_view/data.parquet
  Loaded 15000 rows
Loaded {X} expectations
Running expectations...
  ✓ PASSED: expect_column_to_exist
  ✓ PASSED: expect_column_values_to_not_be_null
  ...
Results: 16 passed, 0 failed
Report generated at ./great_expectations/uncommitted/data_docs/local_site/index.html
✓ Validation PASSED - Data quality checks successful
```

### Step 4: Sync to S3

```bash
docker-compose run --rm app bash scripts/sync_to_s3.sh
```

**Output**:
```
========================================
Cross-Cloud Data Synchronization
========================================
Synchronizing data from ./output/processed/ to s3://your-bucket/processed/
This may take a few minutes...
...
✓ Synchronization completed successfully
Data is now available in S3 at s3://your-bucket/processed/
```

### Step 5: Query in Redshift (Manual)

```bash
# Connect to Redshift
psql -h your-redshift-endpoint -U awsuser -d dev

# Create external table
\i sql/create_external_table.sql

# Create funnel view
\i sql/create_funnel_view.sql

# Query the data
SELECT COUNT(*) FROM clickstream_gcs.events;
SELECT * FROM clickstream_gcs.funnel_analysis;
```

## Project Structure

```
multi-cloud-datalake/
├── Dockerfile              # Docker image definition
├── docker-compose.yml      # Multi-container orchestration
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variables template
├── DESIGN_DOC.md          # Architecture & design decisions
├── README.md              # This file
│
├── scripts/
│   ├── generate_events.py      # Step 1: Generate clickstream events
│   ├── transform_data.py       # Step 2: Convert JSON → Parquet
│   ├── run_validation.py       # Step 3: Validate data quality
│   ├── run_validation.sh       # Step 3: Shell wrapper for validation
│   └── sync_to_s3.sh           # Step 4: Sync GCS → S3
│
├── sql/
│   ├── create_external_table.sql  # Redshift Spectrum external table
│   └── create_funnel_view.sql     # Funnel analysis view
│
├── great_expectations/
│   └── expectations/
│       └── clickstream_processed.json  # Expectation suite
│
├── output/                 # Local data storage (generated at runtime)
│   ├── raw/               # Generated JSON files
│   └── processed/         # Transformed Parquet files
│
└── credentials/
    └── gcp-service-account.json  # GCP credentials (not committed)
```

## Configuration

### Environment Variables

See `.env.example` for all variables. Key variables:

**GCP Configuration**:
```bash
GCP_PROJECT_ID=your-project-id
GCS_BUCKET=your-bucket-name
GCS_RAW_PATH=gs://your-bucket-name/raw/
GCS_PROCESSED_PATH=gs://your-bucket-name/processed/
GOOGLE_APPLICATION_CREDENTIALS=/app/credentials/gcp-service-account.json
```

**AWS Configuration**:
```bash
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
S3_BUCKET=your-s3-bucket
S3_LANDING_PATH=s3://your-s3-bucket/processed/
REDSHIFT_HOST=your-endpoint.us-east-1.redshift-serverless.amazonaws.com
REDSHIFT_DATABASE=dev
REDSHIFT_USER=awsuser
REDSHIFT_PASSWORD=your-password
```

### Customization

**Change event volume**:
```python
# In scripts/generate_events.py, line ~33
NUM_EVENTS = 100000  # Default: 50000
```

**Add validation rules**:
```json
// In great_expectations/expectations/clickstream_processed.json
{
  "expectation_type": "expect_column_values_to_be_unique",
  "kwargs": {"column": "event_id"},
  "meta": {}
}
```

**Modify partitioning**:
```python
# In scripts/transform_data.py, line ~120
partition_cols=['event_date', 'event_type', 'event_hour']  # Add hourly partitioning
```

## Troubleshooting

### Docker Issues

**"Docker daemon not running"**
```bash
# Start Docker
sudo systemctl start docker  # Linux
open /Applications/Docker.app  # macOS
```

**"Insufficient memory"**
```bash
# Increase Docker memory limit
# Docker Desktop → Preferences → Resources → Memory: 4GB+
```

### GCP Issues

**"Permission denied" when accessing GCS**
```bash
# Check service account permissions
gcloud projects get-iam-policy $PROJECT_ID \
  --flatten="bindings[].members" \
  --filter="bindings.members:datalake-pipeline*"
  
# Grant Storage Admin if needed
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:datalake-pipeline@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/storage.admin"
```

**"GCS bucket not found"**
```bash
# Verify bucket exists
gsutil ls -b gs://$BUCKET_NAME

# Check bucket name in .env
grep GCS_BUCKET .env
```

### AWS/Redshift Issues

**"S3 access denied" in rclone**
```bash
# Check AWS credentials
aws sts get-caller-identity

# Verify S3 bucket permissions
aws s3 ls s3://$AWS_BUCKET_NAME/
```

**"Redshift connection timeout"**
```bash
# Check Redshift cluster is running
aws redshift describe-clusters --cluster-identifier your-cluster

# Check security group allows access
aws ec2 describe-security-groups --group-ids sg-xxxxx
```

**"External table not found in Redshift"**
```sql
-- Verify external table exists
SELECT * FROM svv_external_tables WHERE table_name = 'events';

-- Repair table to discover partitions
MSCK REPAIR TABLE clickstream_gcs.events;

-- Verify partitions
SELECT * FROM svv_external_table_partitions 
WHERE schema_name = 'clickstream_gcs' AND table_name = 'events';
```

### Data Quality Issues

**"Validation failed"**
```bash
# Check validation report
open great_expectations/uncommitted/data_docs/local_site/index.html

# Re-run with debug output
docker-compose run --rm app python -c \
  "import pandas as pd; df = pd.read_parquet('output/processed/event_date=*/event_type=*/data.parquet'); print(df.info())"
```

**"No events generated"**
```bash
# Check output directory
ls -la output/raw/
wc -l output/raw/*.json

# Verify script ran successfully
docker-compose run --rm app bash -c \
  "cd output/raw && ls -la && wc -l *.json"
```

## Design Decisions

See [DESIGN_DOC.md](DESIGN_DOC.md) for detailed architectural decisions including:

- **Storage Tier Choices**: Why GCS for landing, S3 for analytics
- **Data Format**: Why Parquet over JSON/CSV/Avro
- **Partitioning Strategy**: Two-level Hive-style partitioning
- **Quality Assurance**: Great Expectations implementation
- **Scaling to 100x**: Architecture changes for 5M events/day

## Performance Characteristics

### Current Pipeline (50K events/day)

| Stage | Duration | CPU | Memory | Storage |
|-------|----------|-----|--------|---------|
| Generate Events | 2-3 sec | Low | ~100MB | ~50MB |
| Transform Data | 5-10 sec | Medium | ~500MB | ~100MB |
| Validate Data | 3-5 sec | Low | ~200MB | - |
| Sync to S3 | 10-30 sec | Low | ~50MB | - |
| **Total** | **~30-50 sec** | - | - | - |

### Query Performance (Redshift Spectrum)

```sql
-- Simple filter (with partition pruning)
SELECT COUNT(*) FROM events WHERE event_date = '2023-10-27';
-- Duration: <1 sec, Data scanned: ~5MB

-- Full table scan (no partition filter)
SELECT COUNT(*) FROM events;
-- Duration: ~10-20 sec, Data scanned: ~5GB
```

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-enhancement`
3. Commit changes: `git commit -am 'Add my enhancement'`
4. Push to branch: `git push origin feature/my-enhancement`
5. Submit a pull request

## License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

## Support

For issues, questions, or suggestions:

1. Check [Troubleshooting](#troubleshooting) section
2. Review [DESIGN_DOC.md](DESIGN_DOC.md) for architectural context
3. Open an issue on GitHub

## Acknowledgments

- Apache Parquet format documentation
- Great Expectations community
- AWS Redshift Spectrum documentation
- Google Cloud Storage documentation
