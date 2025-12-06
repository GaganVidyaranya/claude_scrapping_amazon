"""
Amazon Review Scraper - Core scraping engine with anti-detection
"""
import re
import time
import random
import hashlib
import urllib3
from typing import List, Dict, Optional, Tuple, Generator
from datetime import datetime
from dataclasses import dataclass
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from fake_useragent import UserAgent
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.panel import Panel

# Suppress SSL warnings when using Bright Data proxy
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from .proxy_manager import ProxyManager, get_marketplace_url, get_product_url, MARKETPLACES
from .detection_handler import DetectionHandler, DetectionType
from .data_exporter import ReviewData, DataExporter, ProgressSaver

console = Console()


# Month name mappings for different languages
MONTH_MAPPINGS = {
    # English
    'january': '01', 'february': '02', 'march': '03', 'april': '04',
    'may': '05', 'june': '06', 'july': '07', 'august': '08',
    'september': '09', 'october': '10', 'november': '11', 'december': '12',
    'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
    'jun': '06', 'jul': '07', 'aug': '08', 'sep': '09',
    'oct': '10', 'nov': '11', 'dec': '12',
    # Italian
    'gennaio': '01', 'febbraio': '02', 'marzo': '03', 'aprile': '04',
    'maggio': '05', 'giugno': '06', 'luglio': '07', 'agosto': '08',
    'settembre': '09', 'ottobre': '10', 'novembre': '11', 'dicembre': '12',
    # German
    'januar': '01', 'februar': '02', 'mär': '03', 'märz': '03',
    'mai': '05', 'juni': '06', 'juli': '07',
    'okt': '10', 'dez': '12',
    # French
    'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03', 'avril': '04',
    'juin': '06', 'juillet': '07', 'août': '08', 'aout': '08',
    'septembre': '09', 'octobre': '10', 'décembre': '12', 'decembre': '12',
    # Spanish
    'enero': '01', 'febrero': '02', 'marzo': '03', 'abril': '04',
    'mayo': '05', 'junio': '06', 'julio': '07',
    'septiembre': '09', 'octubre': '10', 'noviembre': '11', 'diciembre': '12',
}


