"""
Data Exporter - Export scraped data to CSV with specified columns
"""
import csv
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field, asdict
from rich.console import Console
from rich.table import Table

console = Console()

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent / "output"

# CSV Column headers as specified by user
CSV_COLUMNS = [
    'SKU',
    'MARKETPLACE',
    'UNIQUE_F',
    'BRAND',
    '!subasin',
    '!mainasin',
    'PRODUCT',
    '!day',
    '!month',
    '!year',
    'REVIEW_ERATING',
    'REVIEW',
    'DATE_SCRLANGUAG',
    'GTIN',
    'ITEM_MOI',
    'PRODUCT_COUNTRY',
    'REVIEW_THELPFUL',
    '!VERIFIED',
    'STYLE',
    'REVIEW_FE',
    'SELLER_OR',
    'REVIEW_LINK'
]


@dataclass
class ReviewData:
    """Data structure for a single review"""
    # Product info
    sku: str = ""  # SKU
    marketplace: str = ""  # MARKETPLACE (IT, DE, ES, FR, UK, US, IN, CA)
    unique_f: str = ""  # UNIQUE_F - unique identifier
    brand: str = ""  # BRAND
    subasin: str = ""  # !subasin
    mainasin: str = ""  # !mainasin (the ASIN we searched)
    product: str = ""  # PRODUCT - product title

    # Review date
    day: str = ""  # !day
    month: str = ""  # !month
    year: str = ""  # !year

    # Review info
    review_rating: str = ""  # REVIEW_ERATING (1-5 stars)
    review: str = ""  # REVIEW - the review text
    date_scr_lang: str = ""  # DATE_SCRLANGUAG - date scraped + language
    gtin: str = ""  # GTIN
    item_moi: str = ""  # ITEM_MOI
    product_country: str = ""  # PRODUCT_COUNTRY
    review_helpful: str = ""  # REVIEW_THELPFUL - helpful votes
    verified: str = ""  # !VERIFIED - verified purchase
    style: str = ""  # STYLE - variant/style info
    review_fe: str = ""  # REVIEW_FE - review feature/title
    seller_or: str = ""  # SELLER_OR - seller info
    review_link: str = ""  # REVIEW_LINK - link to review

    def to_csv_row(self) -> Dict[str, str]:
        """Convert to CSV row dictionary"""
        return {
            'SKU': self.sku,
            'MARKETPLACE': self.marketplace,
            'UNIQUE_F': self.unique_f,
            'BRAND': self.brand,
            '!subasin': self.subasin,
            '!mainasin': self.mainasin,
            'PRODUCT': self.product,
            '!day': self.day,
            '!month': self.month,
            '!year': self.year,
            'REVIEW_ERATING': self.review_rating,
            'REVIEW': self.review,
            'DATE_SCRLANGUAG': self.date_scr_lang,
            'GTIN': self.gtin,
            'ITEM_MOI': self.item_moi,
            'PRODUCT_COUNTRY': self.product_country,
            'REVIEW_THELPFUL': self.review_helpful,
            '!VERIFIED': self.verified,
            'STYLE': self.style,
            'REVIEW_FE': self.review_fe,
            'SELLER_OR': self.seller_or,
            'REVIEW_LINK': self.review_link,
        }


class DataExporter:
    """Handles exporting scraped data to CSV files"""

    def __init__(self, output_filename: str = None):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"amazon_reviews_{timestamp}.csv"

        self.output_file = OUTPUT_DIR / output_filename
        self.reviews: List[ReviewData] = []
        self.total_written = 0
        self._initialized = False

    def _initialize_file(self):
        """Initialize CSV file with headers"""
        if not self._initialized:
            with open(self.output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
                writer.writeheader()
            self._initialized = True
            console.print(f"[green]✓ Created output file: {self.output_file}[/green]")

    def add_review(self, review: ReviewData):
        """Add a review to the buffer"""
        self.reviews.append(review)

    def add_reviews(self, reviews: List[ReviewData]):
        """Add multiple reviews to the buffer"""
        self.reviews.extend(reviews)

    def flush(self, force: bool = False):
        """
        Write buffered reviews to file

        Args:
            force: Force write even if buffer is small
        """
        if not self.reviews:
            return

        # Only write if buffer is large enough or forced
        if len(self.reviews) < 50 and not force:
            return

        self._initialize_file()

        with open(self.output_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            for review in self.reviews:
                writer.writerow(review.to_csv_row())

        self.total_written += len(self.reviews)
        console.print(f"[dim]💾 Saved {len(self.reviews)} reviews (total: {self.total_written})[/dim]")
        self.reviews = []

    def finalize(self):
        """Finalize export - flush all remaining data"""
        self.flush(force=True)
        console.print(f"\n[green]✓ Export complete: {self.total_written} reviews[/green]")
        console.print(f"[green]  File: {self.output_file}[/green]")

    def get_stats(self) -> Dict:
        """Get export statistics"""
        return {
            'total_written': self.total_written,
            'buffered': len(self.reviews),
            'output_file': str(self.output_file),
        }


class ProgressSaver:
    """Save and restore scraping progress"""

    PROGRESS_FILE = OUTPUT_DIR / "scraping_progress.json"

    def __init__(self):
        self.progress_data = {
            'asins_completed': {},  # ASIN -> {marketplace: page}
            'last_asin': None,
            'last_marketplace': None,
            'last_page': 0,
            'output_file': None,
        }
        self._load()

    def _load(self):
        """Load progress from file"""
        if self.PROGRESS_FILE.exists():
            try:
                with open(self.PROGRESS_FILE, 'r') as f:
                    self.progress_data = json.load(f)
            except Exception:
                pass

    def save(self):
        """Save progress to file"""
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(self.PROGRESS_FILE, 'w') as f:
            json.dump(self.progress_data, f, indent=2)

    def update_progress(self, asin: str, marketplace: str, page: int, output_file: str = None):
        """Update progress for an ASIN/marketplace"""
        if asin not in self.progress_data['asins_completed']:
            self.progress_data['asins_completed'][asin] = {}

        self.progress_data['asins_completed'][asin][marketplace] = page
        self.progress_data['last_asin'] = asin
        self.progress_data['last_marketplace'] = marketplace
        self.progress_data['last_page'] = page

        if output_file:
            self.progress_data['output_file'] = output_file

        self.save()

    def mark_complete(self, asin: str, marketplace: str):
        """Mark an ASIN/marketplace as complete"""
        if asin not in self.progress_data['asins_completed']:
            self.progress_data['asins_completed'][asin] = {}
        self.progress_data['asins_completed'][asin][marketplace] = -1  # -1 means complete
        self.save()

    def get_start_page(self, asin: str, marketplace: str) -> int:
        """Get the page to start from for an ASIN/marketplace"""
        if asin in self.progress_data['asins_completed']:
            page = self.progress_data['asins_completed'][asin].get(marketplace, 1)
            if page == -1:
                return -1  # Already complete
            return page
        return 1

    def is_complete(self, asin: str, marketplace: str) -> bool:
        """Check if an ASIN/marketplace is already complete"""
        if asin in self.progress_data['asins_completed']:
            return self.progress_data['asins_completed'][asin].get(marketplace) == -1
        return False

    def clear(self):
        """Clear all progress"""
        self.progress_data = {
            'asins_completed': {},
            'last_asin': None,
            'last_marketplace': None,
            'last_page': 0,
            'output_file': None,
        }
        if self.PROGRESS_FILE.exists():
            self.PROGRESS_FILE.unlink()
