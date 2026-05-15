#!/usr/bin/env python
"""
Run data quality validation against processed Parquet data.

This script:
1. Loads the processed Parquet files from the output directory
2. Validates them against defined quality rules
3. Generates a validation report
4. Exits with code 0 if validation succeeds, 1 if it fails
"""

import os
import sys
from pathlib import Path
import traceback
from datetime import datetime

import pandas as pd
import pyarrow.parquet as pq

# Configuration
DATA_PATH = os.getenv('OUTPUT_PROCESSED_PATH', './output/processed/')
GE_DIR = os.getenv('GE_DIR', './great_expectations')
REPORT_DIR = Path(GE_DIR) / 'uncommitted' / 'data_docs' / 'local_site'


def validate_parquet_data(data_path):
    """
    Validate Parquet data against defined rules.
    """
    print("=" * 60)
    print("Data Quality Validation")
    print("=" * 60)
    
    # Find all Parquet files
    parquet_files = list(Path(data_path).rglob('*.parquet'))
    if not parquet_files:
        print(f"ERROR: No Parquet files found in {data_path}")
        return False
    
    print(f"\nFound {len(parquet_files)} Parquet files")
    
    # Collect data from all files, reconstructing partition columns
    all_data = []
    for pf in parquet_files:
        try:
            # Extract partition values from directory path
            # Path structure: event_date=YYYY-MM-DD/event_type=<type>/data.parquet
            parts = str(pf).split(os.sep)
            event_date_dir = None
            event_type_dir = None
            
            # Find the partition directories
            for i, part in enumerate(parts):
                if part.startswith('event_date='):
                    event_date_dir = part.split('=')[1]
                if part.startswith('event_type='):
                    event_type_dir = part.split('=')[1]
            
            # Use ParquetFile to avoid dataset auto-partitioning
            pf_obj = pq.ParquetFile(str(pf))
            table = pf_obj.read()
            df = table.to_pandas()
            
            # Add partition columns
            if event_date_dir:
                df['event_date'] = event_date_dir
            if event_type_dir:
                df['event_type'] = event_type_dir
            
            all_data.append(df)
            print(f"  ✓ {event_date_dir}/{event_type_dir} ({len(df)} rows)")
        except Exception as e:
            print(f"  ✗ Error reading {pf}: {e}")
            return False
    
    # Combine all data
    combined_df = pd.concat(all_data, ignore_index=True)
    print(f"\nTotal records: {len(combined_df):,}")
    print(f"Columns: {list(combined_df.columns)}")
    
    # Validation rules
    print("\n" + "=" * 60)
    print("Running Validation Rules")
    print("=" * 60)
    
    validation_results = []
    
    # Rule 1: event_id not null
    rule_name = "expect_column_values_to_not_be_null for event_id"
    passed = combined_df['event_id'].notna().all()
    validation_results.append((rule_name, passed))
    print(f"\n✓ {rule_name}: {passed}")
    if not passed:
        print(f"  Failed rows: {combined_df[combined_df['event_id'].isna()].shape[0]}")
    
    # Rule 2: user_id not null
    rule_name = "expect_column_values_to_not_be_null for user_id"
    passed = combined_df['user_id'].notna().all()
    validation_results.append((rule_name, passed))
    print(f"✓ {rule_name}: {passed}")
    if not passed:
        print(f"  Failed rows: {combined_df[combined_df['user_id'].isna()].shape[0]}")
    
    # Rule 3: event_type in set
    rule_name = "expect_column_values_to_be_in_set for event_type"
    valid_event_types = {'page_view', 'product_view', 'add_to_cart', 'purchase'}
    passed = combined_df['event_type'].isin(valid_event_types).all()
    validation_results.append((rule_name, passed))
    print(f"✓ {rule_name}: {passed}")
    if not passed:
        invalid = combined_df[~combined_df['event_type'].isin(valid_event_types)]
        print(f"  Found invalid values: {invalid['event_type'].unique()}")
    
    # Rule 4: user_id is numeric
    rule_name = "expect_column_values_to_be_of_type for user_id (numeric)"
    passed = pd.api.types.is_integer_dtype(combined_df['user_id'])
    validation_results.append((rule_name, passed))
    print(f"✓ {rule_name}: {passed}")
    if not passed:
        print(f"  Actual type: {combined_df['user_id'].dtype}")
    
    # Rule 5: event_timestamp not null and within reasonable range
    rule_name = "expect_column_values_to_not_be_null for event_timestamp"
    passed = combined_df['event_timestamp'].notna().all()
    validation_results.append((rule_name, passed))
    print(f"✓ {rule_name}: {passed}")
    if not passed:
        print(f"  Failed rows: {combined_df[combined_df['event_timestamp'].isna()].shape[0]}")
    
    # Rule 6: event_timestamp not in future
    rule_name = "expect_column_values_to_be_between for event_timestamp (no future dates)"
    now = pd.Timestamp.now()  # Use naive timestamp
    passed = (combined_df['event_timestamp'] <= now).all()
    validation_results.append((rule_name, passed))
    print(f"✓ {rule_name}: {passed}")
    if not passed:
        future_dates = combined_df[combined_df['event_timestamp'] > now]
        print(f"  Found {len(future_dates)} future dates")
        print(f"  Max date: {combined_df['event_timestamp'].max()}")
    
    # Summary
    print("\n" + "=" * 60)
    print("Validation Summary")
    print("=" * 60)
    
    passed_count = sum(1 for _, passed in validation_results if passed)
    total_count = len(validation_results)
    
    for rule_name, passed in validation_results:
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {rule_name}")
    
    print(f"\nResult: {passed_count}/{total_count} validations passed")
    
    # Generate report
    try:
        generate_report(validation_results, combined_df)
    except Exception as e:
        print(f"Warning: Could not generate HTML report: {e}")
    
    # Return success if all validations passed
    return passed_count == total_count


