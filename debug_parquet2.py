#!/usr/bin/env python
import pyarrow.parquet as pq
from pathlib import Path

# Find the first parquet file
parquet_files = list(Path('output/processed').rglob('*.parquet'))
if parquet_files:
    first_file = parquet_files[0]
    print(f"Reading: {first_file}\n")

    # Use ParquetFile to get details
    parquet_file = pq.ParquetFile(str(first_file))
    
    print(f"Schema names (columns in file): {parquet_file.schema.names}")
    print(f"Schema:\n{parquet_file.schema}\n")
    
    # Read metadata
    metadata = parquet_file.metadata
    print(f"Row group 0 metadata:")
    rg = parquet_file.metadata.row_group(0)
    for i in range(rg.num_columns):
        col = rg.column(i)
        print(f"  Column {i}: {col.path_in_schema}, data type: {col.physical_type}")
    
    # Read the table WITHOUT using pandas metadata
    print(f"\nReading table without pandas reconstruction...")
    table_no_pandas = parquet_file.read()
    print(f"Columns (without pandas): {table_no_pandas.column_names}")
    
    # Read with read_table (which might use pandas metadata)
    table_with_pandas = pq.read_table(str(first_file))
    print(f"Columns (with read_table): {table_with_pandas.column_names}")
else:
    print("No parquet files found")
