"""
CLI Interface - User-friendly command line interface for the scraper
"""
import sys
from pathlib import Path
from typing import List, Optional
import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich import print as rprint

from .config_manager import ConfigManager
from .asin_loader import ASINLoader
from .proxy_manager import ProxyManager, MARKETPLACES
from .scraper import AmazonReviewScraper
from .data_exporter import DataExporter, ProgressSaver

console = Console()

# All available marketplaces
ALL_MARKETPLACES = ['IT', 'DE', 'ES', 'FR', 'UK', 'US', 'IN', 'CA']

# Banner
BANNER = """
[bold cyan]╔══════════════════════════════════════════════════════════════╗
║     🛒 Amazon Review Scraper v1.0                            ║
║     Multi-region scraping with anti-detection               ║
╚══════════════════════════════════════════════════════════════╝[/bold cyan]
"""


def display_banner():
    """Display application banner"""
    console.print(BANNER)


def main_menu() -> str:
    """Display main menu and get user choice"""
    choices = [
        "🚀 Start Scraping",
        "⚙️  Configure Settings",
        "📊 View Progress",
        "🧪 Test Connection",
        "📖 Help",
        "🚪 Exit"
    ]

    choice = questionary.select(
        "What would you like to do?",
        choices=choices,
        style=questionary.Style([
            ('selected', 'fg:cyan bold'),
            ('pointer', 'fg:cyan bold'),
        ])
    ).ask()

    if choice is None:
        return "exit"

    # Map choice to action
    action_map = {
        "🚀 Start Scraping": "scrape",
        "⚙️  Configure Settings": "config",
        "📊 View Progress": "progress",
        "🧪 Test Connection": "test",
        "📖 Help": "help",
        "🚪 Exit": "exit"
    }

    return action_map.get(choice, "exit")


def config_menu(config: ConfigManager) -> None:
    """Configuration submenu"""
    while True:
        console.print("\n[bold cyan]═══ Configuration ═══[/bold cyan]")

        choices = [
            "🌐 Configure Bright Data Proxy",
            "🔐 Configure Amazon Account (Optional)",
            "⏱️  Configure Scraper Settings",
            "👁️  View Current Configuration",
            "🔙 Back to Main Menu"
        ]

        choice = questionary.select(
            "Select configuration option:",
            choices=choices
        ).ask()

        if choice is None or "Back" in choice:
            break

        if "Bright Data" in choice:
            config.configure_bright_data()
        elif "Amazon Account" in choice:
            config.configure_amazon_account()
        elif "Scraper Settings" in choice:
            config.configure_scraper_settings()
        elif "View" in choice:
            config.show_current_config()


def select_marketplaces() -> List[str]:
    """Let user select which marketplaces to scrape"""
    console.print("\n[bold]Select marketplaces to scrape:[/bold]")

    choices = [
        questionary.Choice(f"🇮🇹 Italy (amazon.it)", value="IT"),
        questionary.Choice(f"🇩🇪 Germany (amazon.de)", value="DE"),
        questionary.Choice(f"🇪🇸 Spain (amazon.es)", value="ES"),
        questionary.Choice(f"🇫🇷 France (amazon.fr)", value="FR"),
        questionary.Choice(f"🇬🇧 UK (amazon.co.uk)", value="UK"),
        questionary.Choice(f"🇺🇸 USA (amazon.com)", value="US"),
        questionary.Choice(f"🇮🇳 India (amazon.in)", value="IN"),
        questionary.Choice(f"🇨🇦 Canada (amazon.ca)", value="CA"),
    ]

    # Add "All" option
    if Confirm.ask("Scrape all marketplaces?", default=False):
        return ALL_MARKETPLACES

    selected = questionary.checkbox(
        "Select marketplaces (use space to select, enter to confirm):",
        choices=choices
    ).ask()

    if not selected:
        console.print("[yellow]No marketplaces selected. Using all.[/yellow]")
        return ALL_MARKETPLACES

    return selected


def get_asin_file() -> Optional[str]:
    """Get ASIN file path from user"""
    console.print("\n[bold]ASIN Input[/bold]")
    console.print("[dim]Enter the path to a text file containing ASINs (one per line)[/dim]")
    console.print("[dim]Or press Enter to use the default: data/asins.txt[/dim]\n")

    file_path = Prompt.ask(
        "ASIN file path",
        default="data/asins.txt"
    )

    # Resolve path
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(__file__).parent.parent / file_path

    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")

        if Confirm.ask("Would you like to enter ASINs manually?"):
            return enter_asins_manually()

        return None

    return str(path)