def generate_report(validation_results, df):
    """Generate an HTML validation report."""
    report_dir = REPORT_DIR
    report_dir.mkdir(parents=True, exist_ok=True)
    
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Data Quality Validation Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f9f9f9; }}
        .container {{ max-width: 900px; margin: 0 auto; background: white; padding: 20px; border-radius: 5px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 2px solid #4CAF50; padding-bottom: 10px; }}
        .summary {{ margin: 20px 0; padding: 15px; background: #f5f5f5; border-left: 4px solid #4CAF50; }}
        .pass {{ color: green; font-weight: bold; }}
        .fail {{ color: red; font-weight: bold; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background: #4CAF50; color: white; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        .timestamp {{ color: #666; font-size: 0.9em; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Data Quality Validation Report</h1>
        <p class="timestamp">Generated: {datetime.now().isoformat()}</p>
        
        <div class="summary">
            <h2>Dataset Summary</h2>
            <ul>
                <li><strong>Total Records:</strong> {len(df):,}</li>
                <li><strong>Columns:</strong> {len(df.columns)}</li>
                <li><strong>Date Range:</strong> {df['event_timestamp'].min()} to {df['event_timestamp'].max()}</li>
                <li><strong>Event Types:</strong> {', '.join(sorted(df['event_type'].unique()))}</li>
                <li><strong>Unique Users:</strong> {df['user_id'].nunique():,}</li>
            </ul>
        </div>
        
        <h2>Validation Results</h2>
        <table>
            <tr>
                <th>Validation Rule</th>
                <th>Status</th>
            </tr>
    """
    
    for rule_name, passed in validation_results:
        status = '<span class="pass">✓ PASS</span>' if passed else '<span class="fail">✗ FAIL</span>'
        html_content += f"            <tr><td>{rule_name}</td><td>{status}</td></tr>\n"
    
    html_content += """        </table>
    </div>
</body>
</html>
    """
    
    report_file = report_dir / 'index.html'
    with open(report_file, 'w') as f:
        f.write(html_content)
    
    print(f"\nValidation report generated: {report_file}")


def main():
    """Main validation pipeline."""
    try:
        success = validate_parquet_data(DATA_PATH)
        
        print("\n" + "=" * 60)
        if success:
            print("✓ All validations passed!")
            print("=" * 60)
            sys.exit(0)
        else:
            print("✗ Some validations failed!")
            print("=" * 60)
            sys.exit(1)
    except Exception as e:
        print(f"\nERROR: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
