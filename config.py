"""
Configuration module for FullEnrich API integration.

This module handles environment variable loading and API configuration.
It provides a centralized place to manage API endpoints and settings.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
# This allows us to store sensitive information like API keys securely
load_dotenv()

# FullEnrich API Configuration
# Base URL for all API requests
FULLENRICH_API_BASE_URL = "https://app.fullenrich.com/api/v1"

# API Endpoints
# These endpoints are used to interact with the FullEnrich service
ENRICHMENT_BULK_ENDPOINT = f"{FULLENRICH_API_BASE_URL}/contact/enrich/bulk"
ENRICHMENT_RESULT_ENDPOINT = f"{FULLENRICH_API_BASE_URL}/contact/enrich/bulk"

# Get API key from environment variable
# The API key should be stored in a .env file (see .env.example)
# Never commit your actual API key to version control!
FULLENRICH_API_KEY = os.getenv("FULLENRICH_API_KEY")

# Validation: Check if API key is configured
if not FULLENRICH_API_KEY or FULLENRICH_API_KEY == "your_api_key_here":
    raise ValueError(
        "FULLENRICH_API_KEY is not set or is using the placeholder value.\n"
        "Please:\n"
        "1. Copy .env.example to .env\n"
        "2. Add your FullEnrich API key to the .env file\n"
        "3. Get your API key from: https://app.fullenrich.com/app/api"
    )

# Polling Configuration
# These settings control how we check for enrichment completion
DEFAULT_POLL_INTERVAL = 5  # seconds between status checks
DEFAULT_MAX_WAIT_TIME = 300  # maximum seconds to wait for completion (5 minutes)

# Enrichment Field Options
# These are the fields we can request from FullEnrich
# Work email costs 1 credit, personal email costs 3 credits, phone costs 10 credits
DEFAULT_ENRICH_FIELDS = [
    "contact.emails",  # Work email addresses (only DELIVERABLE/HIGH_PROBABILITY saved)
    "contact.phones",  # Phone numbers
]

