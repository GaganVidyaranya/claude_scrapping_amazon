"""
Configuration Manager - Handles all credentials and settings
"""
import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from rich.console import Console
from rich.prompt import Prompt, Confirm

console = Console()

CONFIG_DIR = Path(__file__).parent.parent / "config"
CONFIG_FILE = CONFIG_DIR / "settings.json"


@dataclass
class BrightDataConfig:
    """Bright Data proxy configuration"""
    username: str = ""
    password: str = ""
    host: str = "brd.superproxy.io"
    port: int = 33335  # Default Bright Data residential proxy port
    country_codes: list = None

    def __post_init__(self):
        if self.country_codes is None:
            self.country_codes = ["it", "de", "es", "fr", "gb", "us", "in", "ca"]

    @property
    def is_configured(self) -> bool:
        return bool(self.username and self.password)

    def get_proxy_url(self, country: str = None) -> str:
        """Get proxy URL with optional country targeting"""
        if not self.is_configured:
            return None

        username = self.username
        if country:
            # Append country targeting to username
            username = f"{username}-country-{country}"

        return f"http://{username}:{self.password}@{self.host}:{self.port}"


@dataclass
class AmazonAccountConfig:
    """Optional Amazon account configuration"""
    email: str = ""
    password: str = ""

    @property
    def is_configured(self) -> bool:
        return bool(self.email and self.password)


@dataclass
class ScraperSettings:
    """Scraper behavior settings"""
    min_delay: float = 3.0  # Minimum delay between requests (seconds)
    max_delay: float = 8.0  # Maximum delay between requests (seconds)
    page_load_timeout: int = 30  # Page load timeout (seconds)
    max_retries: int = 3  # Max retries per request
    reviews_per_page: int = 10  # Amazon shows 10 reviews per page
    max_pages_per_asin: int = 100  # Maximum pages to scrape per ASIN
    rotate_proxy_every: int = 5  # Rotate proxy every N requests
    save_progress_every: int = 50  # Save progress every N reviews


class ConfigManager:
    """Manages all application configuration"""

    def __init__(self):
        self.bright_data = BrightDataConfig()
        self.amazon_account = AmazonAccountConfig()
        self.scraper_settings = ScraperSettings()
        self._load_config()

    def _load_config(self):
        """Load configuration from file if exists"""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, 'r') as f:
                    data = json.load(f)

                if 'bright_data' in data:
                    self.bright_data = BrightDataConfig(**data['bright_data'])
                if 'amazon_account' in data:
                    self.amazon_account = AmazonAccountConfig(**data['amazon_account'])
                if 'scraper_settings' in data:
                    self.scraper_settings = ScraperSettings(**data['scraper_settings'])

            except Exception as e:
                console.print(f"[yellow]Warning: Could not load config: {e}[/yellow]")

    def save_config(self):
        """Save configuration to file"""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)

        data = {
            'bright_data': asdict(self.bright_data),
            'amazon_account': asdict(self.amazon_account),
            'scraper_settings': asdict(self.scraper_settings)
        }

        with open(CONFIG_FILE, 'w') as f:
            json.dump(data, f, indent=2)

        console.print("[green]Configuration saved successfully![/green]")

    def configure_bright_data(self):
        """Interactive Bright Data configuration"""
        console.print("\n[bold cyan]═══ Bright Data Proxy Configuration ═══[/bold cyan]\n")

        console.print("[dim]Enter your Bright Data credentials from the proxy zone page.[/dim]")
        console.print("[dim]Example format from your dashboard:[/dim]")
        console.print("[dim]  Username: brd-customer-hl_XXXXXXXX-zone-residential_proxy1[/dim]")
        console.print("[dim]  Password: your_zone_password[/dim]\n")

        self.bright_data.username = Prompt.ask(
            "Username (full string starting with brd-customer-...)",
            default=self.bright_data.username or ""
        )

        self.bright_data.password = Prompt.ask(
            "Password (Zone Password)",
            password=True
        )

        self.bright_data.host = Prompt.ask(
            "Host",
            default=self.bright_data.host
        )

        port_str = Prompt.ask(
            "Port",
            default=str(self.bright_data.port)
        )
        self.bright_data.port = int(port_str)

        # Test the proxy
        console.print("\n[cyan]Testing proxy connection...[/cyan]")
        self.save_config()

    def configure_amazon_account(self):
        """Interactive Amazon account configuration"""
        console.print("\n[bold cyan]═══ Amazon Account Configuration (Optional) ═══[/bold cyan]\n")

        console.print("[dim]An Amazon account may be needed if scraping without login fails.[/dim]")
        console.print("[yellow]Warning: Use a secondary account, not your main Amazon account![/yellow]\n")

        if Confirm.ask("Do you want to configure an Amazon account?"):
            self.amazon_account.email = Prompt.ask("Amazon Email")
            self.amazon_account.password = Prompt.ask("Amazon Password", password=True)
            self.save_config()
        else:
            console.print("[dim]Skipping Amazon account configuration.[/dim]")

    def configure_scraper_settings(self):
        """Interactive scraper settings configuration"""
        console.print("\n[bold cyan]═══ Scraper Settings ═══[/bold cyan]\n")

        self.scraper_settings.min_delay = float(Prompt.ask(
            "Minimum delay between requests (seconds)",
            default=str(self.scraper_settings.min_delay)
        ))

        self.scraper_settings.max_delay = float(Prompt.ask(
            "Maximum delay between requests (seconds)",
            default=str(self.scraper_settings.max_delay)
        ))

        self.scraper_settings.max_retries = int(Prompt.ask(
            "Maximum retries per request",
            default=str(self.scraper_settings.max_retries)
        ))

        self.scraper_settings.max_pages_per_asin = int(Prompt.ask(
            "Maximum pages to scrape per ASIN (0 = unlimited)",
            default=str(self.scraper_settings.max_pages_per_asin)
        ))

        self.save_config()

    def show_current_config(self):
        """Display current configuration"""
        console.print("\n[bold cyan]═══ Current Configuration ═══[/bold cyan]\n")

        # Bright Data
        console.print("[bold]Bright Data Proxy:[/bold]")
        if self.bright_data.is_configured:
            console.print(f"  ✓ Username: {self.bright_data.username}")
            console.print(f"  ✓ Host: {self.bright_data.host}:{self.bright_data.port}")
            console.print("  ✓ Password: ********")
        else:
            console.print("  ✗ [red]Not configured[/red]")

        # Amazon Account
        console.print("\n[bold]Amazon Account:[/bold]")
        if self.amazon_account.is_configured:
            console.print(f"  ✓ Email: {self.amazon_account.email}")
            console.print("  ✓ Password: ********")
        else:
            console.print("  ○ [dim]Not configured (optional)[/dim]")

        # Scraper Settings
        console.print("\n[bold]Scraper Settings:[/bold]")
        console.print(f"  • Delay: {self.scraper_settings.min_delay}-{self.scraper_settings.max_delay}s")
        console.print(f"  • Max retries: {self.scraper_settings.max_retries}")
        console.print(f"  • Max pages/ASIN: {self.scraper_settings.max_pages_per_asin}")
        console.print(f"  • Proxy rotation: every {self.scraper_settings.rotate_proxy_every} requests")


# Global config instance
config = ConfigManager()
