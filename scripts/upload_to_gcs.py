#!/usr/bin/env python
"""
Upload processed Parquet files to Google Cloud Storage (GCS).

This script reads all Parquet files from the local processed directory
and uploads them to the configured GCS bucket, maintaining the partition structure.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def setup_gcs_client():
    """Initialize GCS client."""
    try:
        from google.cloud import storage
        
        # Get credentials path from environment
        creds_path = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
        if not creds_path or not Path(creds_path).exists():
            logger.error(f"GCP credentials not found at {creds_path}")
            logger.info("Please set GOOGLE_APPLICATION_CREDENTIALS in .env")
            return None
        
        client = storage.Client()
        return client
    except ImportError:
        logger.error("google-cloud-storage not installed")
        logger.info("Run: pip install google-cloud-storage")
        return None
    except Exception as e:
        logger.error(f"Failed to initialize GCS client: {e}")
        return None

def upload_to_gcs(local_path, gcs_bucket, gcs_path):
    """Upload files from local path to GCS maintaining directory structure."""
    client = setup_gcs_client()
    if not client:
        return False
    
    try:
        bucket = client.bucket(gcs_bucket)
        
        # Get all parquet files
        parquet_files = list(Path(local_path).rglob('*.parquet'))
        
        if not parquet_files:
            logger.warning(f"No Parquet files found in {local_path}")
            return False
        
        logger.info(f"Found {len(parquet_files)} Parquet files to upload")
        
        uploaded_count = 0
        failed_count = 0
        
        for file_path in parquet_files:
            try:
                # Maintain partition structure
                relative_path = file_path.relative_to(local_path)
                blob_path = f"{gcs_path.rstrip('/')}/{relative_path}".replace('\\', '/')
                
                blob = bucket.blob(blob_path)
                blob.upload_from_filename(str(file_path))
                
                logger.info(f"✓ Uploaded: {blob_path}")
                uploaded_count += 1
            except Exception as e:
                logger.error(f"✗ Failed to upload {file_path}: {e}")
                failed_count += 1
        
        logger.info(f"\nUpload Summary:")
        logger.info(f"  Successful: {uploaded_count}/{len(parquet_files)}")
        logger.info(f"  Failed: {failed_count}/{len(parquet_files)}")
        
        return failed_count == 0
    
    except Exception as e:
        logger.error(f"Upload to GCS failed: {e}")
        return False

def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Get configuration
    local_path = os.getenv('OUTPUT_PROCESSED_PATH', '/app/output/processed/')
    gcs_bucket = os.getenv('GCS_BUCKET')
    gcs_path = os.getenv('GCS_PROCESSED_PATH', 'gs://bucket/processed/')
    
    # Validate configuration
    if not gcs_bucket:
        logger.error("GCS_BUCKET not configured in .env")
        return False
    
    if not Path(local_path).exists():
        logger.error(f"Local processed path does not exist: {local_path}")
        return False
    
    logger.info("=" * 70)
    logger.info("GCS Upload")
    logger.info("=" * 70)
    logger.info(f"Local path: {local_path}")
    logger.info(f"GCS bucket: {gcs_bucket}")
    logger.info(f"GCS path: {gcs_path}")
    logger.info("=" * 70)
    logger.info("")
    
    # Upload to GCS
    success = upload_to_gcs(local_path, gcs_bucket, gcs_path.replace('gs://', '').split('/')[0])
    
    if success:
        logger.info("\n✓ All files uploaded successfully!")
        return 0
    else:
        logger.error("\n✗ Some files failed to upload")
        return 1

if __name__ == '__main__':
    sys.exit(main())
