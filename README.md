# Amazon Review Scraper

A robust, multi-region Amazon review scraping tool with anti-detection features, proxy support, and a user-friendly CLI interface.

## Features

- **Multi-Region Support**: Scrape reviews from 8 Amazon marketplaces:
  - IT (Italy), DE (Germany), ES (Spain), FR (France)
  - UK (United Kingdom), US (United States), IN (India), CA (Canada)

- **Anti-Detection Measures**:
  - Random delays between requests (mimics human behavior)
  - User-agent rotation
  - Proxy rotation via Bright Data
  - Session management with sticky IPs
  - Automatic detection of blocks and captchas

- **Smart Detection Handling**:
  - Automatically detects captchas and pauses for manual resolution
  - Detects rate limiting and adjusts speed
  - Alerts user when credentials need changing

- **Progress Management**:
  - Saves progress automatically
  - Resume interrupted scraping sessions
  - Per-ASIN, per-marketplace tracking

- **Data Export**:
  - CSV output with comprehensive columns
  - Periodic auto-save to prevent data loss

## Installation

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd claude_scrapping_amazon
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Install Playwright browsers (optional, for captcha handling):
```bash
playwright install chromium
```

## Quick Start

### Interactive Mode (Recommended)
```bash
python main.py
```

This opens a user-friendly menu where you can:
- Configure Bright Data proxy credentials
- Load ASINs from a file
- Select which marketplaces to scrape
- Monitor progress in real-time

### Command Line Mode
```bash
# Quick scrape with defaults
python main.py --quick -f data/asins.txt

# Scrape specific marketplaces only
python main.py --quick -f data/asins.txt -m IT DE FR

# Scrape without proxy
python main.py --quick -f data/asins.txt --no-proxy
```

## Configuration

### ASIN File Format
Create a text file with one ASIN per line:
```
# Comments start with #
B08N5WRWNW
B09V3KXJPB
B07XJ8C8F5
```

### Bright Data Proxy Setup

1. Sign up at [Bright Data](https://brightdata.com)
2. Create a "Residential Proxy" zone
3. Note your credentials:
   - Customer ID (username)
   - Zone Password
4. Enter credentials in the app's configuration menu

### Scraper Settings

Configurable via the CLI menu:
- **Delay between requests**: 3-8 seconds (default)
- **Max retries**: 3 (default)
- **Max pages per ASIN**: 100 (default, 0 = unlimited)
- **Proxy rotation**: Every 5 requests (default)

## Output Format

Reviews are exported to CSV with these columns:

| Column | Description |
|--------|-------------|
| SKU | Product SKU |
| MARKETPLACE | Amazon region (IT, DE, ES, etc.) |
| UNIQUE_F | Unique review identifier |
| BRAND | Product brand |
| !subasin | Sub-ASIN (variant) |
| !mainasin | Main ASIN searched |
| PRODUCT | Product title |
| !day | Review day |
| !month | Review month |
| !year | Review year |
| REVIEW_ERATING | Star rating (1-5) |
| REVIEW | Review text |
| DATE_SCRLANGUAG | Scrape date and language |
| GTIN | Global Trade Item Number |
| ITEM_MOI | Item identifier |
| PRODUCT_COUNTRY | Product country |
| REVIEW_THELPFUL | Helpful vote count |
| !VERIFIED | Verified purchase (Yes/No) |
| STYLE | Product variant/style |
| REVIEW_FE | Review title |
| SELLER_OR | Reviewer name |
| REVIEW_LINK | Link to review |

## Handling Blocks and Captchas

### When Blocked
The scraper automatically:
1. Detects the block
2. Rotates to a new proxy session
3. Waits before retrying
4. Alerts you if blocks persist

### When Captcha Appears
The scraper:
1. Pauses immediately
2. Shows an alert with instructions
3. Waits for you to press Enter after resolving
4. Continues from where it left off

### Recommendations
- Use Bright Data residential proxies for best results
- Start with a small batch to test settings
- If heavily blocked, increase delays in settings
- Consider scraping during off-peak hours

## Project Structure

```
amazon-review-scraper/
├── main.py              # Entry point
├── requirements.txt     # Dependencies
├── README.md           # This file
├── .gitignore          # Git ignore rules
├── src/
│   ├── __init__.py
│   ├── cli.py           # CLI interface
│   ├── config_manager.py # Configuration handling
│   ├── proxy_manager.py  # Bright Data proxy management
│   ├── asin_loader.py    # ASIN file loading
│   ├── scraper.py        # Core scraping logic
│   ├── detection_handler.py # Block/captcha detection
│   └── data_exporter.py  # CSV export
├── config/              # Configuration files (gitignored)
├── data/                # ASIN files
│   └── asins.txt        # Sample ASIN file
├── output/              # CSV output files
└── logs/                # Log files
```

## Troubleshooting

### "No reviews found"
- The product may not have reviews on that marketplace
- The ASIN may be invalid or not available in that region

### "Captcha detected frequently"
- Your IP may be flagged - use Bright Data proxies
- Increase delays between requests
- Try at different times of day

### "Connection timeout"
- Check your internet connection
- Bright Data service may be temporarily slow
- Try again with a longer timeout

### "Access blocked (403)"
- Proxy is flagged - rotate to new session
- Wait before retrying
- Check Bright Data credentials

## Legal Disclaimer

This tool is provided for educational and research purposes. Users are responsible for:
- Complying with Amazon's Terms of Service
- Using data responsibly and ethically
- Following applicable data protection laws (GDPR, etc.)
- Not using the tool for commercial purposes without proper authorization

## License

MIT License - See LICENSE file for details.

## Support

For issues and feature requests, please open an issue on GitHub.
