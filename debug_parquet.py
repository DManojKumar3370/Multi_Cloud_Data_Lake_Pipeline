#!/usr/bin/env python
import pyarrow.parquet as pq
from pathlib import Path

# Find the first parquet file
parquet_files = list(Path('output/processed').rglob('*.parquet'))
if parquet_files:
    first_file = parquet_files[0]
    print(f"Reading: {first_file}")
    print(f"File size: {first_file.stat().st_size} bytes")

    # Read without dataset API
    table = pq.read_table(str(first_file))
    print(f"\nColumns in file: {table.column_names}")
    print(f"Number of columns: {len(table.column_names)}")
    print(f"\nSchema:\n{table.schema}")

    # Check the raw metadata
    parquet_file = pq.ParquetFile(str(first_file))
    print(f"\nParquet file metadata:")
    print(f"Number of row groups: {parquet_file.num_row_groups}")
    print(f"Schema names: {parquet_file.schema.names}")
    
    # Read first row to see actual data
    print(f"\nFirst row:")
    df = table.to_pandas()
    print(df.head(1))
else:
    print("No parquet files found")