class AmazonReviewScraper:
    """Core scraper with anti-detection measures"""

    def __init__(self, config_manager, use_proxy: bool = True):
        self.config = config_manager
        self.proxy_manager = ProxyManager(config_manager.bright_data) if use_proxy else None
        self.detection_handler = DetectionHandler()
        self.user_agent = UserAgent()

        # Session setup
        self.session = self._create_session()

        # Stats
        self.total_reviews_scraped = 0
        self.requests_made = 0
        self.start_time = None

        # Pause flag
        self.paused = False

    def _create_session(self) -> requests.Session:
        """Create a requests session with retry logic"""
        session = requests.Session()

        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        return session

    def _get_headers(self, marketplace: str) -> Dict[str, str]:
        """Get randomized headers to mimic browser"""
        # Get domain for referer
        domain = MARKETPLACES.get(marketplace.upper(), 'www.amazon.com')

        # Randomize accept-language based on marketplace
        lang_map = {
            'IT': 'it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7',
            'DE': 'de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7',
            'ES': 'es-ES,es;q=0.9,en-US;q=0.8,en;q=0.7',
            'FR': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7',
            'UK': 'en-GB,en;q=0.9,en-US;q=0.8',
            'US': 'en-US,en;q=0.9',
            'IN': 'en-IN,en;q=0.9,hi;q=0.8,en-US;q=0.7',
            'CA': 'en-CA,en;q=0.9,fr-CA;q=0.8,en-US;q=0.7',
        }

        return {
            'User-Agent': self.user_agent.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': lang_map.get(marketplace.upper(), 'en-US,en;q=0.9'),
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0',
            'Referer': f'https://{domain}/',
        }

    def _random_delay(self, min_delay: float = None, max_delay: float = None):
        """Add random delay between requests to mimic human behavior"""
        min_d = min_delay or self.config.scraper_settings.min_delay
        max_d = max_delay or self.config.scraper_settings.max_delay

        # Add some randomness - occasionally longer delays
        if random.random() < 0.1:  # 10% chance of longer delay
            delay = random.uniform(max_d, max_d * 2)
        else:
            delay = random.uniform(min_d, max_d)

        time.sleep(delay)

    def _make_request(self, url: str, marketplace: str) -> Tuple[Optional[str], int]:
        """
        Make HTTP request with proxy and anti-detection

        Returns:
            Tuple of (response_text, status_code)
        """
        self.requests_made += 1

        # Get proxy
        proxy = None
        if self.proxy_manager:
            proxy = self.proxy_manager.get_proxy(marketplace)

        headers = self._get_headers(marketplace)

        try:
            response = self.session.get(
                url,
                headers=headers,
                proxies=proxy,
                timeout=self.config.scraper_settings.page_load_timeout,
                allow_redirects=True,
                verify=False  # Bright Data uses self-signed certificates
            )

            if self.proxy_manager:
                if response.status_code == 200:
                    self.proxy_manager.mark_success()
                else:
                    self.proxy_manager.mark_failure()

            return response.text, response.status_code

        except requests.exceptions.Timeout:
            console.print("[yellow]⏳ Request timeout - retrying...[/yellow]")
            if self.proxy_manager:
                self.proxy_manager.mark_failure()
            return None, 408

        except requests.exceptions.RequestException as e:
            console.print(f"[red]❌ Request error: {e}[/red]")
            if self.proxy_manager:
                self.proxy_manager.mark_failure()
            return None, 0

    def _parse_date(self, date_str: str) -> Tuple[str, str, str]:
        """
        Parse date string from various formats and languages

        Returns:
            Tuple of (day, month, year)
        """
        if not date_str:
            return '', '', ''

        date_str = date_str.lower().strip()

        # Try to extract day, month, year
        # Pattern: "Reviewed in Italy on 15 November 2023"
        # Pattern: "Rezensiert in Deutschland am 15. November 2023"

        day, month, year = '', '', ''

        # Extract year (4 digits)
        year_match = re.search(r'\b(20\d{2})\b', date_str)
        if year_match:
            year = year_match.group(1)

        # Extract day (1-2 digits, possibly with ordinal)
        day_match = re.search(r'\b(\d{1,2})(?:st|nd|rd|th|\.|\,)?\b', date_str)
        if day_match:
            day = day_match.group(1).zfill(2)

        # Extract month
        for month_name, month_num in MONTH_MAPPINGS.items():
            if month_name in date_str:
                month = month_num
                break

        return day, month, year

    def _parse_rating(self, rating_text: str) -> str:
        """Extract rating value from text (e.g., '4.0 out of 5 stars' -> '4')"""
        if not rating_text:
            return ''

        match = re.search(r'(\d(?:\.\d)?)', rating_text)
        if match:
            return match.group(1).split('.')[0]  # Return integer part
        return ''

    def _parse_helpful_votes(self, helpful_text: str) -> str:
        """Extract helpful vote count"""
        if not helpful_text:
            return '0'

        # Pattern: "15 people found this helpful"
        match = re.search(r'(\d+)', helpful_text)
        if match:
            return match.group(1)
        return '0'

    def _extract_reviews_from_page(self, html: str, asin: str, marketplace: str) -> List[ReviewData]:
        """
        Parse HTML and extract all reviews from the page

        Args:
            html: Raw HTML content
            asin: Product ASIN
            marketplace: Marketplace code

        Returns:
            List of ReviewData objects
        """
        reviews = []
        soup = BeautifulSoup(html, 'lxml')

        # Get product info from page
        product_title = ""
        brand = ""

        title_elem = soup.select_one('a[data-hook="product-link"]')
        if title_elem:
            product_title = title_elem.get_text(strip=True)

        # Find all review containers
        review_containers = soup.select('div[data-hook="review"]')

        for container in review_containers:
            try:
                review = ReviewData()

                # Basic info
                review.mainasin = asin
                review.marketplace = marketplace
                review.product = product_title
                review.product_country = marketplace

                # Generate unique ID
                review_id = container.get('id', '')
                review.unique_f = review_id or hashlib.md5(
                    f"{asin}{marketplace}{len(reviews)}{time.time()}".encode()
                ).hexdigest()[:12]

                # Rating
                rating_elem = container.select_one('i[data-hook="review-star-rating"], i[data-hook="cmps-review-star-rating"]')
                if rating_elem:
                    rating_text = rating_elem.get_text(strip=True)
                    review.review_rating = self._parse_rating(rating_text)

                # Review title
                title_elem = container.select_one('a[data-hook="review-title"] span:not([class]), span[data-hook="review-title"]')
                if title_elem:
                    review.review_fe = title_elem.get_text(strip=True)

                # Review body
                body_elem = container.select_one('span[data-hook="review-body"]')
                if body_elem:
                    review.review = body_elem.get_text(strip=True)

                # Date
                date_elem = container.select_one('span[data-hook="review-date"]')
                if date_elem:
                    date_text = date_elem.get_text(strip=True)
                    review.day, review.month, review.year = self._parse_date(date_text)
                    review.date_scr_lang = f"{datetime.now().strftime('%Y-%m-%d')}|{marketplace}"

                # Verified purchase
                verified_elem = container.select_one('span[data-hook="avp-badge"]')
                review.verified = "Yes" if verified_elem else "No"

                # Helpful votes
                helpful_elem = container.select_one('span[data-hook="helpful-vote-statement"]')
                if helpful_elem:
                    review.review_helpful = self._parse_helpful_votes(helpful_elem.get_text())
                else:
                    review.review_helpful = "0"

                # Style/variant info
                style_elem = container.select_one('a[data-hook="format-strip"]')
                if style_elem:
                    review.style = style_elem.get_text(strip=True)

                # Review link
                review_link_elem = container.select_one('a[data-hook="review-title"]')
                if review_link_elem and review_link_elem.get('href'):
                    domain = MARKETPLACES.get(marketplace.upper(), 'www.amazon.com')
                    review.review_link = f"https://{domain}{review_link_elem['href']}"

                # Profile name (for seller_or if available)
                profile_elem = container.select_one('span.a-profile-name')
                if profile_elem:
                    review.seller_or = profile_elem.get_text(strip=True)

                # Only add review if it has content
                if review.review or review.review_fe:
                    reviews.append(review)

            except Exception as e:
                console.print(f"[yellow]Warning: Failed to parse review: {e}[/yellow]")
                continue

        return reviews

    def _has_next_page(self, html: str) -> bool:
        """Check if there's a next page of reviews"""
        soup = BeautifulSoup(html, 'lxml')

        # Look for next page link
        next_link = soup.select_one('li.a-last a')
        if next_link and 'a-disabled' not in next_link.get('class', []):
            return True

        # Alternative: check pagination
        pagination = soup.select('ul.a-pagination li')
        for item in pagination:
            if 'a-last' in item.get('class', []):
                return item.select_one('a') is not None

        return False

    def scrape_reviews(
        self,
        asin: str,
        marketplace: str,
        exporter: DataExporter,
        progress_saver: ProgressSaver = None,
        max_pages: int = None
    ) -> int:
        """
        Scrape all reviews for a single ASIN from a marketplace

        Args:
            asin: Product ASIN
            marketplace: Marketplace code (IT, DE, ES, FR, UK, US, IN, CA)
            exporter: DataExporter instance to save results
            progress_saver: ProgressSaver for resuming
            max_pages: Maximum pages to scrape (None for unlimited)

        Returns:
            Number of reviews scraped
        """
        if max_pages is None:
            max_pages = self.config.scraper_settings.max_pages_per_asin
        if max_pages == 0:
            max_pages = float('inf')

        # Check if already complete
        if progress_saver and progress_saver.is_complete(asin, marketplace):
            console.print(f"[dim]⏭️  Skipping {asin} ({marketplace}) - already complete[/dim]")
            return 0

        # Get starting page
        start_page = 1
        if progress_saver:
            start_page = progress_saver.get_start_page(asin, marketplace)
            if start_page > 1:
                console.print(f"[cyan]📖 Resuming {asin} ({marketplace}) from page {start_page}[/cyan]")

        reviews_scraped = 0
        page = start_page
        consecutive_empty = 0

        console.print(f"\n[bold cyan]🔍 Scraping {asin} from Amazon {marketplace}[/bold cyan]")

        while page <= max_pages:
            # Check pause flag
            if self.paused:
                console.print("[yellow]⏸️  Scraping paused - waiting for resume...[/yellow]")
                while self.paused:
                    time.sleep(1)
                console.print("[green]▶️  Resuming scraping...[/green]")

            # Check abort conditions
            should_abort, abort_reason = self.detection_handler.should_abort()
            if should_abort:
                console.print(f"[red]🛑 Aborting: {abort_reason}[/red]")
                return reviews_scraped

            url = get_marketplace_url(marketplace, asin, page)

            # Random delay before request
            if page > start_page:
                self._random_delay()

            console.print(f"[dim]📄 Page {page}...[/dim]", end=" ")

            # Make request
            html, status_code = self._make_request(url, marketplace)

            if html is None:
                console.print(f"[red]Failed (network error)[/red]")
                consecutive_empty += 1
                if consecutive_empty >= 3:
                    break
                continue

            # Check for detection
            detection = self.detection_handler.check_response(html, status_code)

            if detection.detection_type == DetectionType.CAPTCHA:
                self.detection_handler.alert_user(detection)
                self.paused = True
                input("\n[Press Enter when CAPTCHA is resolved...]")
                self.paused = False
                continue  # Retry same page

            elif detection.detection_type in [DetectionType.BLOCKED, DetectionType.RATE_LIMITED]:
                self.detection_handler.alert_user(detection)

                if detection.should_rotate_proxy and self.proxy_manager:
                    self.proxy_manager.mark_blocked()

                if detection.should_retry:
                    time.sleep(detection.retry_delay)
                    continue  # Retry same page
                else:
                    break

            elif detection.detection_type == DetectionType.NO_REVIEWS:
                console.print(f"[yellow]No reviews found[/yellow]")
                break

            elif detection.detection_type == DetectionType.PAGE_NOT_FOUND:
                console.print(f"[yellow]Product not found[/yellow]")
                break

            # Parse reviews
            reviews = self._extract_reviews_from_page(html, asin, marketplace)

            if not reviews:
                consecutive_empty += 1
                console.print(f"[yellow]0 reviews[/yellow]")
                if consecutive_empty >= 3:
                    console.print("[dim]  3 consecutive empty pages - moving on[/dim]")
                    break
            else:
                consecutive_empty = 0
                console.print(f"[green]{len(reviews)} reviews[/green]")

                # Add to exporter
                exporter.add_reviews(reviews)
                reviews_scraped += len(reviews)
                self.total_reviews_scraped += len(reviews)

                # Flush periodically
                if reviews_scraped % self.config.scraper_settings.save_progress_every < len(reviews):
                    exporter.flush()

            # Save progress
            if progress_saver:
                progress_saver.update_progress(asin, marketplace, page, str(exporter.output_file))

            # Check for next page
            if not self._has_next_page(html):
                console.print("[dim]  No more pages[/dim]")
                break

            page += 1

        # Mark as complete
        if progress_saver:
            progress_saver.mark_complete(asin, marketplace)

        console.print(f"[green]✓ Completed {asin} ({marketplace}): {reviews_scraped} reviews[/green]")
        return reviews_scraped

    def scrape_multiple_asins(
        self,
        asins: List[str],
        marketplaces: List[str],
        exporter: DataExporter,
        progress_saver: ProgressSaver = None
    ) -> Dict:
        """
        Scrape reviews for multiple ASINs across multiple marketplaces

        Args:
            asins: List of ASINs to scrape
            marketplaces: List of marketplace codes
            exporter: DataExporter instance
            progress_saver: ProgressSaver for resuming

        Returns:
            Statistics dictionary
        """
        self.start_time = datetime.now()
        stats = {
            'asins_processed': 0,
            'marketplaces_processed': 0,
            'total_reviews': 0,
            'errors': 0,
        }

        total_combinations = len(asins) * len(marketplaces)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task = progress.add_task(
                "[cyan]Scraping reviews...",
                total=total_combinations
            )

            for asin in asins:
                for marketplace in marketplaces:
                    try:
                        reviews = self.scrape_reviews(
                            asin,
                            marketplace,
                            exporter,
                            progress_saver
                        )
                        stats['total_reviews'] += reviews
                        stats['marketplaces_processed'] += 1

                    except Exception as e:
                        console.print(f"[red]Error scraping {asin} ({marketplace}): {e}[/red]")
                        stats['errors'] += 1

                    progress.update(task, advance=1)

                stats['asins_processed'] += 1

        # Finalize export
        exporter.finalize()

        # Calculate duration
        duration = datetime.now() - self.start_time
        stats['duration'] = str(duration).split('.')[0]
        stats['requests_made'] = self.requests_made

        return stats

    def get_stats(self) -> Dict:
        """Get scraper statistics"""
        stats = {
            'total_reviews': self.total_reviews_scraped,
            'requests_made': self.requests_made,
        }

        if self.proxy_manager:
            stats['proxy'] = self.proxy_manager.get_stats()

        stats['detection'] = self.detection_handler.get_stats()

        return stats
