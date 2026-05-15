#!/usr/bin/env python
"""
Generate simulated clickstream event data for the Multi-Cloud Data Lake Pipeline.

This script generates realistic clickstream events following the specified schema
and saves them as JSON files in the output/raw/ directory.

Schema:
- event_id: UUID
- user_id: Integer
- event_timestamp: ISO 8601 timestamp
- event_type: One of [page_view, product_view, add_to_cart, purchase]
- page_url: URL string
- product_id: Integer or null
"""

import json
import os
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# Configuration
OUTPUT_DIR = os.getenv('OUTPUT_RAW_PATH', './output/raw/')
NUM_EVENTS = 50000
NUM_USERS = 1000
NUM_PRODUCTS = 500

# Event types
EVENT_TYPES = ['page_view', 'product_view', 'add_to_cart', 'purchase']

# Base URLs for realistic simulation
BASE_URLS = [
    'https://example.com/',
    'https://example.com/products',
    'https://example.com/categories',
    'https://example.com/search',
    'https://example.com/deals',
]


def generate_page_url():
    """Generate a realistic page URL."""
    base_url = random.choice(BASE_URLS)
    if random.random() < 0.3:
        # Add product ID to some URLs
        product_id = random.randint(1, NUM_PRODUCTS)
        return f"{base_url}?product={product_id}"
    return base_url


def generate_event(user_id, event_timestamp, event_type):
    """Generate a single clickstream event."""
    product_id = None
    if event_type in ['product_view', 'add_to_cart', 'purchase']:
        product_id = random.randint(1, NUM_PRODUCTS)
    
    return {
        'event_id': str(uuid.uuid4()),
        'user_id': user_id,
        'event_timestamp': event_timestamp.isoformat() + 'Z',
        'event_type': event_type,
        'page_url': generate_page_url(),
        'product_id': product_id,
    }


def simulate_user_journey():
    """Simulate a realistic user journey with sequential events."""
    events = []
    user_id = random.randint(1, NUM_USERS)
    
    # Random journey type
    journey_type = random.choices(
        ['page_view_only', 'browse', 'purchase'],
        weights=[0.7, 0.2, 0.1]
    )[0]
    
    start_time = datetime.utcnow() - timedelta(days=random.randint(0, 5))
    
    if journey_type == 'page_view_only':
        num_events = random.randint(1, 3)
        events.append(('page_view', start_time))
        for _ in range(num_events - 1):
            start_time += timedelta(seconds=random.randint(10, 300))
            events.append(('page_view', start_time))
    
    elif journey_type == 'browse':
        start_time += timedelta(seconds=random.randint(5, 60))
        events.append(('page_view', start_time))
        start_time += timedelta(seconds=random.randint(10, 120))
        events.append(('product_view', start_time))
        start_time += timedelta(seconds=random.randint(5, 60))
        events.append(('product_view', start_time))
    
    elif journey_type == 'purchase':
        start_time += timedelta(seconds=random.randint(5, 60))
        events.append(('page_view', start_time))
        start_time += timedelta(seconds=random.randint(10, 120))
        events.append(('product_view', start_time))
        start_time += timedelta(seconds=random.randint(5, 60))
        events.append(('product_view', start_time))
        start_time += timedelta(seconds=random.randint(5, 60))
        events.append(('add_to_cart', start_time))
        start_time += timedelta(seconds=random.randint(30, 300))
        events.append(('purchase', start_time))
    
    return [(user_id, event_type, timestamp) for event_type, timestamp in events]


def main():
    """Main function to generate events."""
    # Create output directory
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    
    print(f"Generating {NUM_EVENTS} clickstream events...")
    
    events = []
    
    # Generate events through realistic user journeys
    while len(events) < NUM_EVENTS:
        journey = simulate_user_journey()
        events.extend(journey)
    
    # Trim to exact number if needed
    events = events[:NUM_EVENTS]
    
    # Write events to JSON files in batches
    batch_size = 1000
    batch_num = 0
    
    for i in range(0, len(events), batch_size):
        batch = events[i:i+batch_size]
        batch_num += 1
        
        filename = os.path.join(OUTPUT_DIR, f'events_batch_{batch_num:03d}.json')
        
        with open(filename, 'w') as f:
            for user_id, event_type, timestamp in batch:
                event = generate_event(user_id, timestamp, event_type)
                f.write(json.dumps(event) + '\n')
        
        print(f"  Batch {batch_num}: {filename} ({len(batch)} events)")
    
    print(f"\nSuccessfully generated {NUM_EVENTS} events in {batch_num} batches")
    print(f"Output location: {OUTPUT_DIR}")


if __name__ == '__main__':
    main()