def enter_asins_manually() -> Optional[str]:
    """Let user enter ASINs manually"""
    console.print("\n[bold]Enter ASINs[/bold]")
    console.print("[dim]Enter ASINs one per line. Enter a blank line when done.[/dim]\n")

    asins = []
    while True:
        asin = Prompt.ask("ASIN (or Enter to finish)", default="")
        if not asin:
            break
        asins.append(asin.strip().upper())

    if not asins:
        console.print("[yellow]No ASINs entered.[/yellow]")
        return None

    # Save to temporary file
    temp_file = Path(__file__).parent.parent / "data" / "temp_asins.txt"
    temp_file.parent.mkdir(parents=True, exist_ok=True)

    with open(temp_file, 'w') as f:
        f.write('\n'.join(asins))

    console.print(f"[green]Saved {len(asins)} ASINs to {temp_file}[/green]")
    return str(temp_file)


def start_scraping(config: ConfigManager) -> None:
    """Start the scraping process"""
    console.print("\n[bold cyan]═══ Start Scraping ═══[/bold cyan]")

    # Check proxy configuration
    use_proxy = True
    if not config.bright_data.is_configured:
        console.print("[yellow]⚠️  Bright Data proxy not configured.[/yellow]")
        console.print("[dim]Scraping without proxy may result in more blocks.[/dim]")

        if Confirm.ask("Configure Bright Data now?"):
            config.configure_bright_data()
        else:
            use_proxy = False
            console.print("[yellow]Proceeding without proxy...[/yellow]")

    # Get ASIN file
    asin_file = get_asin_file()
    if not asin_file:
        return

    # Load ASINs
    loader = ASINLoader()
    asins = loader.load_from_file(asin_file)

    if not asins:
        console.print("[red]No valid ASINs loaded. Aborting.[/red]")
        return

    # Select marketplaces
    marketplaces = select_marketplaces()

    # Check for resume
    progress_saver = ProgressSaver()
    if progress_saver.progress_data.get('asins_completed'):
        if Confirm.ask("Previous progress found. Resume from where you left off?", default=True):
            console.print("[cyan]Resuming previous session...[/cyan]")
        else:
            progress_saver.clear()
            console.print("[yellow]Starting fresh...[/yellow]")

    # Confirm before starting
    console.print("\n[bold]Summary:[/bold]")
    console.print(f"  • ASINs to scrape: {len(asins)}")
    console.print(f"  • Marketplaces: {', '.join(marketplaces)}")
    console.print(f"  • Using proxy: {'Yes' if use_proxy else 'No'}")
    console.print(f"  • Total combinations: {len(asins) * len(marketplaces)}")

    if not Confirm.ask("\nStart scraping?", default=True):
        console.print("[yellow]Aborted.[/yellow]")
        return

    # Create exporter and scraper
    exporter = DataExporter()
    scraper = AmazonReviewScraper(config, use_proxy=use_proxy)

    # Start scraping
    console.print("\n[bold green]🚀 Starting scraper...[/bold green]")
    console.print("[dim]Press Ctrl+C to pause/stop[/dim]\n")

    try:
        stats = scraper.scrape_multiple_asins(
            asins,
            marketplaces,
            exporter,
            progress_saver
        )

        # Display results
        console.print("\n")
        console.print(Panel(
            f"[bold green]✓ Scraping Complete![/bold green]\n\n"
            f"• ASINs processed: {stats['asins_processed']}\n"
            f"• Marketplaces processed: {stats['marketplaces_processed']}\n"
            f"• Total reviews: {stats['total_reviews']}\n"
            f"• Errors: {stats['errors']}\n"
            f"• Duration: {stats['duration']}\n"
            f"• Output: {exporter.output_file}",
            title="Results",
            border_style="green"
        ))

    except KeyboardInterrupt:
        console.print("\n[yellow]⏸️  Scraping interrupted by user[/yellow]")
        exporter.finalize()

        if Confirm.ask("Save progress to resume later?", default=True):
            progress_saver.save()
            console.print("[green]Progress saved. You can resume next time.[/green]")


