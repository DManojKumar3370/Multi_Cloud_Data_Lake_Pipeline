#!/usr/bin/env python
"""
Transform raw JSON clickstream data into partitioned Parquet format.

This script:
1. Reads raw JSON files from GCS or local filesystem
2. Validates and transforms the data
3. Writes partitioned Parquet files with Hive-style partitioning
   (event_date=YYYY-MM-DD/event_type=<type>/)

Schema (Output):
- event_id: string
- user_id: int64
- event_timestamp: timestamp[us]
- page_url: string (nullable)
- product_id: int64 (nullable)
- event_date: date32[day] (partition column)
- event_type: string (partition column)
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime
import traceback

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration
INPUT_PATH = os.getenv('GCS_RAW_PATH', './output/raw/')
OUTPUT_PATH = os.getenv('GCS_PROCESSED_PATH', './output/processed/')
LOCAL_INPUT_PATH = os.getenv('OUTPUT_RAW_PATH', './output/raw/')
LOCAL_OUTPUT_PATH = os.getenv('OUTPUT_PROCESSED_PATH', './output/processed/')

# Use local paths if GCS paths are not configured
if not INPUT_PATH.startswith('gs://'):
    INPUT_PATH = LOCAL_INPUT_PATH
if not OUTPUT_PATH.startswith('gs://'):
    OUTPUT_PATH = LOCAL_OUTPUT_PATH


def read_json_files(input_path):
    """
    Read JSON files from input path.
    Each line in the file is a JSON object (JSONL format).
    """
    print(f"Reading JSON files from {input_path}")
    
    # Check if using GCS or local filesystem
    if input_path.startswith('gs://'):
        try:
            import gcsfs
            fs = gcsfs.GCSFileSystem()
            files = fs.glob(f"{input_path}*.json")
        except Exception as e:
            print(f"Error accessing GCS: {e}")
            print("Falling back to local filesystem")
            files = sorted(Path(input_path).glob('*.json'))
    else:
        files = sorted(Path(input_path).glob('*.json'))
    
    print(f"Found {len(files)} JSON files")
    
    if not files:
        raise ValueError(f"No JSON files found in {input_path}")
    
    records = []
    for file_path in files:
        print(f"  Processing {file_path}")
        try:
            if input_path.startswith('gs://'):
                with gcsfs.GCSFileSystem().open(str(file_path), 'r') as f:
                    for line in f:
                        if line.strip():
                            records.append(json.loads(line))
            else:
                with open(file_path, 'r') as f:
                    for line in f:
                        if line.strip():
                            records.append(json.loads(line))
        except Exception as e:
            print(f"  Error processing {file_path}: {e}")
            traceback.print_exc()
    
    print(f"Total records read: {len(records)}")
    return records


def transform_data(records):
    """
    Transform raw records into a clean DataFrame with proper schema.
    """
    print("Transforming data...")
    
    # Create DataFrame
    df = pd.DataFrame(records)
    
    # Data type conversions
    df['user_id'] = df['user_id'].astype('int64')
    df['event_timestamp'] = pd.to_datetime(df['event_timestamp'])
    df['product_id'] = df['product_id'].astype('Int64')  # Nullable integer
    
    # Extract event_date from timestamp
    df['event_date'] = df['event_timestamp'].dt.date
    
    # Ensure event_type is string
    df['event_type'] = df['event_type'].astype('string')
    
    # Select and order columns
    df = df[['event_id', 'user_id', 'event_timestamp', 'page_url', 'product_id', 'event_date', 'event_type']]
    
    # Validate data
    print("Validating transformed data...")
    assert df['event_id'].notna().all(), "event_id contains null values"
    assert df['user_id'].notna().all(), "user_id contains null values"
    assert df['event_timestamp'].notna().all(), "event_timestamp contains null values"
    assert df['event_type'].isin(['page_view', 'product_view', 'add_to_cart', 'purchase']).all(), "Invalid event_type"
    
    print(f"Data transformed successfully: {len(df)} records")
    print(f"DataFrame shape: {df.shape}")
    print(f"DataFrame dtypes:\n{df.dtypes}")
    
    return df


def create_arrow_schema():
    """Create PyArrow schema for Parquet output."""
    schema = pa.schema([
        pa.field('event_id', pa.string(), nullable=False),
        pa.field('user_id', pa.int64(), nullable=False),
        pa.field('event_timestamp', pa.timestamp('us'), nullable=False),
        pa.field('page_url', pa.string(), nullable=True),
        pa.field('product_id', pa.int64(), nullable=True),
        pa.field('event_date', pa.date32(), nullable=False),
        pa.field('event_type', pa.string(), nullable=False),
    ])
    return schema


def write_partitioned_parquet(df, output_path):
    """
    Write DataFrame to partitioned Parquet files.
    Partition by event_date and event_type.
    """
    print(f"Writing partitioned Parquet data to {output_path}")
    
    # Create output directory if it doesn't exist
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    # Remove existing partition directories
    import shutil
    for item in Path(output_path).iterdir():
        if item.is_dir():
            shutil.rmtree(item)
    
    # Convert to PyArrow Table
    schema = create_arrow_schema()
    table = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
    
    # Write using pyarrow with partitioning
    try:
        import pyarrow.parquet as pq
        pq.write_to_dataset(
            table,
            root_path=output_path,
            partition_cols=['event_date', 'event_type'],
            use_legacy_dataset=False,
            coerce_timestamps='us'
        )
        print("Partitioned Parquet data written successfully")
    except Exception as e:
        print(f"Error writing Parquet: {e}")
        # Fallback method for local filesystem
        print("Using fallback write method...")
        partition_count = 0
        for event_type in df['event_type'].unique():
            df_type = df[df['event_type'] == event_type]
            for event_date in df_type['event_date'].unique():
                df_date_type = df_type[df_type['event_date'] == event_date]
                
                # Create partition directory
                partition_dir = Path(output_path) / f"event_date={event_date}" / f"event_type={event_type}"
                partition_dir.mkdir(parents=True, exist_ok=True)
                
                # Remove partition columns before writing - select only needed columns
                df_to_write = df_date_type[['event_id', 'user_id', 'event_timestamp', 'page_url', 'product_id']].copy()
                
                # Create schema without partition columns
                schema_no_partitions = pa.schema([
                    pa.field('event_id', pa.string(), nullable=False),
                    pa.field('user_id', pa.int64(), nullable=False),
                    pa.field('event_timestamp', pa.timestamp('us'), nullable=False),
                    pa.field('page_url', pa.string(), nullable=True),
                    pa.field('product_id', pa.int64(), nullable=True),
                ])
                
                # Convert to PyArrow table and write
                table = pa.Table.from_pandas(df_to_write, schema=schema_no_partitions, preserve_index=False)
                
                # Remove pandas metadata to avoid including it in the Parquet file
                table = table.replace_schema_metadata({})
                
                parquet_file = partition_dir / "data.parquet"
                pq.write_table(table, str(parquet_file))
                partition_count += 1
                if partition_count <= 3:
                    print(f"  Written {partition_dir}")


def verify_output(output_path):
    """Verify the output Parquet files."""
    print("\nVerifying output...")
    
    parquet_files = list(Path(output_path).rglob('*.parquet'))
    print(f"Found {len(parquet_files)} Parquet files")
    
    if parquet_files:
        # Read and display schema from first file
        first_file = str(parquet_files[0])
        print(f"Reading schema from {first_file}")
        
        try:
            # Use ParquetFile to avoid Dataset API auto-partitioning
            parquet_file = pq.ParquetFile(first_file)
            schema = parquet_file.schema_arrow
            table = parquet_file.read()
            print(f"Schema:\n{schema}")
            print(f"Columns: {table.column_names}")
            print(f"Row count in first file: {len(table)}")
        except Exception as e:
            print(f"Error reading Parquet: {e}")


def main():
    """Main transformation pipeline."""
    try:
        print("=" * 60)
        print("Multi-Cloud Data Lake - Transformation Pipeline")
        print("=" * 60)
        
        # Read raw JSON data
        records = read_json_files(INPUT_PATH)
        
        # Transform data
        df = transform_data(records)
        
        # Write partitioned Parquet
        write_partitioned_parquet(df, OUTPUT_PATH)
        
        # Verify output
        verify_output(OUTPUT_PATH)
        
        print("\n" + "=" * 60)
        print("Transformation completed successfully!")
        print("=" * 60)
        
        return 0
    
    except Exception as e:
        print(f"\nError during transformation: {e}")
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
