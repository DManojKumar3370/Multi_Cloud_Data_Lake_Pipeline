#!/usr/bin/env python
"""
Deploy Redshift Spectrum external tables and views.

This script connects to a Redshift cluster and creates:
1. External schema pointing to S3
2. External table for partitioned Parquet data
3. Funnel analysis view
"""

import os
import sys
from dotenv import load_dotenv
import logging
import psycopg2
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_connection():
    """Create a connection to Redshift."""
    try:
        conn = psycopg2.connect(
            host=os.getenv('REDSHIFT_HOST'),
            port=int(os.getenv('REDSHIFT_PORT', 5439)),
            database=os.getenv('REDSHIFT_DATABASE'),
            user=os.getenv('REDSHIFT_USER'),
            password=os.getenv('REDSHIFT_PASSWORD')
        )
        logger.info("✓ Connected to Redshift")
        return conn
    except psycopg2.Error as e:
        logger.error(f"✗ Failed to connect to Redshift: {e}")
        return None

def read_sql_file(filename):
    """Read SQL from file."""
    sql_path = Path(__file__).parent.parent / 'sql' / filename
    if not sql_path.exists():
        logger.error(f"SQL file not found: {sql_path}")
        return None
    
    with open(sql_path, 'r') as f:
        return f.read()

def deploy_external_schema(conn):
    """Deploy external schema to S3."""
    try:
        with conn.cursor() as cur:
            # Drop existing schema if needed
            cur.execute("DROP SCHEMA IF EXISTS spectrum_schema CASCADE;")
            
            # Create external schema
            iam_role = os.getenv('REDSHIFT_IAM_ROLE')
            s3_bucket = os.getenv('S3_BUCKET')
            
            create_schema_sql = f"""
            CREATE EXTERNAL SCHEMA spectrum_schema
            FROM DATA CATALOG
            DATABASE 'spectrum_database'
            IAM_ROLE '{iam_role}'
            REGION 'us-east-1';
            """
            
            cur.execute(create_schema_sql)
            conn.commit()
            logger.info("✓ External schema created")
            return True
    
    except psycopg2.Error as e:
        logger.error(f"✗ Failed to create external schema: {e}")
        return False

def deploy_external_table(conn):
    """Deploy external table for Parquet data."""
    try:
        with conn.cursor() as cur:
            # Read SQL from file
            sql = read_sql_file('create_external_table.sql')
            if not sql:
                return False
            
            # Replace placeholders
            s3_bucket = os.getenv('S3_BUCKET')
            s3_path = os.getenv('S3_LANDING_PATH', f's3://{s3_bucket}/processed/')
            
            sql = sql.replace('${S3_BUCKET}', s3_bucket)
            sql = sql.replace('${S3_PATH}', s3_path)
            
            # Drop existing table if needed
            cur.execute("DROP TABLE IF EXISTS spectrum_schema.clickstream_processed CASCADE;")
            
            # Create external table
            cur.execute(sql)
            conn.commit()
            logger.info("✓ External table created")
            return True
    
    except psycopg2.Error as e:
        logger.error(f"✗ Failed to create external table: {e}")
        return False

def deploy_funnel_view(conn):
    """Deploy funnel analysis view."""
    try:
        with conn.cursor() as cur:
            # Read SQL from file
            sql = read_sql_file('create_funnel_view.sql')
            if not sql:
                return False
            
            # Drop existing view if needed
            cur.execute("DROP VIEW IF EXISTS spectrum_schema.funnel_analysis CASCADE;")
            
            # Create view
            cur.execute(sql)
            conn.commit()
            logger.info("✓ Funnel analysis view created")
            return True
    
    except psycopg2.Error as e:
        logger.error(f"✗ Failed to create funnel view: {e}")
        return False

def validate_deployment(conn):
    """Validate that tables and views were created successfully."""
    try:
        with conn.cursor() as cur:
            # Check external table
            cur.execute("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_schema = 'spectrum_schema' 
                AND table_name = 'clickstream_processed'
            """)
            table_exists = cur.fetchone()[0] > 0
            
            # Check view
            cur.execute("""
                SELECT COUNT(*) 
                FROM information_schema.views 
                WHERE table_schema = 'spectrum_schema' 
                AND table_name = 'funnel_analysis'
            """)
            view_exists = cur.fetchone()[0] > 0
            
            if table_exists:
                logger.info("✓ External table exists")
            else:
                logger.warning("✗ External table not found")
            
            if view_exists:
                logger.info("✓ Funnel view exists")
            else:
                logger.warning("✗ Funnel view not found")
            
            # Query sample data
            if table_exists:
                cur.execute("""
                    SELECT COUNT(*) as record_count 
                    FROM spectrum_schema.clickstream_processed 
                    LIMIT 10
                """)
                try:
                    count = cur.fetchone()
                    if count:
                        logger.info(f"✓ Sample query returned {count[0]} records")
                except Exception as e:
                    logger.warning(f"⚠ Could not query sample data: {e}")
            
            return table_exists and view_exists
    
    except psycopg2.Error as e:
        logger.error(f"✗ Validation query failed: {e}")
        return False

def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Validate configuration
    required_vars = [
        'REDSHIFT_HOST',
        'REDSHIFT_DATABASE',
        'REDSHIFT_USER',
        'REDSHIFT_PASSWORD',
        'REDSHIFT_IAM_ROLE',
        'S3_BUCKET'
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        logger.info("Configure these in .env file")
        return 1
    
    logger.info("=" * 70)
    logger.info("Redshift Spectrum Deployment")
    logger.info("=" * 70)
    logger.info(f"Host: {os.getenv('REDSHIFT_HOST')}")
    logger.info(f"Database: {os.getenv('REDSHIFT_DATABASE')}")
    logger.info(f"S3 Bucket: {os.getenv('S3_BUCKET')}")
    logger.info("=" * 70)
    logger.info("")
    
    # Connect to Redshift
    conn = get_connection()
    if not conn:
        return 1
    
    try:
        # Deploy components
        if not deploy_external_schema(conn):
            logger.error("Failed to deploy external schema")
            return 1
        
        if not deploy_external_table(conn):
            logger.error("Failed to deploy external table")
            return 1
        
        if not deploy_funnel_view(conn):
            logger.error("Failed to deploy funnel view")
            return 1
        
        # Validate deployment
        if validate_deployment(conn):
            logger.info("\n✓ Redshift Spectrum deployment successful!")
            return 0
        else:
            logger.warning("\n⚠ Deployment completed but validation warnings detected")
            return 0
    
    finally:
        conn.close()

if __name__ == '__main__':
    sys.exit(main())
