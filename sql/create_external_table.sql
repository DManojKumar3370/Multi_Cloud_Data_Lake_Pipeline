-- Create Redshift Spectrum External Table for Clickstream Events
-- This file creates the external schema and table that allows Redshift to query
-- Parquet files stored in S3, without loading them into Redshift's managed storage.

-- Prerequisites:
-- 1. An S3 bucket containing the Parquet files (gs://bucket/processed/ synced from GCS)
-- 2. An IAM role with permissions to read from the S3 bucket
-- 3. AWS Glue Catalog configured

-- Step 1: Create the External Schema
-- This schema points to S3 and uses the specified IAM role for permissions
CREATE EXTERNAL SCHEMA IF NOT EXISTS clickstream_gcs
FROM DATA CATALOG
DATABASE 'clickstream_glue_database'
IAM_ROLE 'arn:aws:iam::ACCOUNT_ID:role/RedshiftSpectrumRole'
CREATE EXTERNAL DATABASE IF NOT EXISTS;

-- Step 2: Create the External Table
-- This table maps the Parquet files in S3 to a queryable Redshift table
-- Data is partitioned by event_date and event_type for performance
CREATE EXTERNAL TABLE IF NOT EXISTS clickstream_gcs.events (
    event_id VARCHAR(256) NOT NULL,
    user_id BIGINT NOT NULL,
    event_timestamp TIMESTAMP NOT NULL,
    page_url VARCHAR(1024),
    product_id BIGINT
)
PARTITIONED BY (event_date DATE, event_type VARCHAR(50))
STORED AS PARQUET
LOCATION 's3://your-s3-bucket-name/processed/';

-- Step 3: Add Partitions (for Hive-style partitioned data)
-- The following commands add partitions for specific dates and event types.
-- You can automate this using AWS Glue Crawlers or run these commands periodically.

-- Example partition additions (adjust dates as needed):
ALTER TABLE clickstream_gcs.events ADD PARTITION (event_date='2023-10-27', event_type='page_view')
LOCATION 's3://your-s3-bucket-name/processed/event_date=2023-10-27/event_type=page_view/';

ALTER TABLE clickstream_gcs.events ADD PARTITION (event_date='2023-10-27', event_type='product_view')
LOCATION 's3://your-s3-bucket-name/processed/event_date=2023-10-27/event_type=product_view/';

ALTER TABLE clickstream_gcs.events ADD PARTITION (event_date='2023-10-27', event_type='add_to_cart')
LOCATION 's3://your-s3-bucket-name/processed/event_date=2023-10-27/event_type=add_to_cart/';

ALTER TABLE clickstream_gcs.events ADD PARTITION (event_date='2023-10-27', event_type='purchase')
LOCATION 's3://your-s3-bucket-name/processed/event_date=2023-10-27/event_type=purchase/';

-- Alternative: Repair table to discover all partitions
-- This command scans the S3 location and automatically discovers all partitions
MSCK REPAIR TABLE clickstream_gcs.events;

-- Step 4: Verify the table
-- Query to check the table structure and sample data
SELECT COUNT(*) as total_events FROM clickstream_gcs.events;

SELECT 
    event_date,
    event_type,
    COUNT(*) as event_count
FROM clickstream_gcs.events
GROUP BY event_date, event_type
ORDER BY event_date, event_type;
