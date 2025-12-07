"""
Proxy Manager - Handles Bright Data proxy rotation and management
"""
import random
from typing import Optional, Dict, List
from dataclasses import dataclass
from rich.console import Console

console = Console()

# Amazon marketplace to country code mapping
MARKETPLACE_COUNTRY_MAP = {
    'amazon.it': 'it',
    'amazon.de': 'de',
    'amazon.es': 'es',
    'amazon.fr': 'fr',
    'amazon.co.uk': 'gb',
    'amazon.com': 'us',
    'amazon.in': 'in',
    'amazon.ca': 'ca',
}

# Marketplace domains
MARKETPLACES = {
    'IT': 'www.amazon.it',
    'DE': 'www.amazon.de',
    'ES': 'www.amazon.es',
    'FR': 'www.amazon.fr',
    'UK': 'www.amazon.co.uk',
    'US': 'www.amazon.com',
    'IN': 'www.amazon.in',
    'CA': 'www.amazon.ca',
}


@dataclass
class ProxyStats:
    """Track proxy usage statistics"""
    requests_made: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    blocked_count: int = 0


class ProxyManager:
    """Manages Bright Data proxy rotation"""

    def __init__(self, bright_data_config):
        self.config = bright_data_config
        self.stats = ProxyStats()
        self.request_count = 0
        self.current_session_id = None
        self._generate_session_id()

    def _generate_session_id(self):
        """Generate a new session ID for sticky sessions"""
        self.current_session_id = f"session_{random.randint(100000, 999999)}"
        self.request_count = 0

    def get_proxy(self, marketplace: str = None, force_rotate: bool = False) -> Optional[Dict]:
        """
        Get proxy configuration for requests

        Args:
            marketplace: Target marketplace (IT, DE, ES, FR, UK, US, IN, CA)
            force_rotate: Force rotation to a new session

        Returns:
            Dict with proxy configuration or None if not configured
        """
        if not self.config.is_configured:
            return None

        # Check if we need to rotate
        rotate_every = 5  # Default rotation interval
        if force_rotate or (self.request_count >= rotate_every):
            self._generate_session_id()
            console.print(f"[dim]🔄 Rotated proxy session: {self.current_session_id}[/dim]")

        self.request_count += 1
        self.stats.requests_made += 1

        # Get country code for targeting
        country = None
        if marketplace:
            domain = MARKETPLACES.get(marketplace.upper())
            if domain:
                domain_key = domain.replace('www.', '')
                country = MARKETPLACE_COUNTRY_MAP.get(domain_key)

        # Build proxy URL with session for sticky IP
        username = self.config.username
        if country:
            username = f"{username}-country-{country}"
        username = f"{username}-session-{self.current_session_id}"

        proxy_url = f"http://{username}:{self.config.password}@{self.config.host}:{self.config.port}"

        return {
            'http': proxy_url,
            'https': proxy_url,
        }

    def mark_success(self):
        """Mark the last request as successful"""
        self.stats.successful_requests += 1

    def mark_failure(self):
        """Mark the last request as failed"""
        self.stats.failed_requests += 1

    def mark_blocked(self):
        """Mark that we got blocked - force rotation"""
        self.stats.blocked_count += 1
        self._generate_session_id()
        console.print("[yellow]⚠️  Blocked detected - rotating proxy[/yellow]")

    def get_stats(self) -> Dict:
        """Get proxy usage statistics"""
        success_rate = 0
        if self.stats.requests_made > 0:
            success_rate = (self.stats.successful_requests / self.stats.requests_made) * 100

        return {
            'total_requests': self.stats.requests_made,
            'successful': self.stats.successful_requests,
            'failed': self.stats.failed_requests,
            'blocked': self.stats.blocked_count,
            'success_rate': f"{success_rate:.1f}%",
            'current_session': self.current_session_id,
        }

    def test_proxy(self) -> bool:
        """Test if proxy is working"""
        import requests
        import urllib3

        # Suppress SSL warnings for proxy test
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        if not self.config.is_configured:
            console.print("[yellow]Proxy not configured - testing without proxy[/yellow]")
            return True

        try:
            proxy = self.get_proxy()
            console.print(f"[dim]Testing proxy: {self.config.host}:{self.config.port}[/dim]")

            # Use Bright Data's test endpoint
            response = requests.get(
                'https://geo.brdtest.com/welcome.txt?product=resi&method=native',
                proxies=proxy,
                timeout=30,
                verify=False  # Bright Data uses self-signed certs
            )

            if response.status_code == 200:
                console.print(f"[green]✓ Proxy working![/green]")
                console.print(f"[dim]  Response: {response.text[:100]}[/dim]")
                return True
            else:
                console.print(f"[red]✗ Proxy test failed: Status {response.status_code}[/red]")
                return False

        except requests.exceptions.ProxyError as e:
            console.print(f"[red]✗ Proxy connection failed - check credentials[/red]")
            console.print(f"[dim]  Error: {e}[/dim]")
            return False
        except Exception as e:
            console.print(f"[red]✗ Proxy test failed: {e}[/red]")
            return False


def get_marketplace_url(marketplace: str, asin: str, page: int = 1) -> str:
    """
    Generate Amazon review URL for a specific marketplace and ASIN

    Args:
        marketplace: Marketplace code (IT, DE, ES, FR, UK, US, IN, CA)
        asin: Product ASIN
        page: Page number

    Returns:
        Full URL to the reviews page
    """
    domain = MARKETPLACES.get(marketplace.upper(), 'www.amazon.com')
    return f"https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_srt?sortBy=recent&pageNumber={page}"


def get_product_url(marketplace: str, asin: str) -> str:
    """Generate Amazon product URL"""
    domain = MARKETPLACES.get(marketplace.upper(), 'www.amazon.com')
    return f"https://{domain}/dp/{asin}"
