"""
FullEnrich API Client Module.

This module provides a client class to interact with the FullEnrich API.
The FullEnrich API is asynchronous - when you start an enrichment,
you receive an ID and must poll for results or use a webhook.

This implementation uses polling to check enrichment status periodically.
"""

import time
import requests
from typing import List, Dict, Optional, Any
from config import (
    FULLENRICH_API_KEY,
    ENRICHMENT_BULK_ENDPOINT,
    ENRICHMENT_RESULT_ENDPOINT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_MAX_WAIT_TIME,
    DEFAULT_ENRICH_FIELDS,
)


class FullEnrichClient:
    """
    Client for interacting with the FullEnrich API.
    
    This class handles:
    - Starting bulk enrichment jobs
    - Polling for enrichment completion
    - Retrieving enrichment results
    
    The FullEnrich API works asynchronously:
    1. You submit contacts for enrichment
    2. You receive an enrichment_id
    3. You poll the API to check status
    4. When status is "FINISHED", you retrieve the results
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the FullEnrich client.
        
        Args:
            api_key: FullEnrich API key. If not provided, uses the key from config.
        """
        self.api_key = api_key or FULLENRICH_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def start_bulk_enrichment(
        self,
        contacts: List[Dict[str, Any]],
        enrichment_name: str,
        enrich_fields: Optional[List[str]] = None,
    ) -> str:
        """
        Start a bulk enrichment job.
        
        This sends a POST request to FullEnrich with your contacts.
        The API returns immediately with an enrichment_id - the actual
        enrichment happens asynchronously in the background.
        
        Args:
            contacts: List of contact dictionaries. Each contact should have:
                - firstname and lastname (or linkedin_url)
                - company_name or domain
                - Optionally: linkedin_url for better results
            enrichment_name: A descriptive name for this enrichment job
                (visible in your FullEnrich dashboard)
            enrich_fields: Fields to enrich. Defaults to emails and phones.
        
        Returns:
            enrichment_id: UUID string that identifies this enrichment job
        
        Raises:
            requests.RequestException: If the API request fails
            ValueError: If the response doesn't contain an enrichment_id
        """
        # Prepare the request payload
        # FullEnrich accepts up to 100 contacts per request
        payload = {
            "name": enrichment_name,
            "datas": contacts,
        }

        # Add enrich_fields to each contact if specified
        # This allows us to customize what data we want for each contact
        if enrich_fields:
            for contact in payload["datas"]:
                contact["enrich_fields"] = enrich_fields
        else:
            # Use default enrich fields if none specified
            for contact in payload["datas"]:
                contact["enrich_fields"] = DEFAULT_ENRICH_FIELDS

        # Make the API request
        # This is a POST request because we're creating a new enrichment job
        response = requests.post(
            ENRICHMENT_BULK_ENDPOINT,
            json=payload,
            headers=self.headers,
        )

        # Check if the request was successful
        response.raise_for_status()

        # Parse the response
        # The API returns JSON with an enrichment_id
        result = response.json()
        enrichment_id = result.get("enrichment_id")

        if not enrichment_id:
            raise ValueError(
                f"API response missing enrichment_id. Response: {result}"
            )

        return enrichment_id

    def get_enrichment_result(
        self, enrichment_id: str, force_results: bool = False
    ) -> Dict[str, Any]:
        """
        Get the result of an enrichment job.
        
        This checks the status and retrieves results if the enrichment
        is complete. The status can be:
        - CREATED: Job just created
        - IN_PROGRESS: Enrichment is running
        - FINISHED: Enrichment complete, results available
        - CANCELED: Job was canceled
        - CREDITS_INSUFFICIENT: Not enough credits
        - RATE_LIMIT: Rate limit exceeded
        
        Args:
            enrichment_id: The ID returned from start_bulk_enrichment
            force_results: If True, return partial results even if not finished
                (not recommended for regular use)
        
        Returns:
            Dictionary containing:
                - id: The enrichment_id
                - name: The enrichment name
                - status: Current status (CREATED, IN_PROGRESS, FINISHED, etc.)
                - datas: List of enriched contact data (if status is FINISHED)
                - cost: Credit cost information
        
        Raises:
            requests.RequestException: If the API request fails
        """
        # Build the endpoint URL with the enrichment_id
        url = f"{ENRICHMENT_RESULT_ENDPOINT}/{enrichment_id}"

        # Add query parameter if forcing results
        params = {}
        if force_results:
            params["forceResults"] = "true"

        # Make the GET request
        # This retrieves the current status and results (if available)
        response = requests.get(url, headers=self.headers, params=params)

        # Check if the request was successful
        response.raise_for_status()

        # Return the JSON response
        return response.json()

    def poll_until_complete(
        self,
        enrichment_id: str,
        max_wait_time: int = DEFAULT_MAX_WAIT_TIME,
        poll_interval: int = DEFAULT_POLL_INTERVAL,
        verbose: bool = True,
    ) -> Dict[str, Any]:
        """
        Poll the API until enrichment is complete.
        
        This method repeatedly checks the enrichment status until it's
        finished or an error occurs. This is the "polling" approach to
        handling async APIs (as opposed to using webhooks).
        
        Args:
            enrichment_id: The ID returned from start_bulk_enrichment
            max_wait_time: Maximum seconds to wait before giving up
            poll_interval: Seconds to wait between status checks
            verbose: If True, print progress updates
        
        Returns:
            Dictionary containing the final enrichment results
        
        Raises:
            TimeoutError: If enrichment doesn't complete within max_wait_time
            ValueError: If enrichment fails or is canceled
        """
        start_time = time.time()
        last_status = None

        if verbose:
            print(f"Polling enrichment {enrichment_id}...")

        # Keep checking status until finished or timeout
        while True:
            # Check how long we've been waiting
            elapsed_time = time.time() - start_time
            if elapsed_time > max_wait_time:
                raise TimeoutError(
                    f"Enrichment did not complete within {max_wait_time} seconds"
                )

            # Get current status
            result = self.get_enrichment_result(enrichment_id)
            status = result.get("status")

            # Print status updates if it changed
            if verbose and status != last_status:
                print(f"  Status: {status}")
                last_status = status

            # Check if we're done
            if status == "FINISHED":
                if verbose:
                    print("  ✓ Enrichment completed!")
                return result

            # Check for error states
            if status == "CANCELED":
                raise ValueError("Enrichment was canceled")
            if status == "CREDITS_INSUFFICIENT":
                raise ValueError("Insufficient credits to complete enrichment")
            if status == "RATE_LIMIT":
                # Rate limit might be temporary, wait a bit longer
                if verbose:
                    print("  ⚠ Rate limit hit, waiting longer...")
                time.sleep(poll_interval * 2)
                continue

            # If still in progress, wait before checking again
            # This prevents us from hammering the API with requests
            time.sleep(poll_interval)

