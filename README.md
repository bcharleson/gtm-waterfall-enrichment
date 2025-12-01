# FullEnrich CSV Enrichment

A production-ready Python project for enriching contact data from CSV files using the FullEnrich API. This project provides a complete workflow for processing contact information, making API calls to FullEnrich's asynchronous enrichment service, and merging enriched data back into your dataset.

**Public Repository**: [https://github.com/bcharleson/gtm-waterfall-enrichment](https://github.com/bcharleson/gtm-waterfall-enrichment)

## What is FullEnrich?

FullEnrich is an API service that helps you find email addresses and phone numbers for B2B contacts. It aggregates data from over 20 providers to achieve high enrichment rates while maintaining GDPR and CCPA compliance. FullEnrich does not maintain a database of contacts, ensuring privacy compliance.

## Project Overview

This project provides:
- Reading and processing CSV files with contact information using **Polars** (a fast, modern alternative to pandas)
- Making API calls to FullEnrich's asynchronous enrichment service
- Polling for async results (an alternative to webhooks)
- Merging enriched data back into the original dataset
- Saving results to a new CSV file

## Prerequisites

Before you begin, make sure you have:

1. **Python 3.8 or higher** installed on your system
   - Check your version: `python3 --version`
   - Download from [python.org](https://www.python.org/downloads/) if needed

2. **A FullEnrich account** with an API key
   - Sign up at [FullEnrich](https://app.fullenrich.com)
   - Get your API key from the [API Dashboard](https://app.fullenrich.com/app/api)
   - FullEnrich offers free credits to try the service

3. **Basic familiarity with the command line** (optional but helpful)

## Setup Instructions

### 1. Clone or Download This Project

If you're using git:
```bash
git clone https://github.com/bcharleson/gtm-waterfall-enrichment.git
cd gtm-waterfall-enrichment
```

Or simply download and extract the project files to a folder.

### 2. Create a Virtual Environment

**Virtual environments are essential** - they keep your project dependencies isolated from other Python projects on your system. This prevents conflicts and keeps your system Python clean.

**On macOS/Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**On Windows:**
```bash
python -m venv .venv
.venv\Scripts\activate
```

You should see `(.venv)` in your terminal prompt, indicating the virtual environment is active. **Always activate your virtual environment before working on this project.**

### 3. Install Dependencies

With your virtual environment activated, install the required Python packages:

```bash
pip install -r requirements.txt
```

This will install:
- `polars` - For fast, efficient CSV file processing (faster than pandas)
- `requests` - For making HTTP API calls
- `python-dotenv` - For managing environment variables

### 4. Configure Your API Key

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Open the `.env` file in a text editor and replace `your_api_key_here` with your actual FullEnrich API key:
   ```
   FULLENRICH_API_KEY=your_actual_api_key_here
   ```

3. **Important**: Never commit your `.env` file to version control. It's already included in `.gitignore`.

## Usage

### Basic Usage

Once everything is set up, you can enrich a CSV file with a simple command:

```bash
python main.py examples/sample_contacts.csv
```

This will:
1. Load the CSV file
2. Detect the format automatically
3. Send contacts to FullEnrich for enrichment
4. Wait for results (polling the API)
5. Merge enriched data back
6. Save the results to `output/enriched_contacts_[timestamp].csv`

### Custom Enrichment Name

You can specify a custom name for your enrichment job (visible in your FullEnrich dashboard):

```bash
python main.py examples/sample_contacts.csv --enrichment-name "My Sales Team Enrichment"
```

### Using Your Own CSV File

To use your own CSV file, make sure it has one of these formats:

**Format 1: Name + Company**
```csv
firstname,lastname,company_name,domain
John,Doe,Acme Corp,acme.com
Jane,Smith,Tech Inc,tech.io
```

**Format 2: LinkedIn URLs**
```csv
linkedin_url
https://www.linkedin.com/in/john-doe
https://www.linkedin.com/in/jane-smith
```

**Format 3: Mixed (Name + Company + LinkedIn)**
```csv
firstname,lastname,company_name,domain,linkedin_url
John,Doe,Acme Corp,acme.com,https://www.linkedin.com/in/john-doe
Jane,Smith,Tech Inc,tech.io,
```

The script will automatically detect which format you're using. Column names are case-insensitive and support common variations (e.g., `firstname`, `first_name`, `first`).

## CSV Format Requirements

FullEnrich requires one of these combinations:

1. **Name + Company**: `firstname` + `lastname` + (`company_name` OR `domain`)
2. **LinkedIn URL**: `linkedin_url` (provides best results)

**Optional but recommended:**
- `linkedin_url` - Can improve enrichment rates by 5-20% for emails and 10-60% for phones

**Supported column name variations:**
- First name: `firstname`, `first_name`, `first`, `fname`
- Last name: `lastname`, `last_name`, `last`, `lname`, `surname`
- Company: `company_name`, `company`, `companyname`, `org`, `organization`
- Domain: `domain`, `company_domain`, `website`, `website_domain`
- LinkedIn: `linkedin_url`, `linkedin`, `linkedin_profile`, `linked_in_url`

## How It Works

### The Asynchronous API Pattern

FullEnrich uses an **asynchronous API**, which means:

1. You submit contacts for enrichment → Get an `enrichment_id`
2. FullEnrich processes them in the background
3. You check the status periodically (polling) or receive a webhook
4. When complete, you retrieve the results

This project uses **polling** (checking status every few seconds) because it's simpler to implement and doesn't require setting up a webhook server.

### The Enrichment Process

1. **Load CSV**: Read contact data from your file using Polars (fast CSV reading)
2. **Detect Format**: Automatically identify which columns contain what data
3. **Prepare Data**: Transform CSV rows into FullEnrich API format
4. **Start Enrichment**: Send contacts to FullEnrich (returns immediately with an ID)
5. **Poll for Results**: Check status every 5 seconds until complete
6. **Merge Results**: Combine enriched data with original CSV
7. **Save Output**: Write enriched CSV to `output/` directory

## Why Polars?

This project uses **Polars** instead of pandas because:
- **Faster**: Polars is written in Rust and provides significantly better performance
- **More memory efficient**: Better handling of large datasets
- **Modern API**: Clean, intuitive syntax
- **Better for production**: Ideal for data processing pipelines

## Output Format

The enriched CSV includes all original columns plus:

- `enriched_email` - The most probable work email address
- `enriched_phone` - The most probable phone number
- `enrichment_status` - Status of the enrichment
- `enrichment_credits_used` - Number of credits consumed

## Credits and Pricing

FullEnrich uses a credit system:
- **Work email**: 1 credit per contact
- **Personal email**: 3 credits per contact
- **Phone number**: 10 credits per contact

By default, this script enriches for work emails and phone numbers (11 credits per contact if both are found).

Check your credit balance in the [FullEnrich Dashboard](https://app.fullenrich.com/app/api).

## Privacy and Security

- **Never commit your `.env` file** - It contains your API key
- **Use example data for testing** - The example CSV uses sample data
- **Handle real contact data responsibly** - Ensure you have permission to enrich contacts
- **FullEnrich is GDPR/CCPA compliant** - They don't maintain a database of contacts

## Troubleshooting

### "FULLENRICH_API_KEY is not set"
- Make sure you've created a `.env` file (copy from `.env.example`)
- Verify your API key is correct in the `.env` file
- Ensure `python-dotenv` is installed
- Make sure your virtual environment is activated

### "Could not detect required CSV format"
- Check that your CSV has the required columns (see CSV Format Requirements)
- Column names are case-insensitive, but must match common variations
- Try renaming columns to match the examples

### "Insufficient credits"
- Check your credit balance in the FullEnrich dashboard
- Purchase more credits if needed
- Reduce the number of contacts or enrichment fields

### Enrichment taking too long
- Large batches can take several minutes
- The script will timeout after 5 minutes by default
- Check the status manually in your FullEnrich dashboard

### Virtual environment issues
- Always activate your virtual environment before running scripts: `source .venv/bin/activate` (macOS/Linux) or `.venv\Scripts\activate` (Windows)
- If you see "command not found" errors, make sure the virtual environment is activated
- The `(.venv)` prefix in your terminal prompt indicates the environment is active

## Project Structure

```
gtm-waterfall-enrichment/
├── README.md                 # This file
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variable template
├── .gitignore                # Git ignore rules
├── main.py                   # Main entry point script
├── fullenrich_client.py      # FullEnrich API client
├── csv_processor.py          # CSV processing functions (using Polars)
├── config.py                 # Configuration management
├── examples/
│   └── sample_contacts.csv   # Example CSV with sample data
├── data/                     # Real contact data (gitignored for privacy)
└── output/                   # Enriched CSV files (gitignored)
```

## Learning Resources

- [FullEnrich API Documentation](https://docs.fullenrich.com/)
- [Polars Documentation](https://docs.pola.rs/) - Fast DataFrame library
- [Python Requests Library](https://requests.readthedocs.io/)
- [Python Virtual Environments Guide](https://docs.python.org/3/tutorial/venv.html)

## License

This project is for educational purposes. Please review FullEnrich's terms of service for API usage.

## Support

For issues with:
- **This project**: Open an issue in the [GitHub repository](https://github.com/bcharleson/gtm-waterfall-enrichment)
- **FullEnrich API**: Contact [FullEnrich Support](https://docs.fullenrich.com/)

---

**Happy Enriching! 🚀**
