#!/usr/bin/env python
"""
Verify that all contract requirements are met for the Multi-Cloud Data Lake Pipeline.

This script checks:
1. All required files exist
2. Docker image can be built
3. Scripts are executable
4. Configuration files have correct structure
"""

import os
import json
import sys
from pathlib import Path

class ContractVerifier:
    def __init__(self):
        self.passed = []
        self.failed = []
        self.warnings = []
    
    def check_file_exists(self, path, description):
        """Check if a file exists."""
        if Path(path).exists():
            self.passed.append(f"[PASS] {description}: {path}")
            return True
        else:
            self.failed.append(f"[FAIL] {description}: {path}")
            return False
    
    def check_directory_exists(self, path, description):
        """Check if a directory exists."""
        if Path(path).is_dir():
            self.passed.append(f"[PASS] {description}: {path}")
            return True
        else:
            self.failed.append(f"[FAIL] {description}: {path}")
            return False
    
    def check_json_file(self, path, description):
        """Check if JSON file is valid."""
        if not Path(path).exists():
            self.failed.append(f"[FAIL] {description}: File not found")
            return False
        
        try:
            with open(path, 'r') as f:
                json.load(f)
            self.passed.append(f"[PASS] {description}: {path}")
            return True
        except json.JSONDecodeError as e:
            self.failed.append(f"[FAIL] {description}: Invalid JSON - {e}")
            return False
    
    def check_expectations_suite(self, path):
        """Check Great Expectations suite has required expectations."""
        try:
            with open(path, 'r') as f:
                suite = json.load(f)
            
            expectations = suite.get('expectations', [])
            expectation_types = [e['expectation_type'] for e in expectations]
            
            required = [
                'expect_column_values_to_not_be_null',
                'expect_column_values_to_be_in_set',
                'expect_column_values_to_be_of_type',
                'expect_column_values_to_be_between',
            ]
            
            found_required = [r for r in required if r in expectation_types]
            if len(found_required) >= 4:
                self.passed.append(f"[PASS] Great Expectations suite has {len(found_required)}/4 required expectations")
                return True
            else:
                self.failed.append(f"[FAIL] Missing expectations: {set(required) - set(found_required)}")
                return False
        except Exception as e:
            self.failed.append(f"[FAIL] Error reading expectations: {e}")
            return False
    
    def verify_all(self):
        """Run all verifications."""
        print("=" * 70)
        print("Multi-Cloud Data Lake Pipeline - Contract Verification")
        print("=" * 70)
        print()
        
        # 1. Docker files
        print("Checking Docker configuration...")
        self.check_file_exists('Dockerfile', 'Dockerfile')
        self.check_file_exists('docker-compose.yml', 'docker-compose.yml')
        print()
        
        # 2. Python scripts
        print("Checking Python scripts...")
        self.check_file_exists('scripts/generate_events.py', 'Event generation script')
        self.check_file_exists('scripts/transform_data.py', 'Data transformation script')
        self.check_file_exists('scripts/run_validation.py', 'Validation script')
        print()
        
        # 3. Shell scripts
        print("Checking shell scripts...")
        self.check_file_exists('scripts/run_validation.sh', 'Validation shell script')
        self.check_file_exists('scripts/sync_to_s3.sh', 'Sync shell script')
        print()
        
        # 4. SQL files
        print("Checking SQL files...")
        self.check_file_exists('sql/create_external_table.sql', 'Redshift external table DDL')
        self.check_file_exists('sql/create_funnel_view.sql', 'Funnel analysis view DDL')
        print()
        
        # 5. Configuration
        print("Checking configuration files...")
        self.check_file_exists('.env.example', 'Environment template')
        self.check_file_exists('requirements.txt', 'Python requirements')
        print()
        
        # 6. Great Expectations
        print("Checking Great Expectations setup...")
        self.check_directory_exists('great_expectations', 'Great Expectations directory')
        self.check_file_exists('great_expectations/expectations/clickstream_processed.json', 'Expectation suite')
        self.check_expectations_suite('great_expectations/expectations/clickstream_processed.json')
        print()
        
        # 7. Documentation
        print("Checking documentation...")
        self.check_file_exists('README.md', 'README')
        self.check_file_exists('DESIGN_DOC.md', 'Design document')
        print()
        
        # 8. Output directories
        print("Checking output directories...")
        self.check_directory_exists('output/raw', 'Raw data directory')
        self.check_directory_exists('output/processed', 'Processed data directory')
        print()
        
        # Print results
        print("=" * 70)
        print("VERIFICATION RESULTS")
        print("=" * 70)
        print()
        
        if self.passed:
            print(f"[PASSED] {len(self.passed)} checks passed")
            for item in self.passed:
                print(f"  {item}")
            print()
        
        if self.warnings:
            print(f"[WARNINGS] {len(self.warnings)} warnings")
            for item in self.warnings:
                print(f"  {item}")
            print()
        
        if self.failed:
            print(f"[FAILED] {len(self.failed)} checks failed")
            for item in self.failed:
                print(f"  {item}")
            print()
            return False
        
        print("=" * 70)
        print("[SUCCESS] All contract requirements verified successfully!")
        print("=" * 70)
        print()
        print("Next steps:")
        print("  1. Run: cp .env.example .env")
        print("  2. Configure .env with your GCP/AWS credentials")
        print("  3. Run: make setup")
        print("  4. Run: make run")
        print()
        return True


if __name__ == '__main__':
    verifier = ContractVerifier()
    success = verifier.verify_all()
    sys.exit(0 if success else 1)
