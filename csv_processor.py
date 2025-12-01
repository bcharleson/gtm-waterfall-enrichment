"""
CSV Processing Module.

This module handles reading CSV files, detecting their format,
preparing data for the FullEnrich API, and merging results back.

Uses Polars for fast, efficient CSV processing.
"""

import polars as pl
from typing import Dict, List, Any, Optional
from datetime import datetime


def detect_csv_format(df: pl.DataFrame) -> Dict[str, str]:
    """
    Auto-detect CSV column format.
    
    FullEnrich requires either:
    1. firstname + lastname + (company_name or domain)
    2. linkedin_url
    
    This function tries to identify which columns in the CSV
    correspond to these required fields. It's flexible with
    column name variations (case-insensitive, common aliases).
    
    Args:
        df: Polars DataFrame from the CSV file
    
    Returns:
        Dictionary mapping detected fields:
        {
            'firstname': 'column_name',
            'lastname': 'column_name',
            'company_name': 'column_name' or None,
            'domain': 'column_name' or None,
            'linkedin_url': 'column_name' or None,
        }
    
    Raises:
        ValueError: If required fields cannot be detected
    """
    # Get column names in lowercase for case-insensitive matching
    columns_lower = {col.lower(): col for col in df.columns}
    
    detected = {
        'firstname': None,
        'lastname': None,
        'company_name': None,
        'domain': None,
        'linkedin_url': None,
    }
    
    # Try to find firstname column
    # Common variations: firstname, first_name, first, fname
    for pattern in ['firstname', 'first_name', 'first', 'fname']:
        if pattern in columns_lower:
            detected['firstname'] = columns_lower[pattern]
            break
    
    # Try to find lastname column
    # Common variations: lastname, last_name, last, lname, surname
    for pattern in ['lastname', 'last_name', 'last', 'lname', 'surname']:
        if pattern in columns_lower:
            detected['lastname'] = columns_lower[pattern]
            break
    
    # Try to find company_name column
    # Common variations: company_name, company, companyname, org, organization
    for pattern in ['company_name', 'company', 'companyname', 'org', 'organization']:
        if pattern in columns_lower:
            detected['company_name'] = columns_lower[pattern]
            break
    
    # Try to find domain column
    # Common variations: domain, company_domain, website, website_domain
    for pattern in ['domain', 'company_domain', 'website', 'website_domain', 'company_domain']:
        if pattern in columns_lower:
            detected['domain'] = columns_lower[pattern]
            break
    
    # Try to find linkedin_url column
    # Common variations: linkedin_url, linkedin, linkedin_profile, linked_in_url
    for pattern in ['linkedin_url', 'linkedin', 'linkedin_profile', 'linked_in_url', 'linkedinurl']:
        if pattern in columns_lower:
            detected['linkedin_url'] = columns_lower[pattern]
            break
    
    # Check if we have a "name" column that we can split
    # Some CSVs have "John Doe" in a single "name" column
    if 'name' in columns_lower and not (detected['firstname'] and detected['lastname']):
        # We'll handle name splitting in prepare_contacts_for_api
        pass
    
    # Validate that we have the minimum required fields
    # Option 1: firstname + lastname + (company_name or domain)
    has_name_fields = detected['firstname'] and detected['lastname']
    has_company = detected['company_name'] or detected['domain']
    
    # Option 2: linkedin_url
    has_linkedin = detected['linkedin_url']
    
    if not ((has_name_fields and has_company) or has_linkedin):
        # Try to split a "name" column as fallback
        if 'name' in columns_lower:
            # We can work with this, but warn the user
            pass
        else:
            raise ValueError(
                "Could not detect required CSV format.\n"
                "Required: (firstname + lastname + company/domain) OR linkedin_url\n"
                f"Found columns: {', '.join(df.columns)}"
            )
    
    return detected


