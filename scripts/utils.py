"""
Utility functions for the Multi-Cloud Data Lake Pipeline
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Any
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def load_environment():
    """Load and validate environment variables."""
    from dotenv import load_dotenv
    load_dotenv()
    
    required_vars = [
        'OUTPUT_RAW_PATH',
        'OUTPUT_PROCESSED_PATH',
    ]
    
    config = {}
    for var in required_vars:
        value = os.getenv(var)
        if not value:
            logger.warning(f"Environment variable {var} not set")
        config[var] = value
    
    return config


def create_directories(paths: List[str]):
    """Create directories if they don't exist."""
    for path in paths:
        Path(path).mkdir(parents=True, exist_ok=True)
        logger.info(f"Directory ready: {path}")


def count_json_files(path: str) -> int:
    """Count JSON files in a directory."""
    json_files = list(Path(path).glob('*.json'))
    return len(json_files)


def count_parquet_files(path: str) -> int:
    """Count Parquet files in a directory (recursive)."""
    parquet_files = list(Path(path).rglob('*.parquet'))
    return len(parquet_files)


def count_json_records(path: str) -> int:
    """Count total JSON records in all files."""
    total = 0
    json_files = list(Path(path).glob('*.json'))
    for json_file in json_files:
        with open(json_file, 'r') as f:
            total += sum(1 for _ in f if _.strip())
    return total


def validate_json_structure(json_obj: Dict[str, Any], required_fields: List[str]) -> bool:
    """Validate JSON object has required fields."""
    return all(field in json_obj for field in required_fields)


def get_partition_info(base_path: str) -> Dict[str, int]:
    """Get information about data partitions."""
    partition_info = {
        'total_partitions': 0,
        'dates': set(),
        'event_types': set(),
        'files_per_partition': []
    }
    
    base_path = Path(base_path)
    for date_dir in base_path.glob('event_date=*'):
        partition_info['dates'].add(date_dir.name.split('=')[1])
        for type_dir in date_dir.glob('event_type=*'):
            partition_info['event_types'].add(type_dir.name.split('=')[1])
            parquet_files = list(type_dir.glob('*.parquet'))
            partition_info['files_per_partition'].append(len(parquet_files))
            partition_info['total_partitions'] += 1
    
    return {
        'total_partitions': partition_info['total_partitions'],
        'num_dates': len(partition_info['dates']),
        'num_event_types': len(partition_info['event_types']),
        'dates': sorted(list(partition_info['dates'])),
        'event_types': sorted(list(partition_info['event_types'])),
        'avg_files_per_partition': sum(partition_info['files_per_partition']) / len(partition_info['files_per_partition']) if partition_info['files_per_partition'] else 0
    }


def print_summary_statistics(stats: Dict[str, Any]):
    """Pretty print summary statistics."""
    print("\n" + "="*60)
    print("Pipeline Statistics")
    print("="*60)
    for key, value in stats.items():
        if isinstance(value, (int, float)):
            print(f"{key:.<40} {value}")
        elif isinstance(value, list):
            print(f"{key:.<40} {', '.join(map(str, value))}")
        else:
            print(f"{key:.<40} {value}")
    print("="*60 + "\n")


def get_file_size(path: str) -> str:
    """Get human-readable file size."""
    size_bytes = Path(path).stat().st_size
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"


def get_directory_size(path: str) -> str:
    """Get human-readable total directory size."""
    total_bytes = sum(f.stat().st_size for f in Path(path).rglob('*') if f.is_file())
    
    for unit in ['B', 'KB', 'MB', 'GB']:
        if total_bytes < 1024:
            return f"{total_bytes:.2f} {unit}"
        total_bytes /= 1024
    return f"{total_bytes:.2f} TB"


if __name__ == '__main__':
    # Test utility functions
    env = load_environment()
    print(f"Environment loaded: {env}")
    
    # Check data
    raw_path = env.get('OUTPUT_RAW_PATH', './output/raw/')
    processed_path = env.get('OUTPUT_PROCESSED_PATH', './output/processed/')
    
    if Path(raw_path).exists():
        json_count = count_json_files(raw_path)
        print(f"JSON files in {raw_path}: {json_count}")
    
    if Path(processed_path).exists():
        parquet_count = count_parquet_files(processed_path)
        print(f"Parquet files in {processed_path}: {parquet_count}")
        
        partition_info = get_partition_info(processed_path)
        print_summary_statistics(partition_info)
