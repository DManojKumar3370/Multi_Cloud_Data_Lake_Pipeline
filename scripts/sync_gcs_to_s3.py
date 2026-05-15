#!/usr/bin/env python
"""
Sync Parquet files from Google Cloud Storage (GCS) to AWS S3.

This script uses rclone-like functionality to copy data from GCS to S3,
maintaining the partition directory structure.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import logging
import subprocess

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def sync_gcs_to_s3_with_rclone(gcs_path, s3_path):
    """Use rclone to sync from GCS to S3."""
    try:
        # Check if rclone is installed
        subprocess.run(['rclone', '--version'], capture_output=True, check=True)
        
        logger.info(f"Syncing {gcs_path} -> {s3_path}")
        
        # Run rclone sync command
        cmd = [
            'rclone', 'sync',
            gcs_path, s3_path,
            '--progress',
            '--transfers=4',
            '--checkers=8',
            '--verbose'
        ]
        
        result = subprocess.run(cmd, capture_output=False)
        return result.returncode == 0
    
    except FileNotFoundError:
        logger.error("rclone not found. Install with: choco install rclone (Windows) or brew install rclone (Mac)")
        return False
    except Exception as e:
        logger.error(f"rclone sync failed: {e}")
        return False

def sync_gcs_to_s3_with_boto3(gcs_path, s3_bucket, s3_path):
    """Use boto3 and gcsfs to sync from GCS to S3."""
    try:
        import boto3
        import gcsfs
        
        logger.info("Using boto3 + gcsfs for sync")
        
        # Parse GCS path
        gcs_bucket = gcs_path.replace('gs://', '').split('/')[0]
        gcs_prefix = '/'.join(gcs_path.replace('gs://', '').split('/')[1:])
        
        # Initialize clients
        gs = gcsfs.GCSFileSystem()
        s3 = boto3.client('s3')
        
        # List all files in GCS
        gcs_files = gs.glob(f"{gcs_path}/**/*.parquet")
        
        if not gcs_files:
            logger.warning(f"No Parquet files found in {gcs_path}")
            return False
        
        logger.info(f"Found {len(gcs_files)} files to sync")
        
        synced = 0
        failed = 0
        
        for gcs_file in gcs_files:
            try:
                # Get relative path from GCS prefix
                relative_path = gcs_file.replace(f"gs://{gcs_bucket}/", "")
                s3_key = f"{s3_path.rstrip('/')}/{relative_path}".replace('\\', '/')
                
                # Read from GCS
                with gs.open(gcs_file, 'rb') as f:
                    data = f.read()
                
                # Write to S3
                s3.put_object(
                    Bucket=s3_bucket,
                    Key=s3_key,
                    Body=data
                )
                
                logger.info(f"✓ Synced: {s3_key}")
                synced += 1
            
            except Exception as e:
                logger.error(f"✗ Failed to sync {gcs_file}: {e}")
                failed += 1
        
        logger.info(f"\nSync Summary:")
        logger.info(f"  Successful: {synced}/{len(gcs_files)}")
        logger.info(f"  Failed: {failed}/{len(gcs_files)}")
        
        return failed == 0
    
    except ImportError as e:
        logger.error(f"Required package not installed: {e}")
        logger.info("Run: pip install boto3 gcsfs")
        return False
    except Exception as e:
        logger.error(f"Sync with boto3 failed: {e}")
        return False

def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Get configuration
    gcs_processed_path = os.getenv('GCS_PROCESSED_PATH', 'gs://bucket/processed/')
    s3_bucket = os.getenv('S3_BUCKET')
    s3_landing_path = os.getenv('S3_LANDING_PATH', 's3://bucket/processed/')
    
    # Validate configuration
    if not s3_bucket:
        logger.error("S3_BUCKET not configured in .env")
        return 1
    
    logger.info("=" * 70)
    logger.info("GCS to S3 Sync")
    logger.info("=" * 70)
    logger.info(f"GCS source: {gcs_processed_path}")
    logger.info(f"S3 destination: {s3_landing_path}")
    logger.info("=" * 70)
    logger.info("")
    
    # Try rclone first (faster), fall back to boto3
    logger.info("Attempting to sync using rclone...")
    success = sync_gcs_to_s3_with_rclone(gcs_processed_path, s3_landing_path)
    
    if not success:
        logger.info("Rclone sync failed or not available, trying boto3...")
        success = sync_gcs_to_s3_with_boto3(
            gcs_processed_path,
            s3_bucket,
            s3_landing_path.replace('s3://', '').split('/')[0]
        )
    
    if success:
        logger.info("\n✓ Sync completed successfully!")
        return 0
    else:
        logger.error("\n✗ Sync failed")
        return 1

if __name__ == '__main__':
    sys.exit(main())