def test_connection(config: ConfigManager) -> None:
    """Test proxy and Amazon connectivity"""
    console.print("\n[bold cyan]═══ Connection Test ═══[/bold cyan]\n")

    # Test proxy
    if config.bright_data.is_configured:
        console.print("[bold]Testing Bright Data proxy...[/bold]")
        proxy_manager = ProxyManager(config.bright_data)
        proxy_manager.test_proxy()
    else:
        console.print("[yellow]Bright Data not configured - skipping proxy test[/yellow]")

    # Test Amazon connectivity
    console.print("\n[bold]Testing Amazon connectivity...[/bold]")

    import requests
    for code, domain in list(MARKETPLACES.items())[:3]:  # Test first 3
        try:
            response = requests.get(
                f"https://{domain}",
                headers={'User-Agent': 'Mozilla/5.0'},
                timeout=10
            )
            if response.status_code == 200:
                console.print(f"  [green]✓ {domain} - OK[/green]")
            else:
                console.print(f"  [yellow]⚠ {domain} - Status {response.status_code}[/yellow]")
        except Exception as e:
            console.print(f"  [red]✗ {domain} - {e}[/red]")


def view_progress() -> None:
    """View scraping progress"""
    console.print("\n[bold cyan]═══ Scraping Progress ═══[/bold cyan]\n")

    progress_saver = ProgressSaver()

    if not progress_saver.progress_data.get('asins_completed'):
        console.print("[yellow]No scraping progress found.[/yellow]")
        return

    table = Table(title="Progress Summary")
    table.add_column("ASIN", style="cyan")
    table.add_column("Completed", style="green")
    table.add_column("Pending", style="yellow")

    completed_asins = progress_saver.progress_data['asins_completed']
    for asin, marketplaces in list(completed_asins.items())[:20]:
        completed = [m for m, p in marketplaces.items() if p == -1]
        pending = [m for m, p in marketplaces.items() if p != -1]
        table.add_row(
            asin,
            ', '.join(completed) or '-',
            ', '.join(pending) or '-'
        )

    console.print(table)

    if len(completed_asins) > 20:
        console.print(f"\n[dim]... and {len(completed_asins) - 20} more ASINs[/dim]")

    if progress_saver.progress_data.get('output_file'):
        console.print(f"\n[bold]Output file:[/bold] {progress_saver.progress_data['output_file']}")

    if Confirm.ask("\nClear progress and start fresh?", default=False):
        progress_saver.clear()
        console.print("[green]Progress cleared.[/green]")


def show_help() -> None:
    """Display help information"""
    help_text = """
[bold cyan]═══ Amazon Review Scraper - Help ═══[/bold cyan]

[bold]Overview[/bold]
This tool scrapes product reviews from Amazon across multiple regions:
🇮🇹 Italy, 🇩🇪 Germany, 🇪🇸 Spain, 🇫🇷 France, 🇬🇧 UK, 🇺🇸 USA, 🇮🇳 India, 🇨🇦 Canada

[bold]Getting Started[/bold]
1. Configure Bright Data proxy (recommended to avoid blocks)
2. Create a text file with ASINs (one per line)
3. Start scraping and select marketplaces

[bold]ASIN File Format[/bold]
Create a text file (e.g., data/asins.txt) with one ASIN per line:
  B08N5WRWNW
  B09V3KXJPB
  B07XJ8C8F5

Lines starting with # are treated as comments.

[bold]Bright Data Setup[/bold]
1. Sign up at https://brightdata.com
2. Create a "Residential Proxy" zone
3. Use the zone credentials in this tool

[bold]Output Format[/bold]
Reviews are saved to CSV files in the 'output' folder with columns:
SKU, MARKETPLACE, UNIQUE_F, BRAND, PRODUCT, REVIEW, RATING, etc.

[bold]Tips[/bold]
• Use residential proxies for best results
• Start with fewer ASINs to test
• If blocked, wait and try again with different settings
• The tool auto-saves progress - you can resume later

[bold]Keyboard Shortcuts[/bold]
• Ctrl+C: Pause/stop scraping (progress is saved)
"""
    console.print(help_text)


def run_cli():
    """Main CLI entry point"""
    display_banner()

    config = ConfigManager()

    while True:
        try:
            action = main_menu()

            if action == "scrape":
                start_scraping(config)
            elif action == "config":
                config_menu(config)
            elif action == "progress":
                view_progress()
            elif action == "test":
                test_connection(config)
            elif action == "help":
                show_help()
            elif action == "exit":
                console.print("\n[bold cyan]👋 Goodbye![/bold cyan]\n")
                break

        except KeyboardInterrupt:
            console.print("\n[yellow]Use the menu to exit properly.[/yellow]")
            continue
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]")
            continue


if __name__ == "__main__":
    run_cli()
