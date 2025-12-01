#!/usr/bin/env python3
"""
Main script for FullEnrich CSV Enrichment.

This script provides a complete workflow for:
1. Reading contact data from a CSV file
2. Enriching contacts using the FullEnrich API
3. Saving enriched data back to a CSV file

Designed to be production-ready with comprehensive error handling
and clear progress feedback.
"""

import sys
import os
import argparse
from pathlib import Path

# Import our custom modules
from config import FULLENRICH_API_KEY
from fullenrich_client import FullEnrichClient
from csv_processor import (
    detect_csv_format,
    prepare_contacts_for_api,
    merge_enriched_data,
    save_enriched_csv,
)

# Import polars for fast CSV handling
# Polars is significantly faster than pandas for data processing
import polars as pl


def main():
    """
    Main execution function.
    
    This orchestrates the entire enrichment process:
    1. Parse command-line arguments
    2. Load and validate CSV file
    3. Detect CSV format
    4. Prepare contacts for API
    5. Start enrichment job
    6. Poll for completion
    7. Merge results
    8. Save enriched CSV
    """
    # Set up command-line argument parsing
    # This allows users to specify the CSV file to process
    parser = argparse.ArgumentParser(
        description="Enrich contact data from CSV using FullEnrich API"
    )
    parser.add_argument(
        "csv_file",
        type=str,
        help="Path to the CSV file containing contact information",
    )
    parser.add_argument(
        "--enrichment-name",
        type=str,
        default=None,
        help="Name for this enrichment job (default: auto-generated from filename)",
    )
    
    args = parser.parse_args()
    
    # Step 1: Load and validate CSV file
    print("=" * 60)
    print("FullEnrich CSV Enrichment")
    print("=" * 60)
    print()
    
    csv_path = Path(args.csv_file)
    
    # Check if file exists
    if not csv_path.exists():
        print(f"❌ Error: CSV file not found: {csv_path}")
        sys.exit(1)
    
    print(f"📄 Loading CSV file: {csv_path}")
    
    try:
        # Read the CSV file into a Polars DataFrame
        # Polars is faster and more memory-efficient than pandas
        df = pl.read_csv(csv_path)
        print(f"   ✓ Loaded {len(df)} rows")
    except Exception as e:
        print(f"❌ Error reading CSV file: {e}")
        sys.exit(1)
    
    # Validate that we have data
    if len(df) == 0:
        print("❌ Error: CSV file is empty")
        sys.exit(1)
    
    # Step 2: Detect CSV format
    print()
    print("🔍 Detecting CSV format...")
    
    try:
        format_map = detect_csv_format(df)
        print("   ✓ Format detected:")
        for field, column in format_map.items():
            if column:
                print(f"     - {field}: {column}")
    except ValueError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    
    # Display sample data
    print()
    print("📋 Sample data (first 3 rows):")
    print(df.head(3))
    print()
    
    # Step 3: Prepare contacts for API
    print("🔄 Preparing contacts for FullEnrich API...")
    
    try:
        contacts = prepare_contacts_for_api(df, format_map)
        print(f"   ✓ Prepared {len(contacts)} contacts for enrichment")
        
        if len(contacts) == 0:
            print("❌ Error: No valid contacts found in CSV")
            sys.exit(1)
        
        # Show a sample contact
        if contacts:
            print()
            print("   Sample contact format (what we're sending to FullEnrich):")
            sample = contacts[0].copy()
            # Remove internal fields for display
            sample.pop('_original_index', None)
            for key, value in sample.items():
                if value:  # Only show non-empty fields
                    print(f"     {key}: {value}")
            print()
            print("   ⚠️  Verifying data quality:")
            if not sample.get('firstname') or not sample.get('lastname'):
                print("     ❌ Missing name information")
            else:
                print(f"     ✓ Name: {sample.get('firstname')} {sample.get('lastname')}")
            if not sample.get('domain') and not sample.get('company_name'):
                print("     ❌ Missing company/domain information")
            else:
                print(f"     ✓ Domain: {sample.get('domain') or sample.get('company_name')}")
            if not sample.get('linkedin_url'):
                print("     ⚠️  No LinkedIn URL (this can improve enrichment rates)")
            else:
                print(f"     ✓ LinkedIn URL provided")
    except Exception as e:
        print(f"❌ Error preparing contacts: {e}")
        sys.exit(1)
    
    # Step 4: Initialize FullEnrich client
    print()
    print("🔐 Connecting to FullEnrich API...")
    
    try:
        client = FullEnrichClient()
        print("   ✓ Client initialized")
    except Exception as e:
        print(f"❌ Error initializing client: {e}")
        sys.exit(1)
    
    # Step 5: Start enrichment job
    print()
    print("🚀 Starting enrichment job...")
    
    # Generate enrichment name if not provided
    enrichment_name = args.enrichment_name
    if not enrichment_name:
        # Use filename without extension as enrichment name
        enrichment_name = f"CSV Enrichment: {csv_path.stem}"
    
    try:
        # Add original index to each contact's custom field
        # This helps us match results back to original rows
        # FullEnrich requires custom values to be strings
        for i, contact in enumerate(contacts):
            if '_original_index' in contact:
                original_idx = contact['_original_index']
                contact['custom'] = {'_original_index': str(original_idx)}
                del contact['_original_index']
            else:
                # If no index was set, use the position in the list
                contact['custom'] = {'_original_index': str(i)}
        
        enrichment_id = client.start_bulk_enrichment(
            contacts=contacts,
            enrichment_name=enrichment_name,
        )
        print(f"   ✓ Enrichment started")
        print(f"   ✓ Enrichment ID: {enrichment_id}")
        print()
        print("   Note: FullEnrich processes enrichments asynchronously.")
        print("   We'll poll the API to check when it's complete...")
    except Exception as e:
        print(f"❌ Error starting enrichment: {e}")
        if hasattr(e, 'response'):
            print(f"   Response: {e.response.text}")
        sys.exit(1)
    
    # Step 6: Poll for completion
    print()
    print("⏳ Waiting for enrichment to complete...")
    print("   (This may take a few moments)")
    print()
    
    try:
        # Poll until the enrichment is finished
        # This method will check the status periodically
        # and return when the enrichment is complete
        enriched_results = client.poll_until_complete(
            enrichment_id=enrichment_id,
            verbose=True,
        )
        print()
        print("   ✓ Enrichment completed successfully!")
    except TimeoutError as e:
        print(f"❌ Error: {e}")
        print("   The enrichment is taking longer than expected.")
        print("   You can check the status manually in your FullEnrich dashboard.")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error polling for results: {e}")
        sys.exit(1)
    
    # Step 7: Merge results
    print()
    print("🔗 Merging enriched data with original CSV...")
    
    try:
        # The enriched results should already have _original_index in custom fields
        # from when we prepared the contacts. If not, we'll match by position.
        enriched_datas = enriched_results.get('datas', [])
        
        # Ensure custom fields have original indices for matching
        # This helps us map enriched results back to the correct CSV rows
        for i, enriched_item in enumerate(enriched_datas):
            if 'custom' not in enriched_item:
                enriched_item['custom'] = {}
            # If index not set, use position (assuming API returns in same order)
            if '_original_index' not in enriched_item.get('custom', {}):
                enriched_item['custom']['_original_index'] = i
        
        enriched_df = merge_enriched_data(df, enriched_results)
        print(f"   ✓ Merged {len(enriched_datas)} enriched contacts")
        
        # Show enrichment statistics
        # Polars uses filter() for null checking
        enriched_count = len(enriched_df.filter(pl.col('enrichment_status').is_not_null()))
        email_count = len(enriched_df.filter(pl.col('enriched_email').is_not_null()))
        phone_count = len(enriched_df.filter(pl.col('enriched_phone').is_not_null()))
        
        # Count emails by status quality
        deliverable_emails = len(enriched_df.filter(
            pl.col('enriched_email_status') == 'DELIVERABLE'
        ))
        high_probability_emails = len(enriched_df.filter(
            pl.col('enriched_email_status') == 'HIGH_PROBABILITY'
        ))
        catch_all_emails = len(enriched_df.filter(
            pl.col('enriched_email_status') == 'CATCH_ALL'
        ))
        
        print()
        print("   Enrichment Statistics:")
        print(f"     - Contacts processed: {len(enriched_df)}")
        print(f"     - Successfully enriched: {enriched_count}")
        print(f"     - Emails found: {email_count}")
        if email_count > 0:
            print(f"       • Deliverable (verified): {deliverable_emails}")
            print(f"       • High probability: {high_probability_emails}")
            print(f"       • Catch-all (⚠️  may not be deliverable): {catch_all_emails}")
            if catch_all_emails > 0:
                print()
                print("   ⚠️  WARNING: Some emails are CATCH_ALL status.")
                print("      These are domain catch-all addresses and may not be")
                print("      deliverable to the specific person. FullEnrich could not")
                print("      find a verified deliverable email for these contacts.")
        print(f"     - Phone numbers found: {phone_count}")
        
        # Show credit usage
        credits_used = enriched_results.get('cost', {}).get('credits', 0)
        if credits_used:
            print(f"     - Credits used: {credits_used}")
    except Exception as e:
        print(f"❌ Error merging results: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Step 8: Save enriched CSV (append to original file)
    print()
    print("💾 Saving enriched data to CSV...")
    
    try:
        # Save enriched data back to the original CSV file
        output_path = save_enriched_csv(enriched_df, str(csv_path))
        print(f"   ✓ Enriched data appended to: {csv_path}")
    except Exception as e:
        print(f"❌ Error saving CSV: {e}")
        sys.exit(1)
    
    # Success!
    print()
    print("=" * 60)
    print("✅ Enrichment complete!")
    print("=" * 60)
    print()
    print(f"Your enriched data has been saved to:")
    print(f"  {csv_path}")
    print()
    print("The original CSV file has been updated with enriched contact information.")


if __name__ == "__main__":
    # Run the main function
    # This is the entry point when the script is executed
    main()

