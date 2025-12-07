#!/usr/bin/env python3
"""
Amazon Review Scraper - Main Entry Point

A robust multi-region Amazon review scraping tool with:
- Support for 8 Amazon marketplaces (IT, DE, ES, FR, UK, US, IN, CA)
- Bright Data proxy integration
- Anti-detection measures
- Captcha and block detection
- Progress saving and resuming
- User-friendly CLI interface

Usage:
    python main.py              # Interactive CLI mode
    python main.py --help       # Show help
    python main.py --quick      # Quick scrape with default settings
"""

import sys
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.cli import run_cli, display_banner
from src.config_manager import ConfigManager
from src.asin_loader import ASINLoader
from src.scraper import AmazonReviewScraper
from src.data_exporter import DataExporter, ProgressSaver
from rich.console import Console

console = Console()


def quick_scrape(asin_file: str, marketplaces: list = None, use_proxy: bool = True):
    """
    Quick scrape mode - no interactive prompts

    Args:
        asin_file: Path to ASIN file
        marketplaces: List of marketplace codes (default: all)
        use_proxy: Whether to use proxy
    """
    display_banner()

    if marketplaces is None:
        marketplaces = ['IT', 'DE', 'ES', 'FR', 'UK', 'US', 'IN', 'CA']

    config = ConfigManager()

    # Check proxy
    if use_proxy and not config.bright_data.is_configured:
        console.print("[yellow]Warning: Proxy not configured. Running without proxy.[/yellow]")
        use_proxy = False

    # Load ASINs
    loader = ASINLoader()
    asins = loader.load_from_file(asin_file)

    if not asins:
        console.print("[red]No valid ASINs found. Exiting.[/red]")
        return 1

    # Create components
    exporter = DataExporter()
    progress_saver = ProgressSaver()
    scraper = AmazonReviewScraper(config, use_proxy=use_proxy)

    console.print(f"\n[bold green]Starting scrape of {len(asins)} ASINs across {len(marketplaces)} marketplaces[/bold green]\n")

    try:
        stats = scraper.scrape_multiple_asins(
            asins,
            marketplaces,
            exporter,
            progress_saver
        )

        console.print(f"\n[bold green]Complete! Scraped {stats['total_reviews']} reviews.[/bold green]")
        console.print(f"Output: {exporter.output_file}")
        return 0

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted. Progress saved.[/yellow]")
        exporter.finalize()
        return 1


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Amazon Review Scraper - Multi-region review scraping tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          # Interactive mode
  python main.py --quick -f asins.txt     # Quick scrape
  python main.py --quick -f asins.txt -m IT DE  # Scrape IT and DE only
        """
    )

    parser.add_argument(
        '--quick', '-q',
        action='store_true',
        help='Quick mode - skip interactive prompts'
    )

    parser.add_argument(
        '--file', '-f',
        type=str,
        help='Path to ASIN file (required for quick mode)'
    )

    parser.add_argument(
        '--marketplaces', '-m',
        nargs='+',
        choices=['IT', 'DE', 'ES', 'FR', 'UK', 'US', 'IN', 'CA'],
        help='Marketplaces to scrape (default: all)'
    )

    parser.add_argument(
        '--no-proxy',
        action='store_true',
        help='Disable proxy usage'
    )

    parser.add_argument(
        '--version', '-v',
        action='version',
        version='Amazon Review Scraper v1.0.0'
    )

    args = parser.parse_args()

    if args.quick:
        if not args.file:
            console.print("[red]Error: --file is required for quick mode[/red]")
            parser.print_help()
            return 1

        return quick_scrape(
            args.file,
            args.marketplaces,
            not args.no_proxy
        )
    else:
        # Interactive mode
        run_cli()
        return 0


if __name__ == "__main__":
    sys.exit(main())