def prepare_contacts_for_api(
    df: pl.DataFrame,
    format_map: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """
    Convert DataFrame rows to FullEnrich API format.
    
    This function takes the CSV data and transforms it into the
    format expected by the FullEnrich API. It handles missing
    fields gracefully and maps detected columns correctly.
    
    Args:
        df: Polars DataFrame from the CSV file
        format_map: Dictionary from detect_csv_format().
                   If None, will auto-detect format.
    
    Returns:
        List of contact dictionaries ready for FullEnrich API
    """
    # Auto-detect format if not provided
    if format_map is None:
        format_map = detect_csv_format(df)
    
    contacts = []
    
    # Convert Polars DataFrame to dictionary of rows for easier iteration
    # Polars is faster than pandas, but we need to iterate row by row here
    df_dict = df.to_dicts()
    
    # Process each row in the DataFrame
    for idx, row in enumerate(df_dict):
        contact = {}
        
        # Handle name fields
        # If we have firstname/lastname columns, use them
        if format_map.get('firstname') and format_map.get('lastname'):
            firstname_col = format_map['firstname']
            lastname_col = format_map['lastname']
            
            # Get values, handling None/null
            firstname = row.get(firstname_col)
            lastname = row.get(lastname_col)
            
            # Convert to string and strip whitespace
            if firstname is not None:
                contact['firstname'] = str(firstname).strip()
            if lastname is not None:
                contact['lastname'] = str(lastname).strip()
        
        # Handle "name" column splitting (e.g., "John Doe")
        elif 'name' in [col.lower() for col in df.columns]:
            name_col = None
            for col in df.columns:
                if col.lower() == 'name':
                    name_col = col
                    break
            
            if name_col and row.get(name_col) is not None:
                name_parts = str(row[name_col]).strip().split(maxsplit=1)
                if len(name_parts) >= 2:
                    contact['firstname'] = name_parts[0]
                    contact['lastname'] = name_parts[1]
                elif len(name_parts) == 1:
                    contact['firstname'] = name_parts[0]
        
        # Handle company information
        # FullEnrich accepts either company_name or domain
        if format_map.get('company_name'):
            company_col = format_map['company_name']
            if row.get(company_col) is not None:
                contact['company_name'] = str(row[company_col]).strip()
        
        if format_map.get('domain'):
            domain_col = format_map['domain']
            if row.get(domain_col) is not None:
                contact['domain'] = str(row[domain_col]).strip()
        
        # Handle LinkedIn URL
        if format_map.get('linkedin_url'):
            linkedin_col = format_map['linkedin_url']
            if row.get(linkedin_col) is not None:
                linkedin_url = str(row[linkedin_col]).strip()
                # Validate it looks like a LinkedIn URL
                if linkedin_url.startswith('http') and 'linkedin.com' in linkedin_url:
                    contact['linkedin_url'] = linkedin_url
        
        # Only add contact if it has required fields
        # Required: (firstname + lastname + company/domain) OR linkedin_url
        has_name = contact.get('firstname') and contact.get('lastname')
        has_company = contact.get('company_name') or contact.get('domain')
        has_linkedin = contact.get('linkedin_url')
        
        if (has_name and has_company) or has_linkedin:
            # Store original row index for merging results later
            contact['_original_index'] = idx
            contacts.append(contact)
        else:
            # Skip rows that don't have required fields
            print(f"  Warning: Row {idx} skipped - missing required fields")
    
    return contacts


def merge_enriched_data(
    original_df: pl.DataFrame,
    enriched_results: Dict[str, Any],
) -> pl.DataFrame:
    """
    Merge FullEnrich API results back into the original DataFrame.
    
    This function takes the enriched data from the API and adds it
    as new columns to the original CSV data. This preserves all
    original information while adding the enriched contact details.
    
    Args:
        original_df: The original Polars DataFrame from the CSV
        enriched_results: The result dictionary from FullEnrich API
                          (from get_enrichment_result or poll_until_complete)
    
    Returns:
        Polars DataFrame with original data plus enriched columns
    """
    # Create a copy to avoid modifying the original
    result_df = original_df.clone()
    
    # Initialize lists for new columns
    enriched_emails = [None] * len(result_df)
    enriched_email_statuses = [None] * len(result_df)
    enriched_phones = [None] * len(result_df)
    enrichment_statuses = [None] * len(result_df)
    credits_used = None
    
    # Extract enriched data from API response
    enriched_datas = enriched_results.get('datas', [])
    
    # Process each enriched contact
    for enriched_item in enriched_datas:
        # Get the custom field that stores our original index
        custom = enriched_item.get('custom', {})
        original_index = custom.get('_original_index')
        
        # Convert to integer if it's a string (API returns custom values as strings)
        if original_index is not None:
            try:
                original_index = int(original_index)
            except (ValueError, TypeError):
                original_index = None
        
        # If we don't have the index, skip this item
        # The index should have been set when preparing contacts
        if original_index is None or original_index >= len(result_df):
            continue
        
        # Get enriched contact information
        contact = enriched_item.get('contact', {})
        
        # Extract email - prioritize DELIVERABLE emails over CATCH_ALL
        # Check all available emails and pick the best one
        emails = contact.get('emails', [])
        personal_emails = contact.get('personal_emails', [])
        most_probable_email = contact.get('most_probable_email')
        most_probable_email_status = contact.get('most_probable_email_status')
        most_probable_personal_email = contact.get('most_probable_personal_email')
        most_probable_personal_email_status = contact.get('most_probable_personal_email_status')
        
        # Strategy: Find the best email by status priority
        # ONLY accept DELIVERABLE or HIGH_PROBABILITY emails - NO CATCH_ALL
        # Priority: DELIVERABLE > HIGH_PROBABILITY (CATCH_ALL is rejected)
        best_email = None
        best_status = None
        
        # Check personal emails first (often more reliable)
        if most_probable_personal_email:
            if most_probable_personal_email_status == 'DELIVERABLE' or most_probable_personal_email_status == 'HIGH_PROBABILITY':
                best_email = most_probable_personal_email
                best_status = most_probable_personal_email_status
        
        if not best_email and personal_emails:
            for pe in personal_emails:
                pe_status = pe.get('status')
                if pe_status == 'DELIVERABLE' or pe_status == 'HIGH_PROBABILITY':
                    best_email = pe.get('email')
                    best_status = pe_status
                    break
        
        # Check work emails if no deliverable personal email found
        if not best_email:
            # Look for DELIVERABLE or HIGH_PROBABILITY in emails array
            for email_obj in emails:
                email_status = email_obj.get('status')
                if email_status == 'DELIVERABLE' or email_status == 'HIGH_PROBABILITY':
                    best_email = email_obj.get('email')
                    best_status = email_status
                    break
            
            # If no DELIVERABLE/HIGH_PROBABILITY in array, check most_probable_email
            if not best_email and most_probable_email:
                if most_probable_email_status == 'DELIVERABLE' or most_probable_email_status == 'HIGH_PROBABILITY':
                    best_email = most_probable_email
                    best_status = most_probable_email_status
        
        # ONLY save if we have a valid email (DELIVERABLE or HIGH_PROBABILITY)
        # CATCH_ALL emails are completely rejected
        if best_email:
            enriched_emails[original_index] = best_email
            enriched_email_statuses[original_index] = best_status
        else:
            # No valid email found - leave empty
            enriched_email_statuses[original_index] = 'NOT_FOUND'
        
        # Extract phone (prefer most_probable_phone, fallback to first in phones array)
        most_probable_phone = contact.get('most_probable_phone')
        phones = contact.get('phones', [])
        
        if most_probable_phone:
            enriched_phones[original_index] = most_probable_phone
        elif phones and len(phones) > 0:
            enriched_phones[original_index] = phones[0].get('number')
        
        # Mark as enriched
        enrichment_statuses[original_index] = 'enriched'
    
    # Get credit cost information
    cost = enriched_results.get('cost', {})
    credits_used = cost.get('credits', 0)
    
    # Add new columns to the DataFrame using Polars' with_columns
    result_df = result_df.with_columns([
        pl.Series("enriched_email", enriched_emails),
        pl.Series("enriched_email_status", enriched_email_statuses),
        pl.Series("enriched_phone", enriched_phones),
        pl.Series("enrichment_status", enrichment_statuses),
        pl.Series("enrichment_credits_used", [credits_used] * len(result_df)),
    ])
    
    return result_df


def save_enriched_csv(df: pl.DataFrame, output_path: str) -> str:
    """
    Save enriched DataFrame to CSV file.
    
    Overwrites the original CSV file with enriched data.
    Polars provides fast CSV writing capabilities.
    
    Args:
        df: Polars DataFrame with enriched data
        output_path: Path to save the CSV file (will overwrite existing file)
    
    Returns:
        Path to the saved CSV file
    """
    import os
    
    # Create parent directory if it doesn't exist
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
    
    # Save to CSV using Polars' fast CSV writer (overwrites existing file)
    df.write_csv(output_path)
    
    return output_path
